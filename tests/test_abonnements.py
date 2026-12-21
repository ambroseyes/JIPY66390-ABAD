"""SAAS-1 : plans, quotas, essai et cycle de vie d'une agence — une couche de facturation INDÉPENDANTE des modules métier.

Règles testées : un essai a une fin ; les transitions de statut sont explicites, historisées et réservées à l'exploitant ; l'accès se dégrade
(complet → lecture seule → bloqué) sans jamais toucher aux données ; un quota dépassé refuse l'ajout, jamais la lecture ; une agence sans
abonnement reste pleinement servie (existant conservé) ; une agence n'est jamais affectée par l'abonnement d'une autre ; la couche n'importe
aucun module métier.
"""
import datetime
from decimal import Decimal
from unittest import mock
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from abonnements.models import Abonnement, EvenementAbonnement, FonctionnalitePlan, Plan, QuotaPlan
from abonnements.services import (AbonnementRefuseError, QuotaDepasseError, acces, changer_statut, fonctionnalite_active, souscrire_essai,
                                  verifier_quota)
from core.invitations import inviter
from core.models import Membre, Organisation, Role
from core.politiques import InvitationRefuseeError

AUJOURDHUI = datetime.date(2026, 12, 1)


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        self.gerant = self.membre("gerant", self.agence, Role.GERANT)
        self.exploitant = User.objects.create_superuser("exploitant", "ops@x.fr", "x")
        self.plan = Plan.objects.create(code="pro", nom="Pro", prix_mensuel=Decimal("49.90"), essai_jours=14)
        QuotaPlan.objects.create(plan=self.plan, ressource="utilisateurs", limite=2)
        FonctionnalitePlan.objects.create(plan=self.plan, code="graphe")

    def membre(self, nom, agence, role=Role.COLLABORATEUR):
        user = User.objects.create_user(nom, f"{nom}@x.fr")
        Membre.objects.filter(user=user).update(organisation=agence, role=role)
        return user


class EssaiEtStatutsTests(Base):
    def test_a_trial_has_an_end_date_and_one_subscription_per_agency(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        self.assertEqual((abonnement.statut, abonnement.essai_fin), (Abonnement.ESSAI, AUJOURDHUI + datetime.timedelta(days=14)))
        with self.assertRaisesMessage(AbonnementRefuseError, "déjà"):
            souscrire_essai(self.agence, self.plan, AUJOURDHUI)

    def test_an_inactive_plan_cannot_be_subscribed(self):
        Plan.objects.filter(pk=self.plan.pk).update(actif=False)
        with self.assertRaisesMessage(AbonnementRefuseError, "plan"):
            souscrire_essai(self.agence, Plan.objects.get(pk=self.plan.pk), AUJOURDHUI)

    def test_transitions_are_explicit_recorded_and_reserved_to_the_operator(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        changer_statut(abonnement.pk, Abonnement.ACTIF, self.exploitant, "premier paiement reçu")
        changer_statut(abonnement.pk, Abonnement.IMPAYE, self.exploitant, "prélèvement rejeté")
        self.assertEqual(list(EvenementAbonnement.objects.values_list("de_statut", "vers_statut", "motif", "auteur")),
                         [("essai", "actif", "premier paiement reçu", self.exploitant.pk),
                          ("actif", "impaye", "prélèvement rejeté", self.exploitant.pk)])
        with self.assertRaisesMessage(AbonnementRefuseError, "exploitant"):
            changer_statut(abonnement.pk, Abonnement.ACTIF, self.gerant, "je paie")

    def test_forbidden_transitions_and_missing_reason_are_refused_and_cancelled_is_final(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        with self.assertRaisesMessage(AbonnementRefuseError, "transition"):
            changer_statut(abonnement.pk, Abonnement.IMPAYE, self.exploitant, "x")        # un essai ne devient pas impayé
        with self.assertRaisesMessage(AbonnementRefuseError, "motif"):
            changer_statut(abonnement.pk, Abonnement.RESILIE, self.exploitant, " ")
        changer_statut(abonnement.pk, Abonnement.RESILIE, self.exploitant, "départ du client")
        with self.assertRaisesMessage(AbonnementRefuseError, "transition"):
            changer_statut(abonnement.pk, Abonnement.ACTIF, self.exploitant, "retour")
        with self.assertRaisesMessage(AbonnementRefuseError, "introuvable"):
            changer_statut(0, Abonnement.ACTIF, self.exploitant, "x")

    def test_history_lines_are_immutable_and_the_database_refuses_unknown_statuses(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        changer_statut(abonnement.pk, Abonnement.ACTIF, self.exploitant, "ok")
        with self.assertRaises(AbonnementRefuseError):
            EvenementAbonnement.objects.all().delete()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Abonnement.objects.filter(pk=abonnement.pk).update(statut="inconnu")


class AccesEtFonctionnalitesTests(Base):
    def test_access_degrades_with_the_status_and_the_end_of_the_trial(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        fin = abonnement.essai_fin
        cas = [(AUJOURDHUI, "complet"), (fin, "complet"), (fin + datetime.timedelta(days=1), "bloque")]    # D-SAAS-2 : essai terminé = fermé, plus lecture seule
        for jour, attendu in cas:
            with self.subTest(jour=jour):
                self.assertEqual(acces(self.agence, jour), attendu)
        for statut, attendu in ((Abonnement.ACTIF, "complet"), (Abonnement.IMPAYE, "complet"), (Abonnement.SUSPENDU, "lecture"),
                                (Abonnement.RESILIE, "lecture")):          # résilié = lecture seule (données conservées)
            Abonnement.objects.filter(pk=abonnement.pk).update(statut=statut)
            with self.subTest(statut=statut):
                self.assertEqual(acces(self.agence, AUJOURDHUI), attendu)

    def test_an_agency_without_subscription_keeps_full_access_and_every_feature(self):
        self.assertEqual(acces(self.agence, AUJOURDHUI), "complet")
        self.assertTrue(fonctionnalite_active(self.agence, "graphe"))

    def test_a_feature_is_active_only_if_the_plan_includes_it(self):
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        self.assertTrue(fonctionnalite_active(self.agence, "graphe"))
        self.assertFalse(fonctionnalite_active(self.agence, "export_comptable"))


class QuotasTests(Base):
    def test_a_quota_refuses_the_addition_that_would_exceed_it_but_allows_the_limit(self):
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)          # 1 membre (le gérant), limite 2
        verifier_quota(self.agence, "utilisateurs", en_plus=1)
        self.membre("deuxieme", self.agence)
        with self.assertRaisesMessage(QuotaDepasseError, "utilisateurs"):
            verifier_quota(self.agence, "utilisateurs", en_plus=1)

    def test_no_quota_row_means_unlimited_zero_means_forbidden_and_an_unknown_resource_is_an_error(self):
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        QuotaPlan.objects.create(plan=self.plan, ressource="documents", limite=0)
        with self.assertRaises(QuotaDepasseError):
            verifier_quota(self.agence, "documents", en_plus=1)
        with self.assertRaisesMessage(AbonnementRefuseError, "compteur"):
            verifier_quota(self.agence, "ressource_inventee", en_plus=1)

    def test_without_subscription_nothing_is_limited(self):
        verifier_quota(self.agence, "utilisateurs", en_plus=1000)

    def test_inviting_beyond_the_seats_is_refused_counting_pending_invitations(self):
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)          # limite 2 : gérant + 1 invité
        inviter(organisation=self.agence, email="a@x.fr", role="collaborateur", invite_par=self.gerant)
        with self.assertRaises(InvitationRefuseeError):
            inviter(organisation=self.agence, email="b@x.fr", role="collaborateur", invite_par=self.gerant)

    def test_another_agency_is_not_limited_by_this_agencys_plan(self):
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        inviter(organisation=self.autre, email="c@x.fr", role="collaborateur", invite_par=self.gerant)
        inviter(organisation=self.autre, email="d@x.fr", role="collaborateur", invite_par=self.gerant)


class CycleDeVieDansLesRequetesTests(Base):
    def url(self):
        return reverse("index_annones")

    def ecrire(self):
        return self.client.post(reverse("add_classGD"), {"name": "Classeur"})

    @mock.patch("abonnements.middleware.timezone.localdate", return_value=AUJOURDHUI)  # l'essai date de AUJOURDHUI : on fige l'horloge de la requête
    def test_suspended_means_read_only_cancelled_means_blocked_and_the_login_page_stays_reachable(self, _horloge):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        self.client.force_login(self.gerant)
        self.assertEqual(self.client.get(self.url()).status_code, 200)
        Abonnement.objects.filter(pk=abonnement.pk).update(statut=Abonnement.SUSPENDU)
        self.assertEqual((self.client.get(self.url()).status_code, self.ecrire().status_code), (200, 402))
        Abonnement.objects.filter(pk=abonnement.pk).update(statut=Abonnement.RESILIE)
        self.assertEqual((self.client.get(self.url()).status_code, self.ecrire().status_code), (200, 402))      # résilié : lecture seule, jamais de suppression
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 200)
        self.assertEqual(self.client.get(reverse("healthz")).status_code, 200)

    def test_an_expired_trial_is_closed_and_a_paid_plan_is_not(self):
        abonnement = souscrire_essai(self.agence, self.plan, datetime.date(2020, 1, 1))
        self.client.force_login(self.gerant)
        self.assertEqual((self.client.get(self.url()).status_code, self.ecrire().status_code), (402, 402))     # D-SAAS-2 : fermé, y compris en lecture
        changer_statut(abonnement.pk, Abonnement.ACTIF, self.exploitant, "payé")
        self.assertNotEqual(self.ecrire().status_code, 402)

    def test_the_block_message_is_readable_and_leaks_nothing_technical(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        Abonnement.objects.filter(pk=abonnement.pk).update(statut=Abonnement.RESILIE)
        self.client.force_login(self.gerant)
        reponse = self.ecrire()
        self.assertContains(reponse, "abonnement", status_code=402)
        self.assertNotContains(reponse, "Traceback", status_code=402)

    def test_another_agency_is_unaffected_by_a_cancelled_neighbour(self):
        abonnement = souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        Abonnement.objects.filter(pk=abonnement.pk).update(statut=Abonnement.RESILIE)
        autre_gerant = self.membre("autre_gerant", self.autre, Role.GERANT)
        self.client.force_login(autre_gerant)
        self.assertEqual(self.client.get(self.url()).status_code, 200)


class IndependanceTests(TestCase):
    def test_billing_never_imports_a_business_module(self):
        racine = Path(settings.BASE_DIR) / "abonnements"
        for chemin in racine.rglob("*.py"):
            if "migrations" in chemin.parts:
                continue
            texte = chemin.read_text(encoding="utf-8")
            for ligne in texte.splitlines():
                if ligne.startswith(("from ", "import ")):
                    self.assertNotRegex(ligne, r"^(from|import) (md_|annonces)", f"{chemin.name} : {ligne}")


class InvitationVerrouEtRevocationTests(Base):
    """D-SAAS-10 : le quota est contrôlé sous le verrou de l'agence, et la ré-invitation d'une adresse déjà invitée n'est pas refusée à la limite."""

    def test_reinviting_a_pending_address_at_the_limit_is_allowed_because_the_old_invitation_is_revoked_first(self):
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)          # limite 2 : gérant + 1 invité
        inviter(organisation=self.agence, email="a@x.fr", role="collaborateur", invite_par=self.gerant)
        inviter(organisation=self.agence, email="a@x.fr", role="collaborateur", invite_par=self.gerant)

    def test_a_refused_invitation_does_not_revoke_the_existing_one(self):
        from core.models import Invitation
        souscrire_essai(self.agence, self.plan, AUJOURDHUI)
        inviter(organisation=self.agence, email="a@x.fr", role="collaborateur", invite_par=self.gerant)
        with self.assertRaises(InvitationRefuseeError):
            inviter(organisation=self.agence, email="b@x.fr", role="collaborateur", invite_par=self.gerant)
        self.assertEqual(Invitation.objects.filter(organisation=self.agence, email="a@x.fr", revoquee_le__isnull=True).count(), 1)

    def test_the_quota_is_checked_under_the_agency_lock(self):
        from unittest import mock
        with mock.patch("core.invitations.verrouiller_agence") as verrou:
            inviter(organisation=self.agence, email="c@x.fr", role="collaborateur", invite_par=self.gerant)
        verrou.assert_called_once_with(self.agence)


class PanneDuControleDAbonnementTests(Base):
    """Si la base ne répond pas pendant le contrôle d'abonnement : 503 lisible, JAMAIS un accès ouvert faute de savoir."""

    def test_a_database_error_during_the_check_is_a_503_with_the_readable_message_and_no_technical_detail(self):
        from unittest import mock

        from django.db import OperationalError
        self.client.force_login(self.gerant)
        with mock.patch("abonnements.middleware.Abonnement.objects") as objets, self.assertLogs("abonnements.middleware", level="ERROR"):
            objets.filter.side_effect = OperationalError("detail-secret-de-base")
            reponse = self.client.get(reverse("index_annones"))
        self.assertContains(reponse, "momentanément indisponible", status_code=503)
        self.assertNotContains(reponse, "detail-secret-de-base", status_code=503)


    def test_a_failure_while_loading_the_signed_in_user_is_the_same_503_not_a_500(self):
        """Sessions en cache (D-QA-2) : la session se lit sans la base, mais l'utilisateur, lui, vient de la base."""
        from unittest import mock

        from django.db import OperationalError
        self.client.force_login(self.gerant)
        with mock.patch("django.contrib.auth.get_user", side_effect=OperationalError("detail-secret-de-base")), \
                self.assertLogs("abonnements.middleware", level="ERROR"):
            reponse = self.client.get(reverse("index_annones"))
        self.assertContains(reponse, "momentanément indisponible", status_code=503)
        self.assertNotContains(reponse, "detail-secret-de-base", status_code=503)


    def test_a_failure_of_the_unpaid_start_lookup_alone_is_the_same_503_with_the_user_loaded_normally(self):
        """La branche propre à l'impayé : l'utilisateur et l'abonnement se chargent, seule la recherche de la date d'impayé échoue."""
        from unittest import mock

        from django.db import OperationalError
        Abonnement.objects.create(organisation=self.agence, plan=self.plan, statut=Abonnement.IMPAYE, debut=AUJOURDHUI)
        self.client.force_login(self.gerant)
        with mock.patch("abonnements.middleware.impaye_depuis", side_effect=OperationalError("detail-secret-de-base")), \
                self.assertLogs("abonnements.middleware", level="ERROR"):
            reponse = self.client.get(reverse("index_annones"))
        self.assertContains(reponse, "momentanément indisponible", status_code=503)
        self.assertNotIn("detail-secret-de-base", reponse.content.decode())
        self.assertEqual(reponse["Retry-After"], "30")


class CommandeAttribuerTests(Base):
    def test_a_database_error_during_the_lookup_is_a_clear_command_error_without_technical_detail(self):
        from io import StringIO
        from unittest import mock

        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.db import OperationalError
        with mock.patch("abonnements.management.commands.attribuer_abonnement.Organisation.objects") as objets, \
                self.assertLogs("abonnements.management.commands.attribuer_abonnement", level="ERROR"):
            objets.get.side_effect = OperationalError("detail-secret-de-base")
            with self.assertRaises(CommandError) as contexte:
                call_command("attribuer_abonnement", self.agence.pk, self.plan.code, stdout=StringIO())
        self.assertIn("indisponible", str(contexte.exception))
        self.assertNotIn("detail-secret-de-base", str(contexte.exception))
