"""LIFE-1 : machines à états explicites et composables (ADR-0014).

Une machine est une DONNÉE immuable (états, transitions, permission, garde, effet, événement) : elle se valide à la construction,
s'applique sans base (`appliquer`) et se persiste dans une seule transaction avec l'événement (`effectuer_transition`).
"""
import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase

from core.catalogue import DONNEES_SUPPRIMER
from core.machine import (EtatSourceInvalide, GardeRefusee, MachineAEtats, PermissionRefusee, Transition, TransitionInconnue,
                          appliquer, effectuer_transition)
from core.models import Membre, Organisation, Role
from md_conformite.cycle import MACHINE_ECHEANCE
from md_conformite.models import EcheanceConformite
from tests.factories import make


def machine(**changes):
    parametres = dict(
        nom="demo", etats=("brouillon", "valide", "clos"), initial="brouillon",
        transitions=(Transition("valider", ("brouillon",), "valide", "demo.valide.v1"),
                     Transition("clore", ("valide",), "clos", "demo.clos.v1")))
    return MachineAEtats(**{**parametres, **changes})


class ConstructionTests(TestCase):
    def test_a_valid_machine_lists_its_states_and_the_possible_transitions(self):
        m = machine()
        self.assertEqual(m.etats, ("brouillon", "valide", "clos"))
        self.assertEqual([t.nom for t in m.possibles("brouillon")], ["valider"])
        self.assertEqual(m.possibles("clos"), ())
        self.assertEqual(m.etats_finaux, ("clos",))

    def test_an_unknown_initial_state_is_refused(self):
        with self.assertRaisesMessage(ValueError, "initial"):
            machine(initial="inconnu")

    def test_a_transition_to_or_from_an_unknown_state_is_refused(self):
        with self.assertRaisesMessage(ValueError, "inconnu"):
            machine(transitions=(Transition("x", ("brouillon",), "inconnu", "demo.x.v1"),))
        with self.assertRaisesMessage(ValueError, "inconnu"):
            machine(transitions=(Transition("x", ("fantome",), "valide", "demo.x.v1"),))

    def test_two_transitions_cannot_share_a_name(self):
        with self.assertRaisesMessage(ValueError, "valider"):
            machine(transitions=(Transition("valider", ("brouillon",), "valide", "demo.a.v1"),
                                 Transition("valider", ("valide",), "clos", "demo.b.v1")))

    def test_a_state_that_cannot_be_reached_is_refused(self):
        with self.assertRaisesMessage(ValueError, "clos"):
            machine(transitions=(Transition("valider", ("brouillon",), "valide", "demo.valide.v1"),))

    def test_an_event_type_must_be_a_versioned_past_fact_name(self):
        for mauvais in ("valide", "demo.valide", "Demo.Valide.v1", "demo.valide.v", ""):
            with self.subTest(evenement=mauvais), self.assertRaisesMessage(ValueError, "événement"):
                Transition("valider", ("brouillon",), "valide", mauvais)

    def test_a_transition_needs_at_least_one_source(self):
        with self.assertRaisesMessage(ValueError, "source"):
            Transition("valider", (), "valide", "demo.valide.v1")


class AppliquerTests(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.gerant = self.utilisateur("gerant", Role.GERANT, self.agence)
        self.collaborateur = self.utilisateur("collab", Role.COLLABORATEUR, self.agence)
        self.etranger = self.utilisateur("etranger", Role.GERANT, Organisation.objects.create(nom="B"))

    @staticmethod
    def utilisateur(nom, role, agence):
        user = User.objects.create_user(nom, f"{nom}@x.fr")
        Membre.objects.filter(user=user).update(role=role, organisation=agence)
        return user

    def test_an_allowed_transition_returns_the_new_state_and_the_event_to_publish(self):
        resultat = appliquer(machine(), "brouillon", "valider")
        self.assertEqual((resultat.etat_avant, resultat.etat_apres, resultat.transition, resultat.evenement),
                         ("brouillon", "valide", "valider", "demo.valide.v1"))

    def test_an_unknown_transition_is_refused(self):
        with self.assertRaises(TransitionInconnue):
            appliquer(machine(), "brouillon", "detruire")

    def test_a_transition_from_the_wrong_state_is_refused_and_names_both_states(self):
        with self.assertRaises(EtatSourceInvalide) as erreur:
            appliquer(machine(), "valide", "valider")
        self.assertIn("valide", str(erreur.exception))
        self.assertIn("brouillon", str(erreur.exception))

    def test_a_final_state_has_no_way_out(self):
        for nom in ("valider", "clore"):
            with self.subTest(transition=nom), self.assertRaises(EtatSourceInvalide):
                appliquer(machine(), "clos", nom)

    def test_a_state_outside_the_machine_is_refused_even_for_a_known_transition(self):
        with self.assertRaises(EtatSourceInvalide):
            appliquer(machine(), "etat_corrompu", "valider")

    def test_a_transition_with_a_permission_is_denied_without_a_user(self):
        m = machine(transitions=(Transition("valider", ("brouillon",), "valide", "demo.valide.v1", permission=DONNEES_SUPPRIMER),
                                 Transition("clore", ("valide",), "clos", "demo.clos.v1")))
        for utilisateur in (None, self.collaborateur):
            with self.subTest(utilisateur=utilisateur), self.assertRaises(PermissionRefusee):
                appliquer(m, "brouillon", "valider", user=utilisateur, organisation=self.agence)
        self.assertEqual(appliquer(m, "brouillon", "valider", user=self.gerant, organisation=self.agence).etat_apres, "valide")

    def test_a_permission_is_not_valid_in_another_organisation(self):
        m = machine(transitions=(Transition("valider", ("brouillon",), "valide", "demo.valide.v1", permission=DONNEES_SUPPRIMER),
                                 Transition("clore", ("valide",), "clos", "demo.clos.v1")))
        with self.assertRaises(PermissionRefusee):
            appliquer(m, "brouillon", "valider", user=self.etranger, organisation=self.agence)

    def test_a_protected_transition_needs_an_organisation_even_for_a_manager(self):
        m = machine(transitions=(Transition("valider", ("brouillon",), "valide", "demo.valide.v1", permission=DONNEES_SUPPRIMER),
                                 Transition("clore", ("valide",), "clos", "demo.clos.v1")))
        with self.assertRaises(PermissionRefusee):
            appliquer(m, "brouillon", "valider", user=self.gerant, organisation=None)

    def test_a_transition_without_permission_needs_no_user(self):
        self.assertEqual(appliquer(machine(), "brouillon", "valider").etat_apres, "valide")

    def test_a_guard_can_refuse_with_a_reason_and_receives_the_object_and_the_context(self):
        vus = []

        def garde(objet, user, contexte):
            vus.append((objet, user, dict(contexte)))
            return None if contexte.get("piece") else "pièce manquante"

        m = machine(transitions=(Transition("valider", ("brouillon",), "valide", "demo.valide.v1", garde=garde),
                                 Transition("clore", ("valide",), "clos", "demo.clos.v1")))
        with self.assertRaisesMessage(GardeRefusee, "pièce manquante"):
            appliquer(m, "brouillon", "valider", objet="OBJ", user=self.gerant, contexte={})
        self.assertEqual(appliquer(m, "brouillon", "valider", objet="OBJ", user=self.gerant, contexte={"piece": 1}).etat_apres, "valide")
        self.assertEqual(vus[-1], ("OBJ", self.gerant, {"piece": 1}))

    def test_the_order_of_checks_is_state_then_permission_then_guard(self):
        appelee = []
        m = machine(transitions=(
            Transition("valider", ("brouillon",), "valide", "demo.valide.v1", permission=DONNEES_SUPPRIMER,
                       garde=lambda *a: appelee.append(1)),
            Transition("clore", ("valide",), "clos", "demo.clos.v1")))
        with self.assertRaises(EtatSourceInvalide):
            appliquer(m, "valide", "valider", user=self.collaborateur, organisation=self.agence)
        with self.assertRaises(PermissionRefusee):
            appliquer(m, "brouillon", "valider", user=self.collaborateur, organisation=self.agence)
        self.assertEqual(appelee, [], "la garde ne doit pas s'exécuter pour quelqu'un qui n'a pas le droit")


class EcheanceConformiteTests(TestCase):
    """La machine de référence reproduit les règles que `md_conformite.views` applique à la main aujourd'hui."""

    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.moi = User.objects.create_user("moi", "moi@x.fr")
        Membre.objects.filter(user=self.moi).update(organisation=self.agence)
        self.echeance = make(EcheanceConformite, self.moi, statut="a_faire", date_realisation=None, regle=None, point_de_depart=None)

    def faite(self, **donnees):
        return effectuer_transition(MACHINE_ECHEANCE, self.echeance, "statut", "marquer_faite", user=self.moi,
                                    organisation=self.agence, contexte=donnees)

    def test_the_machine_states_are_exactly_the_model_statuses(self):
        self.assertEqual(set(MACHINE_ECHEANCE.etats), {valeur for valeur, _ in EcheanceConformite.STATUTS})
        self.assertEqual(MACHINE_ECHEANCE.initial, EcheanceConformite.A_FAIRE)

    def test_marking_done_sets_the_state_and_the_date_and_satisfies_the_database_constraint(self):
        resultat, evenement = self.faite(date_realisation=datetime.date(2026, 11, 30))
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), ("fait", datetime.date(2026, 11, 30)))
        self.assertEqual(resultat.etat_apres, "fait")
        self.assertEqual(evenement.type, "echeance_conformite.faite.v1")

    def test_the_modification_timestamp_of_the_object_is_refreshed(self):
        passe = datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc)
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(modifie_le=passe)
        self.faite(date_realisation=datetime.date(2026, 11, 30))
        self.echeance.refresh_from_db()
        self.assertGreater(self.echeance.modifie_le, passe)

    def test_marking_done_without_a_date_is_refused_and_nothing_changes(self):
        with self.assertRaises(GardeRefusee):
            self.faite()
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), ("a_faire", None))

    def test_a_date_in_a_wrong_form_is_refused(self):
        with self.assertRaises(GardeRefusee):
            self.faite(date_realisation="2026-11-30")

    def test_marking_done_twice_is_refused(self):
        self.faite(date_realisation=datetime.date(2026, 11, 30))
        with self.assertRaises(EtatSourceInvalide):
            self.faite(date_realisation=datetime.date(2026, 12, 1))

    def test_reopening_clears_the_date_and_goes_back_to_to_do(self):
        self.faite(date_realisation=datetime.date(2026, 11, 30))
        resultat, evenement = effectuer_transition(MACHINE_ECHEANCE, self.echeance, "statut", "rouvrir", user=self.moi,
                                                   organisation=self.agence)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), ("a_faire", None))
        self.assertEqual(evenement.type, "echeance_conformite.rouverte.v1")

    def test_reopening_something_not_done_is_refused(self):
        with self.assertRaises(EtatSourceInvalide):
            effectuer_transition(MACHINE_ECHEANCE, self.echeance, "statut", "rouvrir", user=self.moi, organisation=self.agence)

    def test_the_event_records_who_what_where_and_from_to_without_the_free_text(self):
        _, evenement = self.faite(date_realisation=datetime.date(2026, 11, 30))
        self.assertEqual(evenement.organisation, self.agence)
        self.assertEqual(evenement.acteur, self.moi)
        self.assertEqual((evenement.objet_type, evenement.objet_id), ("md_conformite.echeanceconformite", str(self.echeance.pk)))
        self.assertEqual(evenement.charge, {"transition": "marquer_faite", "de": "a_faire", "vers": "fait"})

    def test_a_failure_while_publishing_the_event_undoes_the_state_change(self):
        with mock.patch("core.machine.publier", side_effect=RuntimeError("panne")), self.assertRaises(RuntimeError):
            self.faite(date_realisation=datetime.date(2026, 11, 30))
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), ("a_faire", None))

    def test_the_state_is_read_again_under_lock_not_taken_from_a_stale_copy(self):
        copie_perimee = EcheanceConformite.objects.get(pk=self.echeance.pk)
        self.faite(date_realisation=datetime.date(2026, 11, 30))
        with self.assertRaises(EtatSourceInvalide):
            effectuer_transition(MACHINE_ECHEANCE, copie_perimee, "statut", "marquer_faite", user=self.moi, organisation=self.agence,
                                 contexte={"date_realisation": datetime.date(2026, 12, 2)})
