"""SEC-01 (MFA) : second facteur TOTP (RFC 6238) obligatoire pour les comptes privilégiés, codes de secours, plafond, récupération."""
import io
import secrets
import time
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.checks import run_checks
from django.core.management import call_command
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from audit.models import Action, AuditEvent, Resultat
from identites import reauth
from securite import chiffrement, limitation, mfa, totp
from securite.models import AppareilTotp, CodeSecours
from src import reglages_securite

SECRET_RFC = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"      # « 12345678901234567890 » en base32 : vecteur de la RFC 6238


class VecteursRfc6238Tests(SimpleTestCase):
    def test_the_rfc_6238_sha1_test_vectors_match(self):
        for instant, attendu in ((59, "94287082"), (1111111109, "07081804"), (1234567890, "89005924"), (2000000000, "69279037")):
            with self.subTest(instant=instant):
                self.assertEqual(totp.code_au_pas(SECRET_RFC, instant // 30, chiffres=8), attendu)

    def test_a_code_is_accepted_in_its_window_only_and_once(self):
        maintenant = 1_700_000_000
        code = totp.code_au_pas(SECRET_RFC, totp.pas_courant(maintenant))
        pas = totp.verifier(SECRET_RFC, code, maintenant=maintenant)
        self.assertIsNotNone(pas)
        self.assertIsNone(totp.verifier(SECRET_RFC, code, maintenant=maintenant, apres_pas=pas), "rejeu du même pas")
        self.assertIsNone(totp.verifier(SECRET_RFC, code, maintenant=maintenant + 5 * 30), "hors fenêtre")
        self.assertIsNone(totp.verifier(SECRET_RFC, "12345", maintenant=maintenant))
        self.assertIsNone(totp.verifier(SECRET_RFC, "abcdef", maintenant=maintenant))


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.mot_de_passe = secrets.token_urlsafe(16)
        self.admin = User.objects.create_user("root", "root@agence.fr", self.mot_de_passe, is_staff=True, is_superuser=True)

    def code_courant(self, user):
        secret = chiffrement.dechiffrer(AppareilTotp.objects.get(user=user).secret_chiffre)
        return totp.code_au_pas(secret, totp.pas_courant())

    def enroler(self, user):
        secret = mfa.demarrer_enrolement(user)
        return mfa.confirmer_enrolement(user, totp.code_au_pas(secret, totp.pas_courant())), secret


class EnrolementTests(Base):
    def test_the_secret_is_stored_encrypted_and_never_in_the_audit_trail(self):
        codes, secret = self.enroler(self.admin)
        stocke = AppareilTotp.objects.get(user=self.admin).secret_chiffre
        self.assertNotIn(secret, stocke)
        trace = " ".join(str(e.details) for e in AuditEvent.objects.all())
        self.assertNotIn(secret, trace)
        for code in codes:
            self.assertNotIn(code, trace)
        self.assertTrue(AuditEvent.objects.filter(action=Action.MFA_ACTIVE, acteur_id=self.admin.pk).exists())

    def test_backup_codes_are_stored_hashed_and_ten_are_issued(self):
        codes, _ = self.enroler(self.admin)
        self.assertEqual(len(codes), mfa.NOMBRE_CODES_SECOURS)
        empreintes = set(CodeSecours.objects.values_list("empreinte", flat=True))
        for code in codes:
            self.assertNotIn(code, empreintes)
            self.assertNotIn(code.replace("-", ""), empreintes)

    def test_a_confirmed_account_cannot_enrol_again(self):
        self.enroler(self.admin)
        with self.assertRaises(mfa.EnrolementImpossibleError):
            mfa.demarrer_enrolement(self.admin)

    def test_a_wrong_first_code_does_not_activate_the_second_factor(self):
        mfa.demarrer_enrolement(self.admin)
        self.assertIsNone(mfa.confirmer_enrolement(self.admin, "000000"))
        self.assertFalse(mfa.a_mfa(self.admin))


class VerificationTests(Base):
    def test_a_totp_code_works_once_then_is_refused_as_a_replay(self):
        self.enroler(self.admin)
        AppareilTotp.objects.filter(user=self.admin).update(dernier_pas=None)
        code = self.code_courant(self.admin)
        self.assertTrue(mfa.verifier(self.admin, code))
        self.assertFalse(mfa.verifier(self.admin, code))

    def test_a_backup_code_works_exactly_once(self):
        codes, _ = self.enroler(self.admin)
        self.assertTrue(mfa.verifier(self.admin, codes[0]))
        self.assertFalse(mfa.verifier(self.admin, codes[0]))
        self.assertTrue(AuditEvent.objects.filter(action=Action.MFA_CODE_SECOURS).exists())

    def test_five_failures_lock_the_account_even_for_the_right_code(self):
        self.enroler(self.admin)
        for _ in range(limitation.MAX_ECHECS):
            self.assertFalse(mfa.verifier(self.admin, "000000"))
        self.assertFalse(mfa.verifier(self.admin, self.code_courant(self.admin)))
        refus = AuditEvent.objects.filter(action=Action.MFA_ECHEC, resultat=Resultat.REFUS)
        self.assertTrue(refus.exists())

    def test_the_limit_fails_closed_when_the_cache_is_down(self):
        self.enroler(self.admin)
        with mock.patch.object(cache, "get", side_effect=OSError("cache indisponible")):
            self.assertFalse(mfa.verifier(self.admin, self.code_courant(self.admin)))

    def test_failures_never_record_the_submitted_code(self):
        self.enroler(self.admin)
        mfa.verifier(self.admin, "987654")
        self.assertNotIn("987654", " ".join(str(e.details) for e in AuditEvent.objects.all()))


class ParcoursNavigateurTests(Base):
    @override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True)
    def test_the_admin_requires_enrolment_then_verification_and_then_opens(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(reverse("admin:index"))
        self.assertRedirects(reponse, f"{reverse('securite:mfa_enroler')}?next=%2Fadmin%2F", fetch_redirect_response=False)
        page = self.client.get(reverse("securite:mfa_enroler"))
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-store", page["Cache-Control"])
        secret = chiffrement.dechiffrer(AppareilTotp.objects.get(user=self.admin).secret_chiffre)
        fin = self.client.post(reverse("securite:mfa_enroler"), {"code": totp.code_au_pas(secret, totp.pas_courant())})
        self.assertEqual(fin.status_code, 200)
        self.assertEqual(len(fin.context["codes"]), mfa.NOMBRE_CODES_SECOURS)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)

    @override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True)
    def test_a_new_session_must_verify_with_a_code_and_a_wrong_code_does_not_open_the_admin(self):
        self.enroler(self.admin)
        self.client.force_login(self.admin)
        reponse = self.client.get(reverse("admin:index"))
        self.assertRedirects(reponse, f"{reverse('securite:mfa_verifier')}?next=%2Fadmin%2F", fetch_redirect_response=False)
        mauvais = self.client.post(reverse("securite:mfa_verifier"), {"code": "000000"})
        self.assertEqual(mauvais.status_code, 400)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        AppareilTotp.objects.filter(user=self.admin).update(dernier_pas=None)
        bon = self.client.post(reverse("securite:mfa_verifier"), {"code": self.code_courant(self.admin), "next": "/admin/"})
        self.assertRedirects(bon, "/admin/", fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)

    @override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True)
    def test_the_verification_flag_belongs_to_one_user_and_an_open_redirect_is_refused(self):
        self.enroler(self.admin)
        self.client.force_login(self.admin)
        AppareilTotp.objects.filter(user=self.admin).update(dernier_pas=None)
        bon = self.client.post(reverse("securite:mfa_verifier"), {"code": self.code_courant(self.admin), "next": "https://exemple.invalid/"})
        self.assertEqual(bon["Location"], reverse("admin:index"))
        autre = User.objects.create_user("autre", "autre@agence.fr", self.mot_de_passe, is_staff=True, is_superuser=True)
        self.client.force_login(autre)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302, "l'indicateur du premier compte ne vaut pas pour le second")

    @override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True)
    def test_the_admin_views_refuse_without_mfa_even_when_the_middleware_is_bypassed(self):
        """Le contrôle est dans AdminSite.has_permission : il ne dépend ni de l'URL ni du middleware."""
        from django.contrib import admin
        requete = RequestFactory().get("/n-importe-quelle-url/")
        requete.user = self.admin
        requete.session = self.client.session
        self.assertFalse(admin.site.has_permission(requete))


class ReauthentificationTests(Base):
    @override_settings(SECURITE_ADMIN_REAUTH_OBLIGATOIRE=True)
    def test_a_sensitive_admin_write_requires_a_recent_password_confirmation(self):
        cible = User.objects.create_user("cible", "cible@agence.fr", self.mot_de_passe)
        self.client.force_login(self.admin)
        session = self.client.session
        session[reauth.CLE_SESSION] = int(time.time()) - 3600      # le mot de passe a été saisi il y a une heure
        session.save()
        url = reverse("admin:auth_user_delete", args=[cible.pk])
        reponse = self.client.post(url, {"post": "yes"})
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("securite:reauthentifier"), reponse["Location"])
        self.assertTrue(User.objects.filter(pk=cible.pk).exists())
        faux = self.client.post(reverse("securite:reauthentifier"), {"mot_de_passe": "faux"})
        self.assertEqual(faux.status_code, 400)
        ok = self.client.post(reverse("securite:reauthentifier"), {"mot_de_passe": self.mot_de_passe, "next": url})
        self.assertRedirects(ok, url, fetch_redirect_response=False)
        self.client.post(url, {"post": "yes"})
        self.assertFalse(User.objects.filter(pk=cible.pk).exists())

    def test_the_password_confirmation_is_limited(self):
        self.client.force_login(self.admin)
        for _ in range(limitation.MAX_ECHECS):
            self.client.post(reverse("securite:reauthentifier"), {"mot_de_passe": "faux"})
        reponse = self.client.post(reverse("securite:reauthentifier"), {"mot_de_passe": self.mot_de_passe})
        self.assertEqual(reponse.status_code, 400)


class RecuperationTests(Base):
    def test_the_operator_command_resets_the_second_factor_and_audits_it(self):
        self.enroler(self.admin)
        sortie = io.StringIO()
        call_command("mfa_reinitialiser", "root", stdout=sortie)
        self.assertFalse(mfa.a_mfa(self.admin))
        self.assertFalse(CodeSecours.objects.filter(user=self.admin).exists())
        self.assertTrue(AuditEvent.objects.filter(action=Action.MFA_REINITIALISE, objet_id=str(self.admin.pk)).exists())

    def test_backup_codes_can_be_regenerated_only_after_a_verified_session_and_a_password(self):
        codes, _ = self.enroler(self.admin)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("securite:codes_secours")).status_code, 302)
        session = self.client.session
        session[mfa.CLE_SESSION] = {"uid": self.admin.pk, "a": int(time.time())}
        session[reauth.CLE_SESSION] = int(time.time())
        session.save()
        nouveaux = self.client.post(reverse("securite:codes_secours")).context["codes"]
        self.assertFalse(set(codes) & set(nouveaux))
        self.assertFalse(mfa.verifier(self.admin, codes[0]), "un ancien code de secours ne fonctionne plus")


class DeploiementTests(Base):
    def test_check_deploy_reports_privileged_accounts_without_mfa(self):
        with override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True, SECURITE_ADMIN_REAUTH_OBLIGATOIRE=True):
            ids = [m.id for m in run_checks(include_deployment_checks=True)]
        self.assertIn("securite.W001", ids)
        self.enroler(self.admin)
        with override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=True, SECURITE_ADMIN_REAUTH_OBLIGATOIRE=True):
            ids = [m.id for m in run_checks(include_deployment_checks=True)]
        self.assertNotIn("securite.W001", ids)

    def test_check_deploy_errors_when_mfa_is_not_required(self):
        with override_settings(SECURITE_MFA_ADMIN_OBLIGATOIRE=False):
            ids = [m.id for m in run_checks(include_deployment_checks=True)]
        self.assertIn("securite.E001", ids)

    def test_production_refuses_to_start_when_the_second_factor_is_disabled(self):
        with self.assertRaises(RuntimeError):
            reglages_securite.exigence_depuis_env(reglages_securite.VARIABLE_MFA, False, {reglages_securite.VARIABLE_MFA: "false"})
        self.assertTrue(reglages_securite.exigence_depuis_env(reglages_securite.VARIABLE_MFA, False, {}))
        self.assertFalse(reglages_securite.exigence_depuis_env(reglages_securite.VARIABLE_MFA, True, {}))
        with self.assertRaises(RuntimeError):
            reglages_securite.exigence_depuis_env(reglages_securite.VARIABLE_MFA, True, {reglages_securite.VARIABLE_MFA: "peut-être"})


class SecretIllisibleTests(Base):
    def test_an_unreadable_unconfirmed_secret_is_replaced_and_a_confirmed_one_fails_closed(self):
        AppareilTotp.objects.create(user=self.admin, secret_chiffre="donnee-altérée")
        secret = mfa.demarrer_enrolement(self.admin)           # repart de zéro, sans erreur 500
        self.assertTrue(secret)
        mfa.confirmer_enrolement(self.admin, totp.code_au_pas(secret, totp.pas_courant()))
        AppareilTotp.objects.filter(user=self.admin).update(secret_chiffre="donnee-altérée")
        self.assertFalse(mfa.verifier(self.admin, "123456"))
