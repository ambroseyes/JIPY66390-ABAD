"""Corrections des anciennes applications issues de deux relectures indépendantes (sécurité et intégrité des données).

Chaque constat a été vérifié dans le code avant d'être corrigé. Ce lot ne touche à aucun schéma de base : les changements
qui en demandent (SIRET, téléphones, montants de prêt, suppressions en cascade) sont traités à part.
"""
import io
import shutil
import smtplib
import tempfile
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DataError, IntegrityError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from accounts.forms import UserEntrepriseForm, UserEtablissementForm, UserParticularForm
from accounts.models import UserImmoNoPro
from accounts.utility import login_throttle
from audit.models import Action, AuditEvent
from md_extranet.models import FICHE_EXTRANET
from md_locative.models import (
    FICHE_INFOS_PROPRIETAIRE_EXTRANET,
    FICHE_PROPRIETAIRE_locat,
)
from md_reg.models import FICHE_PROJET_MANDAT
from tests.factories import make
from tests.juridique import cgu_publiee, donnees_acceptation

STRONG = "Un-bon-mot-de-passe-42"
WEAK = ("a", "12345678", "password", "azertyuiop")
LOGO_LIMIT_BYTES = 2 * 1024 * 1024          # limite annoncée à l'utilisateur : « 2 Mo »
INTERNAL_MAIL_SERVER = "serveur-interne.exemple"   # détail technique qui ne doit jamais atteindre l'écran
DATABASE_CONFLICT = "doublon"                      # idem pour une erreur de base
RENAMED_SHOP = "Cabinet A bis"


def request_from(address, forwarded=None):
    extra = {"REMOTE_ADDR": address}
    if forwarded is not None:
        extra["HTTP_X_FORWARDED_FOR"] = forwarded
    return RequestFactory().post("/", **extra)


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr", STRONG)        # gérante

    def tearDown(self):
        cache.clear()

    def as_alice(self):
        self.client.force_login(self.alice)
        return self.client


# --------------------------------------------------------------------------------------------------------------------
# Limitation des essais de connexion : la clé est le CLIENT, pas le proxy
# --------------------------------------------------------------------------------------------------------------------
class ThrottleKeyBehindProxyTests(Base):
    def fail_five_times(self, request):
        for _ in range(login_throttle.MAX_FAILURES):
            login_throttle.record_failure(request, "gerant@agence.fr")

    @override_settings(BEHIND_TLS_PROXY=True)
    def test_behind_the_proxy_one_clients_failures_do_not_lock_the_account_for_everyone_else(self):
        attacker = request_from("10.0.0.2", forwarded="203.0.113.1")
        other = request_from("10.0.0.2", forwarded="203.0.113.2")
        self.fail_five_times(attacker)
        self.assertTrue(login_throttle.is_locked(attacker, "gerant@agence.fr"))
        self.assertFalse(login_throttle.is_locked(other, "gerant@agence.fr"), "un autre client n'est pas verrouillé")

    @override_settings(BEHIND_TLS_PROXY=False)
    def test_without_the_proxy_setting_a_forged_header_cannot_dodge_the_lock(self):
        first = request_from("198.51.100.9", forwarded="1.1.1.1")
        forged = request_from("198.51.100.9", forwarded="2.2.2.2")
        self.fail_five_times(first)
        self.assertTrue(login_throttle.is_locked(forged, "gerant@agence.fr"))

    def test_the_lock_is_per_account_too(self):
        request = request_from("198.51.100.9")
        self.fail_five_times(request)
        self.assertFalse(login_throttle.is_locked(request, "autre@agence.fr"))


class AdminLoginThrottleTests(Base):
    def setUp(self):
        super().setUp()
        self.staff = User.objects.create_user("staff", "staff@exemple.test", STRONG, is_staff=True, is_superuser=True)
        self.url = reverse("admin:login")

    def attempt(self, password):
        return self.client.post(self.url, {"username": "staff@exemple.test", "password": password, "next": "/admin/"})

    def test_the_login_page_still_displays(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_after_five_failures_even_the_right_password_is_refused_with_a_429(self):
        for _ in range(login_throttle.MAX_FAILURES):
            self.assertEqual(self.attempt("faux-mot-de-passe").status_code, 200)
        self.assertEqual(self.attempt(STRONG).status_code, 429)
        self.assertTrue(AuditEvent.objects.filter(action=Action.CONNEXION_BLOQUEE).exists())

    def test_a_success_resets_the_counter(self):
        for _ in range(3):
            self.attempt("faux-mot-de-passe")
        self.assertEqual(self.attempt(STRONG).status_code, 302)
        self.client.logout()
        for _ in range(login_throttle.MAX_FAILURES - 1):
            self.assertEqual(self.attempt("faux-mot-de-passe").status_code, 200)
        self.assertEqual(self.attempt(STRONG).status_code, 302, "le compteur est reparti de zéro après le succès")

    def test_a_cache_failure_suspends_the_limit_instead_of_breaking_the_admin_login(self):
        """Le compteur vit dans le cache : s'il tombe, la connexion de l'administration continue de répondre (échec ouvert, journalisé)."""
        panne = OSError("cache-interne.exemple")
        with mock.patch.object(cache, "get", side_effect=panne), mock.patch.object(cache, "add", side_effect=panne), \
                mock.patch.object(cache, "delete", side_effect=panne):
            mauvais = self.attempt("faux-mot-de-passe")
            bon = self.attempt(STRONG)
        self.assertEqual(mauvais.status_code, 200, "mauvais mot de passe : le formulaire revient avec son erreur, pas une 500")
        self.assertEqual(bon.status_code, 302, "bon mot de passe : la connexion aboutit")
        self.assertNotContains(mauvais, "cache-interne")

    def test_the_429_page_reveals_nothing_about_the_account(self):
        for _ in range(login_throttle.MAX_FAILURES):
            self.attempt("faux-mot-de-passe")
        body = self.attempt(STRONG).content.decode()
        self.assertNotIn("staff@exemple.test", body)


# --------------------------------------------------------------------------------------------------------------------
# Inscription publique : mot de passe validé, transaction, e-mail qui n'empêche pas l'inscription
# --------------------------------------------------------------------------------------------------------------------
class RegistrationFormsTests(TestCase):
    FORMS = (UserParticularForm, UserEntrepriseForm, UserEtablissementForm)

    def test_a_weak_password_is_refused_by_every_registration_form(self):
        for form_class in self.FORMS:
            for weak in WEAK:
                with self.subTest(form=form_class.__name__, password=weak):
                    form = form_class({"password": weak, "password2": weak})
                    self.assertIn("password2", form.errors)

    def test_a_strong_matching_password_raises_no_password_error(self):
        for form_class in self.FORMS:
            with self.subTest(form=form_class.__name__):
                form = form_class({"password": STRONG, "password2": STRONG})
                self.assertNotIn("password2", form.errors)

    def test_mismatching_passwords_are_still_refused(self):
        for form_class in self.FORMS:
            with self.subTest(form=form_class.__name__):
                self.assertIn("password2", form_class({"password": STRONG, "password2": STRONG + "x"}).errors)

    def test_an_empty_submission_is_refused_without_an_exception(self):
        for form_class in self.FORMS:
            with self.subTest(form=form_class.__name__):
                form = form_class({})
                self.assertFalse(form.is_valid())
                self.assertIn("email", form.errors)

    def test_an_address_longer_than_the_username_limit_is_refused(self):
        too_long = "a" * 140 + "@exemple.test"
        for form_class in self.FORMS:
            with self.subTest(form=form_class.__name__):
                self.assertIn("email", form_class({"email": too_long, "password": STRONG, "password2": STRONG}).errors)


REGISTRATION_DATA = {"nom": "Dupont", "prenom": "Jean", "email": "jean@exemple.test", "password": STRONG, "password2": STRONG,
    "adresse": "1 rue de l'Exemple", "code_postal": "75000", "cplt_adresse": "Bât. A", "numero_tel1": "+33612345678",
    "numero_tel2": "+33698765432", "actived": "on"}


@override_settings(PUBLIC_SIGNUP=True)
class RegistrationViewTests(TestCase):
    def setUp(self):
        self.cgu = cgu_publiee()
        self.client.raise_request_exception = False
        self.url = reverse("accounts_register_particulier")

    def post(self, **override):
        return self.client.post(self.url, {**REGISTRATION_DATA, **donnees_acceptation(self.cgu), **override})

    def test_a_valid_registration_creates_the_user_the_profile_and_sends_the_mail(self):
        response = self.post()
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        user = User.objects.get(email="jean@exemple.test")
        self.assertTrue(user.check_password(STRONG))
        self.assertTrue(UserImmoNoPro.objects.filter(user=user).exists())
        self.assertEqual(len(mail.outbox), 1)

    def test_an_empty_post_on_each_registration_page_is_a_form_error_not_a_500(self):
        for name in ("accounts_register_particulier", "accounts_register_entrep", "accounts_register_pro"):
            with self.subTest(page=name):
                self.assertEqual(self.client.post(reverse(name), {}).status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_a_weak_password_creates_nothing(self):
        response = self.post(password=WEAK[1], password2=WEAK[1])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="jean@exemple.test").exists())

    def test_a_mail_failure_does_not_make_the_registration_fail_and_says_so(self):
        with mock.patch("accounts.views.send_email_login", side_effect=smtplib.SMTPException(INTERNAL_MAIL_SERVER)):
            response = self.post()
            followed = self.client.get(response["Location"])
        self.assertEqual(response.status_code, 302)
        self.assertTrue(UserImmoNoPro.objects.filter(user__email="jean@exemple.test").exists(), "le compte est complet")
        self.assertContains(followed, "pas pu être envoyé")
        self.assertNotContains(followed, INTERNAL_MAIL_SERVER)

    def test_a_profile_failure_leaves_no_orphan_user(self):
        for error in (IntegrityError, DataError):  # DataError : valeur trop grande pour sa colonne (PostgreSQL)
            with self.subTest(error=error.__name__), mock.patch.object(UserImmoNoPro, "save", side_effect=error(DATABASE_CONFLICT)):
                response = self.post()
                self.assertEqual(response.status_code, 200)
                self.assertFalse(User.objects.filter(email="jean@exemple.test").exists(), "la transaction est annulée")
                self.assertNotContains(response, DATABASE_CONFLICT)


# --------------------------------------------------------------------------------------------------------------------
# Déconnexion : une action qui change l'état ne se fait pas par un simple lien (GET)
# --------------------------------------------------------------------------------------------------------------------
class LogoutTests(Base):
    def test_a_get_does_not_log_the_user_out(self):
        self.as_alice()
        self.assertEqual(self.client.get(reverse("accounts_logout")).status_code, 405)
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 200, "toujours connecté")

    def test_a_post_logs_out_and_is_audited(self):
        self.as_alice()
        response = self.client.post(reverse("accounts_logout"))
        self.assertRedirects(response, reverse("accounts_login"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 302)
        self.assertTrue(AuditEvent.objects.filter(action=Action.DECONNEXION).exists())

    def test_the_account_page_offers_a_form_button_not_a_link(self):
        html = self.as_alice().get(reverse("accounts_mon_compte")).content.decode()
        self.assertRegex(html, r'<form[^>]*method="post"[^>]*action="[^"]*logout/?"')
        self.assertNotRegex(html, r'<a[^>]*href="[^"]*logout/?"')


# --------------------------------------------------------------------------------------------------------------------
# Travaux : un identifiant qui n'est pas un nombre est un 404, pas une erreur 500
# --------------------------------------------------------------------------------------------------------------------
class WorksIdentifiersTests(Base):
    def test_a_non_numeric_identifier_is_a_404_on_every_works_route(self):
        self.as_alice()
        for name in ("update_dossier_travaux", "supprimer_dossier_travaux", "update_demande_devis", "supprimer_demande_devis"):
            for method in ("get", "post"):
                with self.subTest(route=name, method=method):
                    url = reverse(name, kwargs={"id": 7}).replace("/7/", "/abc/").replace("/7", "/abc")
                    self.assertEqual(getattr(self.client, method)(url).status_code, 404)

    def test_no_url_in_the_project_takes_an_identifier_as_free_text(self):
        from django.urls import URLPattern, URLResolver, get_resolver

        def walk(patterns):
            for pattern in patterns:
                if isinstance(pattern, URLResolver):
                    yield from walk(pattern.url_patterns)
                elif isinstance(pattern, URLPattern):
                    yield pattern

        offenders = []
        for pattern in walk(get_resolver().url_patterns):
            if pattern.callback.__module__.startswith("django."):  # les routes de l'administration de Django ne sont pas les nôtres
                continue
            for name, converter in pattern.pattern.converters.items():
                if (name in ("id", "pk") or name.endswith("_id")) and type(converter).__name__ == "StringConverter":
                    offenders.append(f"{pattern.pattern} <str:{name}>")
        self.assertEqual(offenders, [], "un identifiant de base doit être <int:…>")


# --------------------------------------------------------------------------------------------------------------------
# Extranet : logo modifiable et borné, désinscription sans erreur 500 ni e-mail inutile
# --------------------------------------------------------------------------------------------------------------------
def png(size_bytes=0):
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, format="PNG")
    data = buffer.getvalue()
    return data + b"\0" * max(0, size_bytes - len(data))


class ExtranetTests(Base):
    def setUp(self):
        super().setUp()
        media = tempfile.mkdtemp(prefix="abad-test-media-")  # les logos téléversés ne doivent jamais atterrir dans le dépôt
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        self.extranet = FICHE_EXTRANET.objects.create(
            user=self.alice, nom_enseigne="Cabinet A", adresse="1 rue X", code_postal="75000", ville="Paris", pays="France",
            tel=123456789, email="cabinet@exemple.test")
        self.url = reverse("update_extranet", args=[self.extranet.pk])
        self.base = {"nom_enseigne": "Cabinet A", "adresse": "1 rue X", "code_postal": "75000", "ville": "Paris",
                     "pays": "France", "tel": "+33123456789", "email": "cabinet@exemple.test"}

    def test_a_new_logo_sent_with_the_modification_is_stored(self):
        response = self.as_alice().post(self.url, {**self.base, "image_logo": SimpleUploadedFile("logo.png", png(), "image/png")})
        self.assertEqual(response.status_code, 302)
        self.extranet.refresh_from_db()
        self.assertTrue(self.extranet.image_logo.name.startswith("extranet/"))

    def test_a_modification_without_a_new_file_keeps_the_current_logo(self):
        self.as_alice().post(self.url, {**self.base, "image_logo": SimpleUploadedFile("logo.png", png(), "image/png")})
        kept = FICHE_EXTRANET.objects.get(pk=self.extranet.pk).image_logo.name
        self.client.post(self.url, {**self.base, "nom_enseigne": RENAMED_SHOP})
        self.assertEqual(FICHE_EXTRANET.objects.get(pk=self.extranet.pk).image_logo.name, kept)

    def test_a_logo_just_under_the_limit_is_accepted_and_just_over_is_refused(self):
        for size, expected in ((LOGO_LIMIT_BYTES - 1, 302), (LOGO_LIMIT_BYTES, 302), (LOGO_LIMIT_BYTES + 1, 200)):
            with self.subTest(size=size):
                upload = SimpleUploadedFile("logo.png", png(size), "image/png")
                self.assertEqual(self.as_alice().post(self.url, {**self.base, "image_logo": upload}).status_code, expected)

    def test_a_logo_above_the_limit_is_refused_with_the_limit_stated_on_modification_and_on_creation(self):
        big = SimpleUploadedFile("gros.png", png(LOGO_LIMIT_BYTES + 1), "image/png")
        page = self.as_alice().post(self.url, {**self.base, "image_logo": big})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "2 Mo")
        creation = self.client.post(reverse("add_extranet"), {**self.base, "nom_enseigne": "Autre", "tel": "+33987654321",
                                    "email": "autre@exemple.test", "image_logo": SimpleUploadedFile("gros.png", png(LOGO_LIMIT_BYTES + 1), "image/png")})
        self.assertEqual(creation.status_code, 200)
        self.assertFalse(FICHE_EXTRANET.objects.filter(nom_enseigne="Autre").exists())

    def test_an_empty_submission_is_a_form_error_and_changes_nothing(self):
        before = FICHE_EXTRANET.objects.count()
        self.assertEqual(self.as_alice().post(reverse("add_extranet"), {}).status_code, 200)
        self.assertEqual(self.client.post(self.url, {}).status_code, 200)
        self.assertEqual(FICHE_EXTRANET.objects.count(), before)
        self.extranet.refresh_from_db()
        self.assertEqual(self.extranet.nom_enseigne, "Cabinet A")

    def test_a_logo_that_cannot_be_written_is_explained_not_a_500_and_changes_nothing(self):
        """Disque plein ou dossier inaccessible : le formulaire revient avec un message, sans détail technique, sans fiche créée ni modifiée."""
        chemin_interne = "/var/interne/secret-disque"
        with mock.patch("django.core.files.storage.FileSystemStorage._save", side_effect=OSError(chemin_interne)):
            modification = self.as_alice().post(self.url, {**self.base, "nom_enseigne": RENAMED_SHOP,
                                                           "image_logo": SimpleUploadedFile("logo.png", png(), "image/png")})
            creation = self.client.post(reverse("add_extranet"), {**self.base, "nom_enseigne": "Autre", "tel": "+33987654321",
                                        "email": "autre@exemple.test", "image_logo": SimpleUploadedFile("logo.png", png(), "image/png")})
        for response in (modification, creation):
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "pas pu être enregistré")
            self.assertNotContains(response, chemin_interne)
        self.extranet.refresh_from_db()
        self.assertEqual(self.extranet.nom_enseigne, "Cabinet A")
        self.assertFalse(FICHE_EXTRANET.objects.filter(nom_enseigne="Autre").exists())

    def test_a_file_that_is_not_an_image_is_refused(self):
        page = self.as_alice().post(self.url, {**self.base, "image_logo": SimpleUploadedFile("faux.png", b"pas une image", "image/png")})
        self.assertEqual(page.status_code, 200)


class UnsubscribeTests(Base):
    def setUp(self):
        super().setUp()
        self.owner = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="Proprio", email="proprio@exemple.test")
        self.extranet = FICHE_EXTRANET.objects.create(
            user=self.alice, nom_enseigne="Cabinet A", adresse="1 rue X", code_postal="75000", ville="Paris", pays="France",
            tel=123456789, email="cabinet@exemple.test")
        self.url = reverse("desinscrireExtranet", args=[self.owner.pk])

    def infos(self, subscribed):
        account = User.objects.create_user("proprio", "proprio-compte@exemple.test", STRONG)
        return FICHE_INFOS_PROPRIETAIRE_EXTRANET.objects.create(
            proprietaire=self.owner, extranet=self.extranet, user=account, iscription=subscribed)

    def test_an_owner_who_never_subscribed_gets_a_404_and_no_mail(self):
        response = self.as_alice().post(self.url)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(len(mail.outbox), 0)

    def test_unsubscribing_a_subscribed_owner_switches_it_off_and_sends_one_mail(self):
        infos = self.infos(True)
        self.assertEqual(self.as_alice().post(self.url).status_code, 302)
        infos.refresh_from_db()
        self.assertFalse(infos.iscription)
        self.assertEqual(len(mail.outbox), 1)

    def test_an_already_unsubscribed_owner_gets_no_second_mail(self):
        self.infos(False)
        self.as_alice().post(self.url)
        self.assertEqual(len(mail.outbox), 0)

    def test_a_mail_failure_after_the_change_is_explained_not_a_500(self):
        infos = self.infos(True)
        with mock.patch("md_extranet.views.BaseEmailMessage.send", side_effect=smtplib.SMTPException(INTERNAL_MAIL_SERVER)):
            response = self.as_alice().post(self.url, follow=True)
        self.assertEqual(response.status_code, 200)
        infos.refresh_from_db()
        self.assertFalse(infos.iscription)
        self.assertContains(response, "pas pu être envoyé")
        self.assertNotContains(response, INTERNAL_MAIL_SERVER)

    def test_another_agencys_owner_is_a_404(self):
        stranger = User.objects.create_user("carol", "carol@agence-c.fr", STRONG)
        self.client.force_login(stranger)
        self.assertEqual(self.client.post(self.url).status_code, 404)


class DeadPasswordMailTests(TestCase):
    def test_the_unused_helper_that_mailed_a_password_no_longer_exists(self):
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        self.assertFalse((root / "md_extranet" / "utily" / "functions.py").exists())
        self.assertFalse((root / "md_extranet" / "templates" / "email" / "send.html").exists())


# --------------------------------------------------------------------------------------------------------------------
# Mandats : l'adresse portée par un mandat ne change pas quand on modifie autre chose
# --------------------------------------------------------------------------------------------------------------------
class MandateAddressTests(Base):
    def setUp(self):
        super().setUp()
        self.owner = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="Proprio", email="p@exemple.test", adress="1 rue Ancienne")
        self.other_owner = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="Autre", email="a@exemple.test", adress="9 rue Nouvelle")
        mandate = make(FICHE_PROJET_MANDAT, self.alice)
        FICHE_PROJET_MANDAT.objects.filter(pk=mandate.pk).update(proprio_mandat=self.owner, adress_mandat="1 rue Ancienne", is_mandat=True)
        self.mandate = FICHE_PROJET_MANDAT.objects.get(pk=mandate.pk)
        self.url = reverse("modifier_mandat_reg", args=[self.mandate.pk])

    def payload(self, owner, observations):
        return {"proprio_mandat": owner.pk, "date_deb": self.mandate.date_deb.isoformat(), "date_fin": self.mandate.date_fin.isoformat(),
                "observations": observations, "numero_projet_mandat": self.mandate.numero_projet_mandat}

    def test_the_address_signed_on_the_mandate_does_not_change_when_the_owner_moves(self):
        FICHE_PROPRIETAIRE_locat.objects.filter(pk=self.owner.pk).update(adress="2 rue Déménagement")
        response = self.as_alice().post(self.url, self.payload(self.owner, "Observation modifiée"))
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        self.mandate.refresh_from_db()
        self.assertEqual(self.mandate.adress_mandat, "1 rue Ancienne")
        self.assertEqual(self.mandate.observations, "Observation modifiée")

    def test_the_address_follows_the_owner_when_the_owner_of_the_mandate_changes(self):
        self.as_alice().post(self.url, self.payload(self.other_owner, "Nouveau propriétaire"))
        self.mandate.refresh_from_db()
        self.assertEqual(self.mandate.adress_mandat, "9 rue Nouvelle")


class LegacyMessagesTemplateTests(TestCase):
    """Le gabarit de messages des anciennes pages ne montrait que « error » et « success » : le reste était perdu en silence."""

    def render(self, level, text):
        from django.contrib.messages.storage.base import Message
        from django.template.loader import render_to_string
        return render_to_string("messages.html", {"messages": [Message(level, text)]})

    def test_every_level_is_displayed(self):
        from django.contrib import messages
        for level, text in ((messages.SUCCESS, "Bien enregistré"), (messages.ERROR, "Quelque chose a échoué"),
                            (messages.WARNING, "Attention, à vérifier"), (messages.INFO, "Pour votre gouverne")):
            with self.subTest(level=messages.DEFAULT_TAGS[level]):
                self.assertIn(text, self.render(level, text))

    def test_the_message_is_escaped(self):
        from django.contrib import messages
        self.assertNotIn("<script>", self.render(messages.WARNING, "<script>alert(1)</script>"))
