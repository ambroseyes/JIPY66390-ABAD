"""Pannes de base de données : ce que le code livré fait réellement, éprouvé par des fautes injectées (et non lu dans le code).

Le code livré ne fait d'entrée-sortie que sur la base. Trois comportements sont prouvés ici :
- une faute SQL RÉELLE dans un abonné n'arrête ni les autres ni l'événement, et ses écritures sont annulées ;
- une panne pendant la détection ou l'exécution fait échouer la commande bruyamment, sans écriture partielle, et la reprise suivante rattrape tout ;
- une action peut donc être jouée deux fois après une panne à la clôture : elle doit être idempotente (garantie « au moins une fois »).
"""
import datetime
import io
from datetime import timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist
from django.core.management import call_command
from django.db import DatabaseError, transaction
from django.test import TestCase

from core import evenements, taches
from core.autonomie import Niveau
from core.models import EvenementMetier, LivraisonEvenement, Membre, Organisation, Permission, ReglageAutonomie, Role, Tache
from core.autonomie import regler_niveau
from core.taches import executer_taches, proposer, recuperer_bloquees, valider
from md_conformite.autonomie import EVENEMENT_APPROCHE, detecter_echeances
from md_conformite.models import EcheanceConformite
from tests.factories import make
from tests.support_autonomie import BaseAutonomie

AUJOURDHUI = datetime.date(2026, 12, 1)


class FauteSqlDansUnAbonneTests(TestCase):
    def setUp(self):
        self.addCleanup(evenements.reinitialiser_abonnes, evenements.abonnes_actuels())
        evenements.reinitialiser_abonnes({})
        self.agence = Organisation.objects.create(nom="A")
        self.appels = []

    def test_a_real_unique_constraint_violation_in_one_subscriber_is_isolated_and_recorded(self):
        def viole_une_contrainte(evenement):
            Permission.objects.create(code="donnees.lire", libelle="doublon")  # violation d'unicité réelle, levée par la base

        evenements.abonner("demo.fait.v1", "casse", viole_une_contrainte)
        evenements.abonner("demo.fait.v1", "sain", lambda evenement: self.appels.append(evenement.pk))
        with transaction.atomic():
            evenement = evenements.publier("demo.fait.v1", organisation=self.agence, objet=self.agence)
        resume = evenements.distribuer()
        self.assertEqual(self.appels, [evenement.pk], "l'abonné sain a bien été livré")
        self.assertEqual((resume.livrees, resume.echecs), (1, 1))
        livraison = LivraisonEvenement.objects.get(evenement=evenement, abonne="casse")
        self.assertEqual((livraison.tentatives, livraison.derniere_erreur), (1, "IntegrityError"))
        self.assertEqual(Permission.objects.filter(code="donnees.lire").count(), 1, "aucune écriture de l'abonné défaillant n'a survécu")


class PanneDeDetectionTests(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.user = User.objects.create_user("u", "u@x.fr")
        Membre.objects.filter(user=self.user).update(organisation=self.agence, role=Role.GERANT)
        make(EcheanceConformite, self.user, statut="a_faire", date_realisation=None, regle=None, point_de_depart=None,
             date_echeance=AUJOURDHUI + timedelta(days=5))

    def test_a_database_failure_while_announcing_leaves_nothing_behind_and_the_next_run_catches_up(self):
        with mock.patch("md_conformite.autonomie.publier", side_effect=DatabaseError("panne")), self.assertRaises(DatabaseError):
            detecter_echeances(AUJOURDHUI)
        self.assertFalse(EvenementMetier.objects.filter(type=EVENEMENT_APPROCHE).exists())
        self.assertEqual(detecter_echeances(AUJOURDHUI), 1, "la reprise annonce ce que la panne a empêché")
        self.assertEqual(detecter_echeances(AUJOURDHUI), 0, "et ne double rien")


class PanneALaClotureTests(BaseAutonomie):
    def test_a_failure_while_closing_leaves_the_task_running_then_recovery_reruns_it_at_least_once(self):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        tache, _ = proposer("demo.agir", self.agence, self.agence, titre="T", cle="k", maintenant=self.maintenant)
        valider(self.gerant, tache, maintenant=self.maintenant)
        reel = taches.effectuer_transition

        def panne_a_la_cloture(machine, objet, champ, nom, **options):
            if nom == "terminer":
                raise DatabaseError("panne")
            return reel(machine, objet, champ, nom, **options)

        with mock.patch("core.taches.effectuer_transition", side_effect=panne_a_la_cloture), self.assertRaises(DatabaseError):
            executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, self.appels), ("en_cours", [tache.pk]), "l'action a tourné, la clôture n'a pas été enregistrée")

        self.assertEqual(recuperer_bloquees(maintenant=self.maintenant + timedelta(minutes=16)), 1)
        executer_taches(maintenant=self.maintenant + timedelta(minutes=16))
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "terminee")
        self.assertEqual(self.appels, [tache.pk, tache.pk], "au moins une fois : une action à effet externe doit être idempotente")


class CommandesEnPanneTests(TestCase):
    def test_the_distribution_command_fails_loudly_on_a_database_error(self):
        with mock.patch("core.management.commands.distribuer_evenements.distribuer", side_effect=DatabaseError("panne")), \
                self.assertRaises(DatabaseError):
            call_command("distribuer_evenements", stdout=io.StringIO())

    def test_the_task_command_fails_loudly_on_a_database_error(self):
        with mock.patch("core.management.commands.executer_taches.recuperer_bloquees", side_effect=DatabaseError("panne")), \
                self.assertRaises(DatabaseError):
            call_command("executer_taches", stdout=io.StringIO())

    def test_the_deadline_command_fails_loudly_on_a_database_error(self):
        with mock.patch("md_conformite.management.commands.detecter_echeances_conformite.detecter_echeances", side_effect=DatabaseError("panne")), \
                self.assertRaises(DatabaseError):
            call_command("detecter_echeances_conformite", stdout=io.StringIO())


class PannesDesEcrituresCritiquesTests(BaseAutonomie):
    """Autres chemins d'écriture : réglage d'autonomie, création d'une tâche, verrou et enregistrement de la machine à états."""

    def test_a_failure_while_journalising_a_setting_change_leaves_no_setting_behind(self):
        definition = self.action(niveau=Niveau.AUTOMATIQUE)
        with mock.patch("core.autonomie.publier", side_effect=DatabaseError("panne")), self.assertRaises(DatabaseError):
            regler_niveau(self.gerant, self.agence, definition.code, Niveau.SEMI_AUTOMATIQUE)
        self.assertFalse(ReglageAutonomie.objects.exists(), "pas de réglage sans son entrée de journal")

    def test_a_failure_while_publishing_the_proposal_event_leaves_no_task_behind(self):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        with mock.patch("core.taches.publier", side_effect=DatabaseError("panne")), self.assertRaises(DatabaseError):
            proposer("demo.agir", self.agence, self.agence, titre="T", cle="k", maintenant=self.maintenant)
        self.assertFalse(Tache.objects.exists())

    def test_a_failure_to_take_the_row_lock_changes_nothing_and_publishes_nothing(self):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        tache, _ = proposer("demo.agir", self.agence, self.agence, titre="T", cle="k", maintenant=self.maintenant)
        with mock.patch("django.db.models.query.QuerySet.select_for_update", side_effect=DatabaseError("verrou indisponible")), \
                self.assertRaises(DatabaseError):
            valider(self.gerant, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")
        self.assertEqual(list(EvenementMetier.objects.filter(correlation=tache.correlation).values_list("type", flat=True)), ["tache.proposee.v1"])

    def test_a_failure_while_saving_the_new_state_publishes_no_event_and_keeps_the_old_state(self):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        tache, _ = proposer("demo.agir", self.agence, self.agence, titre="T", cle="k", maintenant=self.maintenant)
        with mock.patch.object(Tache, "save", side_effect=DatabaseError("écriture impossible")), self.assertRaises(DatabaseError):
            valider(self.gerant, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")
        self.assertFalse(EvenementMetier.objects.filter(type="tache.validee.v1").exists())

    def test_a_row_deleted_before_the_transition_fails_loudly_instead_of_inventing_a_state(self):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        tache, _ = proposer("demo.agir", self.agence, self.agence, titre="T", cle="k", maintenant=self.maintenant)
        Tache.objects.filter(pk=tache.pk).delete()
        with self.assertRaises(ObjectDoesNotExist):
            valider(self.gerant, tache, maintenant=self.maintenant)
        self.assertFalse(EvenementMetier.objects.filter(type="tache.validee.v1").exists())
