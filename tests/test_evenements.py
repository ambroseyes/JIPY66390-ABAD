"""LIFE-1 : événements métier immuables, table de sortie dans la transaction, abonnés composables (ADR-0007).

Un événement déclenche plusieurs actions sans dupliquer la logique : chaque abonné a sa propre livraison (réussie, en échec, abandonnée).
Un abonné qui échoue ne bloque ni les autres, ni l'événement ; ses écritures sont annulées ; son erreur est notée sans aucun message
(il pourrait contenir une donnée personnelle).
"""
import io
import uuid

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase

from core import evenements
from core.evenements import MAX_TENTATIVES, distribuer, livraisons_en_echec, publier
from core.models import EvenementMetier, LivraisonEvenement, Organisation

TYPE = "demo.fait.v1"
AUTRE_TYPE = "demo.autre.v1"


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.appels = []
        self.addCleanup(evenements.reinitialiser_abonnes, evenements.abonnes_actuels())
        evenements.reinitialiser_abonnes({})

    def abonne(self, nom, type_evenement=TYPE, action=None):
        evenements.abonner(type_evenement, nom, action or (lambda evenement: self.appels.append((nom, evenement.pk))))

    def publie(self, type_evenement=TYPE, **champs):
        return publier(type_evenement, organisation=self.agence, objet=self.agence, **champs)


class PublicationTests(Base):
    def test_publishing_writes_an_immutable_fact_with_its_context(self):
        evenement = self.publie(charge={"de": "a", "vers": "b"})
        relu = EvenementMetier.objects.get(pk=evenement.pk)
        self.assertIsInstance(relu.pk, uuid.UUID)
        self.assertEqual((relu.type, relu.organisation, relu.charge), (TYPE, self.agence, {"de": "a", "vers": "b"}))
        self.assertEqual((relu.objet_type, relu.objet_id), ("core.organisation", str(self.agence.pk)))
        self.assertIsNone(relu.distribue_le)
        self.assertIsNotNone(relu.emis_le)

    def test_an_event_cannot_be_modified_after_publication(self):
        evenement = self.publie()
        evenement.type = AUTRE_TYPE
        with self.assertRaises(ValueError):
            evenement.save()
        self.assertEqual(EvenementMetier.objects.get(pk=evenement.pk).type, TYPE)

    def test_an_event_without_organisation_is_refused(self):
        with self.assertRaisesMessage(ValueError, "organisation"):
            publier(TYPE, organisation=None, objet=self.agence)

    def test_a_badly_named_event_is_refused(self):
        for mauvais in ("fait", "demo.fait", "Demo.Fait.v1", ""):
            with self.subTest(type=mauvais), self.assertRaisesMessage(ValueError, "type"):
                publier(mauvais, organisation=self.agence, objet=self.agence)
        self.assertEqual(EvenementMetier.objects.count(), 0)

    def test_the_payload_must_be_a_json_dictionary(self):
        for mauvaise in (["liste"], "texte", {"d": object()}):
            with self.subTest(charge=mauvaise), self.assertRaisesMessage(ValueError, "charge"):
                self.publie(charge=mauvaise)

    def test_events_of_one_process_share_a_correlation_identifier(self):
        premier = self.publie()
        suivant = self.publie(AUTRE_TYPE, correlation=premier.correlation)
        isole = self.publie()
        self.assertEqual(premier.correlation, suivant.correlation)
        self.assertNotEqual(premier.correlation, isole.correlation)


class PublicationHorsTransactionTests(TransactionTestCase):
    def _fixture_teardown(self):
        # Le nettoyage habituel d'un TransactionTestCase vide aussi le journal d'audit, que PostgreSQL protège (table en ajout seul) :
        # il échouerait. Comme les autres tests de ce type, on ne supprime ici que les lignes du test (tearDown).
        pass

    def tearDown(self):
        EvenementMetier.objects.all().delete()
        Organisation.objects.filter(nom="A").delete()

    def test_publishing_outside_a_transaction_is_refused(self):
        agence = Organisation.objects.create(nom="A")
        self.assertFalse(connection.in_atomic_block)
        with self.assertRaisesMessage(RuntimeError, "transaction"):
            publier(TYPE, organisation=agence, objet=agence)
        self.assertEqual(EvenementMetier.objects.count(), 0)
        with transaction.atomic():
            publier(TYPE, organisation=agence, objet=agence)
        self.assertEqual(EvenementMetier.objects.count(), 1)

    def test_a_rolled_back_transaction_leaves_no_event(self):
        agence = Organisation.objects.create(nom="A")
        with self.assertRaises(RuntimeError), transaction.atomic():
            publier(TYPE, organisation=agence, objet=agence)
            raise RuntimeError("annulation")
        self.assertEqual(EvenementMetier.objects.count(), 0)


class AbonnementTests(Base):
    def test_a_subscriber_name_is_unique(self):
        self.abonne("a")
        with self.assertRaisesMessage(ValueError, "a"):
            self.abonne("a", AUTRE_TYPE)

    def test_a_subscriber_must_listen_to_a_well_formed_event_type(self):
        with self.assertRaisesMessage(ValueError, "type"):
            evenements.abonner("mauvais", "a", lambda evenement: None)

    def test_unsubscribing_removes_it(self):
        self.abonne("a")
        evenements.desabonner("a")
        self.publie()
        distribuer()
        self.assertEqual(self.appels, [])


class DistributionTests(Base):
    def test_one_event_triggers_every_subscriber_once_without_duplicating_logic(self):
        self.abonne("notifier")
        self.abonne("classer")
        evenement = self.publie()
        resume = distribuer()
        self.assertCountEqual(self.appels, [("notifier", evenement.pk), ("classer", evenement.pk)])
        self.assertEqual((resume.evenements, resume.livrees, resume.echecs), (1, 2, 0))
        evenement.refresh_from_db()
        self.assertIsNotNone(evenement.distribue_le)

    def test_a_second_run_delivers_nothing_again(self):
        self.abonne("notifier")
        self.publie()
        distribuer()
        resume = distribuer()
        self.assertEqual(len(self.appels), 1)
        self.assertEqual((resume.evenements, resume.livrees), (0, 0))

    def test_a_subscriber_only_receives_the_event_types_it_listens_to(self):
        self.abonne("a", TYPE)
        self.abonne("b", AUTRE_TYPE)
        self.publie(AUTRE_TYPE)
        distribuer()
        self.assertEqual([nom for nom, _ in self.appels], ["b"])

    def test_the_subscriber_receives_the_event_with_its_payload(self):
        recus = []
        self.abonne("a", action=recus.append)
        self.publie(charge={"vers": "fait"})
        distribuer()
        self.assertEqual(recus[0].charge, {"vers": "fait"})
        self.assertEqual(recus[0].organisation, self.agence)

    def test_an_event_nobody_listens_to_is_marked_distributed(self):
        evenement = self.publie()
        distribuer()
        evenement.refresh_from_db()
        self.assertIsNotNone(evenement.distribue_le)

    def test_events_are_delivered_in_order_of_emission(self):
        premier, second = self.publie(), self.publie()
        self.abonne("a")
        distribuer()
        self.assertEqual([pk for _, pk in self.appels], [premier.pk, second.pk])

    def test_the_limit_caps_one_run_and_the_rest_follows_next_time(self):
        self.abonne("a")
        for _ in range(3):
            self.publie()
        self.assertEqual(distribuer(limite=2).evenements, 2)
        self.assertEqual(distribuer(limite=2).evenements, 1)
        self.assertEqual(len(self.appels), 3)


class EchecTests(Base):
    def setUp(self):
        super().setUp()
        self.reussites = []

    def abonne_qui_echoue(self, nom="casse", message="secret@client.fr", effet=None):
        def action(evenement):
            if effet:
                effet()
            raise RuntimeError(message)
        evenements.abonner(TYPE, nom, action)

    def test_a_failing_subscriber_does_not_block_the_others(self):
        self.abonne_qui_echoue()
        self.abonne("sain")
        self.publie()
        resume = distribuer()
        self.assertEqual([nom for nom, _ in self.appels], ["sain"])
        self.assertEqual((resume.livrees, resume.echecs), (1, 1))

    def test_the_failure_is_recorded_with_the_error_class_and_never_its_message(self):
        self.abonne_qui_echoue(message="jean.dupont@client.fr")
        evenement = self.publie()
        distribuer()
        livraison = LivraisonEvenement.objects.get(evenement=evenement, abonne="casse")
        self.assertEqual((livraison.tentatives, livraison.derniere_erreur, livraison.livree_le), (1, "RuntimeError", None))
        self.assertNotIn("dupont", livraison.derniere_erreur)

    def test_the_writes_of_a_failing_subscriber_are_undone(self):
        self.abonne_qui_echoue(effet=lambda: Organisation.objects.create(nom="fantome"))
        self.publie()
        distribuer()
        self.assertFalse(Organisation.objects.filter(nom="fantome").exists())

    def test_only_the_failed_delivery_is_retried_and_the_successful_one_is_not_replayed(self):
        self.abonne_qui_echoue()
        self.abonne("sain")
        evenement = self.publie()
        distribuer()
        distribuer()
        self.assertEqual([nom for nom, _ in self.appels], ["sain"])
        self.assertEqual(LivraisonEvenement.objects.get(evenement=evenement, abonne="casse").tentatives, 2)
        evenement.refresh_from_db()
        self.assertIsNone(evenement.distribue_le)

    def test_a_subscriber_that_recovers_is_delivered_on_a_later_run(self):
        etat = {"casse": True}

        def instable(evenement):
            if etat["casse"]:
                raise RuntimeError("panne")
            self.appels.append(("instable", evenement.pk))

        evenements.abonner(TYPE, "instable", instable)
        evenement = self.publie()
        distribuer()
        etat["casse"] = False
        distribuer()
        self.assertEqual(self.appels, [("instable", evenement.pk)])
        evenement.refresh_from_db()
        self.assertIsNotNone(evenement.distribue_le)

    def test_after_the_maximum_attempts_the_delivery_is_abandoned_and_reported(self):
        self.abonne_qui_echoue()
        evenement = self.publie()
        for _ in range(MAX_TENTATIVES + 2):
            distribuer()
        livraison = LivraisonEvenement.objects.get(evenement=evenement, abonne="casse")
        self.assertEqual(livraison.tentatives, MAX_TENTATIVES)
        self.assertEqual(list(livraisons_en_echec()), [livraison])
        evenement.refresh_from_db()
        self.assertIsNotNone(evenement.distribue_le, "un événement abandonné ne doit pas être relu à chaque passage")

    def test_a_successful_delivery_is_never_listed_as_failed(self):
        self.abonne("sain")
        self.publie()
        distribuer()
        self.assertEqual(list(livraisons_en_echec()), [])


class CommandeTests(Base):
    def lancer(self):
        sortie = io.StringIO()
        call_command("distribuer_evenements", stdout=sortie)
        return sortie.getvalue()

    def test_the_command_reports_what_it_delivered(self):
        self.abonne("a")
        self.publie()
        sortie = self.lancer()
        self.assertIn("1 événement", sortie)
        self.assertIn("1 livraison", sortie)

    def test_the_command_fails_loudly_when_a_delivery_was_abandoned(self):
        def casse(evenement):
            raise RuntimeError("x")

        evenements.abonner(TYPE, "casse", casse)
        self.publie()
        for _ in range(MAX_TENTATIVES - 1):
            distribuer()
        with self.assertRaisesMessage(CommandError, "casse"):
            self.lancer()
