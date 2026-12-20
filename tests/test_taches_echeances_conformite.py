"""AUTO-1, scénario réel « échéance contractuelle » sur les échéances de conformité existantes.

Détecter (commande planifiée) -> événement -> déclencheur -> tâche à faire par une personne (suggestion) -> clôture VÉRIFIÉE sur la fiche réelle.
Rien n'est simulé : mêmes tables, mêmes événements, mêmes permissions que la production.
"""
import datetime
import io

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from core import evenements
from core.machine import GardeRefusee, PermissionRefusee
from core.models import (
    EvenementMetier,
    LivraisonEvenement,
    Membre,
    Organisation,
    Role,
    Tache,
)
from core.taches import acquitter, annuler, executer_taches
from md_conformite.autonomie import (
    ACTION_SUIVRE,
    DELAI_PREAVIS_JOURS,
    EVENEMENT_APPROCHE,
    detecter_echeances,
)
from md_conformite.models import EcheanceConformite
from tests.factories import make

AUJOURDHUI = datetime.date(2026, 12, 1)
MAINTENANT = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=datetime.UTC)


def membre(nom, role, agence):
    user = User.objects.create_user(nom, f"{nom}@x.fr")
    Membre.objects.filter(user=user).update(role=role, organisation=agence)
    return user


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        self.gerant = membre("gerant", Role.GERANT, self.agence)
        self.collab = membre("collab", Role.COLLABORATEUR, self.agence)
        self.etranger = membre("etranger", Role.GERANT, self.autre)

    def echeance(self, jours, owner=None, **champs):
        return make(EcheanceConformite, owner or self.collab, statut="a_faire", date_realisation=None, regle=None, point_de_depart=None,
                    date_echeance=AUJOURDHUI + datetime.timedelta(days=jours), **champs)

    def flux(self):
        evenements.distribuer()
        return Tache.objects.order_by("cree_le", "pk")


class DetectionTests(Base):
    def test_an_open_deadline_inside_the_horizon_is_announced_to_its_own_agency(self):
        echeance = self.echeance(10)
        self.assertEqual(detecter_echeances(AUJOURDHUI), 1)
        evenement = EvenementMetier.objects.get(type=EVENEMENT_APPROCHE)
        self.assertEqual((evenement.organisation, evenement.objet_type, evenement.objet_id),
                         (self.agence, "md_conformite.echeanceconformite", str(echeance.pk)))
        self.assertEqual(evenement.charge["jours"], 10)

    def test_the_horizon_is_inclusive_and_later_or_finished_deadlines_are_ignored(self):
        self.echeance(DELAI_PREAVIS_JOURS)
        self.echeance(DELAI_PREAVIS_JOURS + 1)
        fait = self.echeance(5)
        EcheanceConformite.objects.filter(pk=fait.pk).update(statut="fait", date_realisation=AUJOURDHUI)
        self.assertEqual(detecter_echeances(AUJOURDHUI), 1)

    def test_an_overdue_deadline_is_announced_with_negative_days(self):
        self.echeance(-4)
        detecter_echeances(AUJOURDHUI)
        self.assertEqual(EvenementMetier.objects.get(type=EVENEMENT_APPROCHE).charge["jours"], -4)

    def test_scanning_again_announces_nothing_new_but_a_new_due_date_is_a_new_announcement(self):
        echeance = self.echeance(10)
        detecter_echeances(AUJOURDHUI)
        self.assertEqual(detecter_echeances(AUJOURDHUI), 0)
        self.assertEqual(detecter_echeances(AUJOURDHUI + datetime.timedelta(days=1)), 0)
        EcheanceConformite.objects.filter(pk=echeance.pk).update(date_echeance=AUJOURDHUI + datetime.timedelta(days=20))
        self.assertEqual(detecter_echeances(AUJOURDHUI), 1)

    def test_an_owner_without_agency_is_skipped(self):
        self.echeance(3, owner=self.collab)
        Membre.objects.filter(user=self.collab).delete()
        self.assertEqual(detecter_echeances(AUJOURDHUI), 0)

    def test_each_agency_is_announced_to_itself(self):
        self.echeance(3)
        self.echeance(4, owner=self.etranger)
        detecter_echeances(AUJOURDHUI)
        self.assertEqual({e.organisation for e in EvenementMetier.objects.filter(type=EVENEMENT_APPROCHE)}, {self.agence, self.autre})


class ScenarioTests(Base):
    def test_the_whole_chain_ends_with_a_closure_checked_against_the_real_deadline(self):
        echeance = self.echeance(5, intitule="Contrôle ascenseur")
        detecter_echeances(AUJOURDHUI)
        tache, = self.flux()
        evenement = EvenementMetier.objects.get(type=EVENEMENT_APPROCHE)
        self.assertEqual((tache.code_action, tache.statut, tache.niveau, tache.organisation), (ACTION_SUIVRE, "proposee", "assiste", self.agence))
        self.assertEqual((tache.objet_type, tache.objet_id, tache.correlation), ("md_conformite.echeanceconformite", str(echeance.pk), evenement.correlation))
        self.assertIn("Contrôle ascenseur", tache.titre)
        self.assertIn("06/12/2026", tache.titre)

        with self.assertRaisesMessage(GardeRefusee, "n'est pas marquée comme faite"):
            acquitter(self.collab, tache, maintenant=MAINTENANT)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")

        EcheanceConformite.objects.filter(pk=echeance.pk).update(statut="fait", date_realisation=AUJOURDHUI)
        acquitter(self.collab, tache, maintenant=MAINTENANT)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "terminee")
        journal = [e.type for e in EvenementMetier.objects.filter(correlation=tache.correlation).order_by("emis_le", "pk")]
        self.assertEqual(journal, [EVENEMENT_APPROCHE, "tache.proposee.v1", "tache.acquittee.v1"])

    def test_the_priority_follows_the_urgency(self):
        self.echeance(-1)
        self.echeance(7)
        self.echeance(8)
        detecter_echeances(AUJOURDHUI)
        priorites = {int(t.charge["jours"]): t.priorite for t in self.flux()}
        self.assertEqual(priorites, {-1: 1, 7: 2, 8: 3})

    def test_redelivering_the_event_creates_no_second_task(self):
        self.echeance(5)
        detecter_echeances(AUJOURDHUI)
        self.flux()
        EvenementMetier.objects.update(distribue_le=None)
        from core.models import LivraisonEvenement
        LivraisonEvenement.objects.update(livree_le=None)
        self.assertEqual(self.flux().count(), 1)

    def test_a_deleted_deadline_creates_no_task_and_an_existing_task_is_cancelled_not_acknowledged(self):
        supprimee = self.echeance(5)
        gardee = self.echeance(6)
        detecter_echeances(AUJOURDHUI)
        supprimee.delete()
        taches = list(self.flux())
        self.assertEqual(len(taches), 1)
        self.assertFalse(LivraisonEvenement.objects.filter(livree_le__isnull=True).exists(),
                         "un objet disparu n'est pas une panne : la livraison est réussie, sans tâche")
        gardee.delete()
        with self.assertRaisesMessage(GardeRefusee, "n'existe plus"):
            acquitter(self.collab, taches[0], maintenant=MAINTENANT)
        annuler(self.collab, taches[0], maintenant=MAINTENANT)
        taches[0].refresh_from_db()
        self.assertEqual(taches[0].statut, "annulee")

    def test_a_task_of_one_agency_can_not_be_closed_with_the_deadline_of_another(self):
        ailleurs = self.echeance(5, owner=self.etranger)
        EcheanceConformite.objects.filter(pk=ailleurs.pk).update(statut="fait", date_realisation=AUJOURDHUI)
        tache = Tache.objects.create(
            organisation=self.agence, code_action=ACTION_SUIVRE, titre="T", objet_type="md_conformite.echeanceconformite",
            objet_id=str(ailleurs.pk), cle="forge", niveau="assiste", echeance_validation=MAINTENANT, execution_prevue_le=MAINTENANT)
        with self.assertRaisesMessage(GardeRefusee, "n'existe plus"):
            acquitter(self.collab, tache, maintenant=MAINTENANT)

    def test_a_task_pointing_to_a_malformed_object_identifier_cannot_be_closed(self):
        tache = Tache.objects.create(
            organisation=self.agence, code_action=ACTION_SUIVRE, titre="T", objet_type="md_conformite.echeanceconformite",
            objet_id="pas-un-nombre", cle="mal-forme", niveau="assiste", echeance_validation=MAINTENANT, execution_prevue_le=MAINTENANT)
        with self.assertRaisesMessage(GardeRefusee, "n'existe plus"):
            acquitter(self.collab, tache, maintenant=MAINTENANT)

    def test_another_agency_cannot_acknowledge_nor_a_reader(self):
        self.echeance(5)
        detecter_echeances(AUJOURDHUI)
        tache, = self.flux()
        lecteur = membre("lecteur", Role.LECTURE_SEULE, self.agence)
        for qui in (self.etranger, lecteur):
            with self.subTest(qui=qui.username), self.assertRaises(PermissionRefusee):
                acquitter(qui, tache, maintenant=MAINTENANT)

    def test_the_system_never_executes_a_human_task(self):
        self.echeance(5)
        detecter_echeances(AUJOURDHUI)
        self.flux()
        self.assertEqual(executer_taches(maintenant=MAINTENANT + datetime.timedelta(days=30)).executees, 0)


class CommandesTests(Base):
    def test_the_scan_command_reports_what_it_announced(self):
        self.echeance(5)
        sortie = io.StringIO()
        call_command("detecter_echeances_conformite", stdout=sortie)
        self.assertIn("1 échéance", sortie.getvalue())

    def test_the_run_command_reports_and_fails_loudly_while_a_task_has_failed(self):
        sortie = io.StringIO()
        call_command("executer_taches", stdout=sortie)
        self.assertIn("0 tâche", sortie.getvalue())
        Tache.objects.create(
            organisation=self.agence, code_action=ACTION_SUIVRE, titre="Tâche en échec", objet_type="core.organisation", objet_id="1",
            cle="e1", niveau="semi_automatique", statut="echouee", echeance_validation=MAINTENANT, execution_prevue_le=MAINTENANT)
        with self.assertRaisesMessage(CommandError, "1 tâche"):
            call_command("executer_taches", stdout=io.StringIO())


class ClotureAutomatiqueTests(Base):
    """AUTO-7 : marquer une échéance « faite » clôt sa tâche de suivi, par le même chemin vérifié que « Marquer comme traitée »."""

    def setUp(self):
        super().setUp()
        self.echeance_ouverte = self.echeance(5)
        detecter_echeances(AUJOURDHUI)
        (self.tache,) = list(self.flux())
        self.client.force_login(self.collab)

    def marquer(self, echeance=None, user=None):
        if user:
            self.client.force_login(user)
        return self.client.post(reverse("marquer_echeance_faite", args=[(echeance or self.echeance_ouverte).pk]),
                                {"date_realisation": AUJOURDHUI.isoformat()})

    def test_marking_the_deadline_done_closes_its_follow_up_task(self):
        self.assertEqual(self.tache.statut, "proposee")
        self.marquer()
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "terminee")

    def test_the_task_of_another_deadline_stays_open(self):
        autre = self.echeance(6)
        detecter_echeances(AUJOURDHUI)
        self.flux()
        self.marquer(autre)
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "proposee")

    def test_a_reopened_deadline_does_not_resurrect_the_closed_task_and_marking_twice_is_harmless(self):
        self.marquer()
        self.client.post(reverse("rouvrir_echeance_conformite", args=[self.echeance_ouverte.pk]))
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "terminee")
        self.assertEqual(self.marquer().status_code, 302)

    def test_a_refused_closure_never_blocks_marking_the_deadline_done(self):
        from unittest import mock

        from core.machine import GardeRefusee

        with mock.patch("md_conformite.autonomie.acquitter", side_effect=GardeRefusee("non")):
            self.marquer()
        self.echeance_ouverte.refresh_from_db()
        self.assertEqual(self.echeance_ouverte.statut, "fait")
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "proposee")
