"""AUTO-1 : le moteur de tâches. Détecter, proposer, faire valider, exécuter, réessayer, escalader, annuler, reprendre, vérifier la clôture.

Chaque passage d'état est une transition de la machine `MACHINE_TACHE` (permission, garde, événement dans la même transaction) : le
journal est la table d'événements, rattachée à la tâche par sa corrélation.
"""
from datetime import timedelta

from core import evenements
from core.autonomie import Niveau, Risque
from core.declencheurs import declencher
from core.machine import EtatSourceInvalide, GardeRefusee, PermissionRefusee, TransitionInconnue
from core.models import EvenementMetier, Organisation, Tache
from core.taches import (MACHINE_TACHE, _executer_une, _transitionner, acquitter, annuler, escalader_en_retard, executer_taches, proposer, recuperer_bloquees,
                         reprendre, refuser, rouvrir, taches_de_l_agence, valider)
from tests.support_autonomie import BaseAutonomie


class Base(BaseAutonomie):
    def propose(self, code="demo.agir", **champs):
        champs.setdefault("cle", f"{code}:{Tache.objects.count()}")
        champs.setdefault("titre", "Titre")
        tache, _ = proposer(code, self.agence, self.agence, maintenant=self.maintenant, **champs)
        return tache

    def types(self, tache):
        return [e.type for e in EvenementMetier.objects.filter(correlation=tache.correlation).order_by("emis_le", "pk")]


class ProposerTests(Base):
    def test_a_semi_automatic_task_waits_for_a_person_with_a_snapshot_of_its_rules(self):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE, max_tentatives=4, delai_validation=timedelta(hours=6))
        tache = self.propose(priorite=2, charge={"jours": 3})
        self.assertEqual((tache.statut, tache.niveau, tache.risque_eleve, tache.priorite), ("proposee", "semi_automatique", False, 2))
        self.assertEqual((tache.organisation, tache.max_tentatives, tache.tentatives, tache.charge), (self.agence, 4, 0, {"jours": 3}))
        self.assertEqual(tache.echeance_validation, self.maintenant + timedelta(hours=6))
        self.assertEqual((tache.objet_type, tache.objet_id), ("core.organisation", str(self.agence.pk)))
        self.assertEqual(self.types(tache), ["tache.proposee.v1"])

    def test_proposing_twice_with_the_same_key_returns_the_same_task_and_one_event(self):
        self.action()
        premiere, creee = proposer("demo.agir", self.agence, self.agence, titre="T", cle="k1", maintenant=self.maintenant)
        seconde, creee_bis = proposer("demo.agir", self.agence, self.agence, titre="T", cle="k1", maintenant=self.maintenant)
        self.assertEqual((premiere.pk, creee, creee_bis), (seconde.pk, True, False))
        self.assertEqual((Tache.objects.count(), EvenementMetier.objects.filter(type="tache.proposee.v1").count()), (1, 1))

    def test_the_same_key_in_another_agency_is_another_task(self):
        self.action()
        proposer("demo.agir", self.agence, self.agence, titre="T", cle="k1", maintenant=self.maintenant)
        proposer("demo.agir", self.autre_agence, self.autre_agence, titre="T", cle="k1", maintenant=self.maintenant)
        self.assertEqual(Tache.objects.count(), 2)

    def test_a_low_risk_automatic_action_is_validated_by_the_system_without_anyone(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        tache = self.propose()
        self.assertEqual((tache.statut, tache.niveau, tache.validee_par), ("validee", "automatique", None))
        self.assertIsNotNone(tache.validee_le)
        self.assertEqual(self.types(tache), ["tache.proposee.v1", "tache.validee.v1"])

    def test_a_risky_action_never_validates_itself_even_if_the_agency_asked_for_automatic(self):
        self.action(risque=Risque(financier=True), niveau=Niveau.SEMI_AUTOMATIQUE)
        from core.models import ReglageAutonomie
        ReglageAutonomie.objects.create(organisation=self.agence, code_action="demo.agir", niveau=Niveau.AUTOMATIQUE)
        tache = self.propose()
        self.assertEqual((tache.statut, tache.niveau, tache.risque_eleve), ("proposee", "semi_automatique", True))

    def test_the_agency_level_lowered_to_assisted_turns_the_task_into_a_suggestion(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        from core.models import ReglageAutonomie
        ReglageAutonomie.objects.create(organisation=self.agence, code_action="demo.agir", niveau=Niveau.ASSISTE)
        self.assertEqual(self.propose().niveau, "assiste")

    def test_an_unknown_action_or_a_bad_priority_is_refused_and_nothing_is_written(self):
        self.action()
        with self.assertRaises(KeyError):
            proposer("inconnue.x", self.agence, self.agence, titre="T", cle="k", maintenant=self.maintenant)
        for mauvaise in (0, 5, "haute"):
            with self.subTest(priorite=mauvaise), self.assertRaisesMessage(ValueError, "priorité"):
                proposer("demo.agir", self.agence, self.agence, titre="T", cle="k", priorite=mauvaise, maintenant=self.maintenant)
        self.assertFalse(Tache.objects.exists())

    def test_tasks_are_listed_per_agency_only(self):
        self.action()
        mienne = self.propose()
        proposer("demo.agir", self.autre_agence, self.autre_agence, titre="T", cle="k", maintenant=self.maintenant)
        self.assertEqual(list(taches_de_l_agence(self.collab)), [mienne])
        self.assertEqual(taches_de_l_agence(None).count(), 0)


class ValidationTests(Base):
    def test_a_collaborator_validates_a_low_risk_task_and_the_journal_says_who_and_when(self):
        self.action()
        tache = self.propose()
        valider(self.collab, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.validee_par, tache.validee_le), ("validee", self.collab, self.maintenant))
        evenement = EvenementMetier.objects.get(type="tache.validee.v1")
        self.assertEqual((evenement.acteur, evenement.organisation, evenement.correlation), (self.collab, self.agence, tache.correlation))
        self.assertEqual(evenement.charge["de"], "proposee")

    def test_a_high_risk_task_needs_the_manager(self):
        self.action(risque=Risque(juridique=True))
        tache = self.propose()
        with self.assertRaises(PermissionRefusee):
            valider(self.collab, tache, maintenant=self.maintenant)
        valider(self.gerant, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "validee")

    def test_nobody_from_another_agency_nor_a_reader_can_validate(self):
        self.action()
        tache = self.propose()
        for qui in (self.etranger, self.lecteur, None):
            with self.subTest(qui=getattr(qui, "username", None)), self.assertRaises(PermissionRefusee):
                valider(qui, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.validee_par), ("proposee", None))

    def test_a_suggestion_cannot_be_validated_it_is_done_by_hand_then_acknowledged(self):
        self.action(handler=None, niveau=Niveau.ASSISTE)
        tache = self.propose()
        with self.assertRaises(GardeRefusee):
            valider(self.gerant, tache, maintenant=self.maintenant)

    def test_a_task_is_validated_once(self):
        self.action()
        tache = self.propose()
        valider(self.gerant, tache, maintenant=self.maintenant)
        with self.assertRaises(EtatSourceInvalide):
            valider(self.gerant, tache, maintenant=self.maintenant)

    def test_refusing_closes_the_task_without_running_it(self):
        self.action()
        tache = self.propose()
        refuser(self.collab, tache, maintenant=self.maintenant)
        executer_taches(maintenant=self.maintenant + timedelta(days=1))
        tache.refresh_from_db()
        self.assertEqual((tache.statut, self.appels), ("refusee", []))
        self.assertIn("tache.refusee.v1", self.types(tache))

    def test_a_refused_task_can_be_reopened_for_a_new_decision(self):
        self.action()
        tache = self.propose()
        refuser(self.gerant, tache, maintenant=self.maintenant)
        plus_tard = self.maintenant + timedelta(days=5)
        rouvrir(self.gerant, tache, maintenant=plus_tard)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")
        self.assertEqual(tache.echeance_validation, plus_tard + timedelta(days=2), "un nouveau délai de décision repart de la réouverture")
        self.assertIsNone(tache.validee_par)


class ExecutionTests(Base):
    def valide(self, **champs):
        tache = self.propose(**champs)
        valider(self.gerant, tache, maintenant=self.maintenant)
        return tache

    def test_a_validated_due_task_is_executed_once_with_a_journal_of_its_steps(self):
        self.action()
        tache = self.valide()
        resume = executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.tentatives, self.appels), ("terminee", 1, [tache.pk]))
        self.assertEqual((resume.executees, resume.reussies, resume.reessais, resume.echecs), (1, 1, 0, 0))
        self.assertEqual(self.types(tache), ["tache.proposee.v1", "tache.validee.v1", "tache.demarree.v1", "tache.terminee.v1"])
        executer_taches(maintenant=self.maintenant)
        self.assertEqual(self.appels, [tache.pk], "une tâche terminée ne se rejoue jamais")

    def test_a_task_not_yet_validated_is_never_executed(self):
        self.action()
        self.propose()
        executer_taches(maintenant=self.maintenant + timedelta(days=30))
        self.assertEqual(self.appels, [])

    def test_a_suggestion_is_never_executed_by_the_system(self):
        self.action(handler=None, niveau=Niveau.ASSISTE)
        self.propose()
        self.assertEqual(executer_taches(maintenant=self.maintenant).executees, 0)

    def test_a_task_with_a_delay_waits_for_its_date(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        tache = self.propose(delai=timedelta(hours=2))
        self.assertEqual(tache.execution_prevue_le, self.maintenant + timedelta(hours=2))
        executer_taches(maintenant=self.maintenant + timedelta(hours=1))
        self.assertEqual(self.appels, [])
        executer_taches(maintenant=self.maintenant + timedelta(hours=2))
        self.assertEqual(self.appels, [tache.pk])

    def test_urgent_tasks_go_first_then_the_oldest(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        basse = self.propose(priorite=4)
        urgente = self.propose(priorite=1)
        moyenne = self.propose(priorite=3)
        executer_taches(maintenant=self.maintenant)
        self.assertEqual(self.appels, [urgente.pk, moyenne.pk, basse.pk])

    def test_the_limit_caps_one_run(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        for _ in range(3):
            self.propose()
        self.assertEqual(executer_taches(maintenant=self.maintenant, limite=2).executees, 2)
        self.assertEqual(executer_taches(maintenant=self.maintenant, limite=2).executees, 1)

    def test_a_failing_handler_is_retried_later_with_a_growing_wait_and_only_the_error_class_is_kept(self):
        def casse(tache):
            raise RuntimeError("jean.dupont@client.fr")

        self.action(handler=casse, max_tentatives=3)
        tache = self.valide()
        resume = executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.tentatives, tache.derniere_erreur), ("validee", 1, "RuntimeError"))
        self.assertEqual(tache.execution_prevue_le, self.maintenant + timedelta(minutes=1))
        self.assertEqual((resume.reessais, resume.echecs), (1, 0))
        executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.tentatives, 1, "pas de nouvel essai avant la date prévue")
        executer_taches(maintenant=self.maintenant + timedelta(minutes=1))
        tache.refresh_from_db()
        self.assertEqual((tache.tentatives, tache.execution_prevue_le), (2, self.maintenant + timedelta(minutes=3)))
        self.assertNotIn("dupont", tache.derniere_erreur)

    def test_after_the_last_attempt_the_task_fails_and_is_reported(self):
        def casse(tache):
            raise RuntimeError("x")

        self.action(handler=casse, max_tentatives=2)
        tache = self.valide()
        executer_taches(maintenant=self.maintenant)
        resume = executer_taches(maintenant=self.maintenant + timedelta(hours=1))
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.tentatives, resume.echecs), ("echouee", 2, 1))
        self.assertIn("tache.echouee.v1", self.types(tache))
        executer_taches(maintenant=self.maintenant + timedelta(days=1))
        tache.refresh_from_db()
        self.assertEqual(tache.tentatives, 2, "une tâche échouée ne se rejoue pas seule")

    def test_the_writes_of_a_failing_handler_are_undone(self):
        def casse(tache):
            Organisation.objects.create(nom="fantome")
            raise RuntimeError("x")

        self.action(handler=casse)
        self.valide()
        executer_taches(maintenant=self.maintenant)
        self.assertFalse(Organisation.objects.filter(nom="fantome").exists())

    def test_a_failed_closure_check_counts_as_a_failed_attempt_and_the_task_is_not_closed(self):
        self.action(verifier=lambda tache: "le contrat n'est pas signé", max_tentatives=2)
        tache = self.valide()
        executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.derniere_erreur, self.appels), ("validee", "VerificationEchouee", [tache.pk]))
        executer_taches(maintenant=self.maintenant + timedelta(hours=1))
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "echouee")

    def test_a_manager_can_resume_a_failed_task_which_then_runs_again(self):
        etat = {"casse": True}

        def instable(tache):
            if etat["casse"]:
                raise RuntimeError("x")
            self.appels.append(tache.pk)

        self.action(handler=instable, max_tentatives=1)
        tache = self.valide()
        executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "echouee")
        with self.assertRaises(PermissionRefusee):
            reprendre(self.lecteur, tache, maintenant=self.maintenant)
        etat["casse"] = False
        reprendre(self.collab, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.tentatives, tache.derniere_erreur), ("validee", 0, ""))
        executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, self.appels), ("terminee", [tache.pk]))
        self.assertIn("tache.reprise.v1", self.types(tache))

    def test_resuming_a_high_risk_task_needs_the_manager(self):
        def casse(tache):
            raise RuntimeError("x")

        self.action(handler=casse, risque=Risque(financier=True), max_tentatives=1)
        tache = self.valide()
        executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        with self.assertRaises(PermissionRefusee):
            reprendre(self.collab, tache, maintenant=self.maintenant)
        reprendre(self.gerant, tache, maintenant=self.maintenant)


class ConcurrenceTests(Base):
    def test_a_task_already_taken_by_another_worker_is_skipped_without_running_twice(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        tache = self.propose()
        Tache.objects.filter(pk=tache.pk).update(statut="en_cours")
        self.assertIsNone(_executer_une(tache.pk, self.maintenant))
        self.assertEqual(self.appels, [])


class AnnulationEtReprisePlanifieeTests(Base):
    def test_a_cancelled_task_is_not_executed_and_can_be_reopened_for_a_new_decision(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        tache = self.propose()
        annuler(self.collab, tache, maintenant=self.maintenant)
        executer_taches(maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, self.appels), ("annulee", []))
        rouvrir(self.gerant, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "proposee")

    def test_a_running_or_finished_task_cannot_be_cancelled(self):
        self.action(niveau=Niveau.AUTOMATIQUE)
        tache = self.propose()
        executer_taches(maintenant=self.maintenant)
        with self.assertRaises(EtatSourceInvalide):
            annuler(self.gerant, tache, maintenant=self.maintenant)
        Tache.objects.filter(pk=tache.pk).update(statut="en_cours")
        with self.assertRaises(EtatSourceInvalide):
            annuler(self.gerant, tache, maintenant=self.maintenant)

    def test_only_people_allowed_to_validate_can_cancel(self):
        self.action()
        tache = self.propose()
        for qui in (self.lecteur, self.etranger):
            with self.subTest(qui=qui.username), self.assertRaises(PermissionRefusee):
                annuler(qui, tache, maintenant=self.maintenant)

    def test_a_task_stuck_in_progress_after_a_crash_is_put_back_and_counts_as_an_attempt(self):
        self.action(max_tentatives=3)
        tache = self.propose()
        valider(self.gerant, tache, maintenant=self.maintenant)
        Tache.objects.filter(pk=tache.pk).update(statut="en_cours", tentatives=1, demarree_le=self.maintenant)
        self.assertEqual(recuperer_bloquees(maintenant=self.maintenant + timedelta(minutes=5)), 0, "trop récent")
        self.assertEqual(recuperer_bloquees(maintenant=self.maintenant + timedelta(minutes=16)), 1)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.tentatives, tache.derniere_erreur), ("validee", 1, "Interrompue"))
        self.assertIn("tache.recuperee.v1", self.types(tache))

    def test_a_stuck_task_out_of_attempts_fails_instead_of_looping(self):
        self.action(max_tentatives=1)
        tache = self.propose()
        valider(self.gerant, tache, maintenant=self.maintenant)
        Tache.objects.filter(pk=tache.pk).update(statut="en_cours", tentatives=1, demarree_le=self.maintenant)
        recuperer_bloquees(maintenant=self.maintenant + timedelta(hours=1))
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "echouee")


class EscaladeTests(Base):
    def test_a_task_nobody_validated_in_time_is_escalated_with_a_higher_priority(self):
        self.action(delai_validation=timedelta(hours=4))
        tache = self.propose(priorite=3)
        self.assertEqual(escalader_en_retard(maintenant=self.maintenant + timedelta(hours=3)), 0)
        self.assertEqual(escalader_en_retard(maintenant=self.maintenant + timedelta(hours=5)), 1)
        tache.refresh_from_db()
        self.assertEqual((tache.statut, tache.priorite), ("escaladee", 2))
        self.assertIn("tache.escaladee.v1", self.types(tache))
        self.assertEqual(escalader_en_retard(maintenant=self.maintenant + timedelta(days=9)), 0, "une seule escalade")

    def test_an_escalated_task_can_still_be_validated_or_refused(self):
        self.action(delai_validation=timedelta(hours=1))
        validee, refusee = self.propose(), self.propose()
        escalader_en_retard(maintenant=self.maintenant + timedelta(hours=2))
        valider(self.gerant, validee, maintenant=self.maintenant + timedelta(hours=3))
        refuser(self.gerant, refusee, maintenant=self.maintenant + timedelta(hours=3))
        validee.refresh_from_db(), refusee.refresh_from_db()
        self.assertEqual((validee.statut, refusee.statut), ("validee", "refusee"))

    def test_the_priority_never_goes_above_the_most_urgent_level(self):
        self.action(delai_validation=timedelta(hours=1))
        tache = self.propose(priorite=1)
        escalader_en_retard(maintenant=self.maintenant + timedelta(hours=2))
        tache.refresh_from_db()
        self.assertEqual(tache.priorite, 1)

    def test_validated_and_finished_tasks_are_not_escalated(self):
        self.action(delai_validation=timedelta(hours=1))
        tache = self.propose()
        valider(self.gerant, tache, maintenant=self.maintenant)
        self.assertEqual(escalader_en_retard(maintenant=self.maintenant + timedelta(days=1)), 0)


class AcquittementTests(Base):
    def test_a_suggestion_is_acknowledged_once_the_work_is_checked(self):
        verifiee = {"ok": False}
        self.action(handler=None, niveau=Niveau.ASSISTE,
                    verifier=lambda tache: None if verifiee["ok"] else "le travail n'est pas fait")
        tache = self.propose()
        with self.assertRaisesMessage(GardeRefusee, "le travail n'est pas fait"):
            acquitter(self.collab, tache, maintenant=self.maintenant)
        verifiee["ok"] = True
        acquitter(self.collab, tache, maintenant=self.maintenant)
        tache.refresh_from_db()
        self.assertEqual(tache.statut, "terminee")
        self.assertIn("tache.acquittee.v1", self.types(tache))

    def test_a_task_the_system_executes_is_not_acknowledged_by_hand(self):
        self.action()
        tache = self.propose()
        with self.assertRaises(GardeRefusee):
            acquitter(self.gerant, tache, maintenant=self.maintenant)

    def test_only_people_who_can_write_in_the_agency_acknowledge(self):
        self.action(handler=None, niveau=Niveau.ASSISTE)
        tache = self.propose()
        for qui in (self.lecteur, self.etranger):
            with self.subTest(qui=qui.username), self.assertRaises(PermissionRefusee):
                acquitter(qui, tache, maintenant=self.maintenant)


class GardesDeLaMachineTests(Base):
    """Défense en profondeur : même si un service se trompe de transition, la machine refuse."""

    def test_the_system_can_never_validate_a_risky_or_non_automatic_task_on_its_own(self):
        self.action(risque=Risque(financier=True), niveau=Niveau.SEMI_AUTOMATIQUE)
        self.action("demo.semi", niveau=Niveau.SEMI_AUTOMATIQUE)
        for code in ("demo.agir", "demo.semi"):
            with self.subTest(action=code):
                tache = self.propose(code)
                with self.assertRaises(GardeRefusee):
                    _transitionner(tache, "valider_auto", maintenant=self.maintenant)

    def test_the_ordinary_validation_refuses_a_risky_task_even_for_the_manager(self):
        self.action(risque=Risque(juridique=True))
        tache = self.propose()
        with self.assertRaises(GardeRefusee):
            _transitionner(tache, "valider", user=self.gerant, maintenant=self.maintenant)

    def test_the_ordinary_resumption_refuses_a_risky_task_even_for_the_manager(self):
        self.action(risque=Risque(juridique=True))
        tache = self.propose()
        Tache.objects.filter(pk=tache.pk).update(statut="echouee")
        with self.assertRaises(GardeRefusee):
            _transitionner(tache, "reprendre", user=self.gerant, maintenant=self.maintenant)

    def test_the_system_never_starts_a_suggestion_or_an_unvalidated_or_early_task(self):
        self.action(handler=None, niveau=Niveau.ASSISTE)
        suggestion = self.propose()
        Tache.objects.filter(pk=suggestion.pk).update(statut="validee")
        with self.assertRaises(GardeRefusee):
            _transitionner(suggestion, "demarrer", maintenant=self.maintenant)
        self.action("demo.tot")
        tache = self.propose("demo.tot", delai=timedelta(hours=1))
        Tache.objects.filter(pk=tache.pk).update(statut="validee")
        with self.assertRaises(GardeRefusee):
            _transitionner(tache, "demarrer", maintenant=self.maintenant)

    def test_the_system_cannot_escalate_before_the_deadline_nor_fail_a_task_with_attempts_left(self):
        self.action()
        tache = self.propose()
        with self.assertRaises(GardeRefusee):
            _transitionner(tache, "escalader", maintenant=self.maintenant)
        Tache.objects.filter(pk=tache.pk).update(statut="en_cours", tentatives=1)
        with self.assertRaises(GardeRefusee):
            _transitionner(tache, "echouer", maintenant=self.maintenant, erreur="X")
        Tache.objects.filter(pk=tache.pk).update(tentatives=3)
        with self.assertRaises(GardeRefusee):
            _transitionner(tache, "reessayer", maintenant=self.maintenant, erreur="X")


class MachineTests(Base):
    def test_the_task_machine_is_consistent_and_has_no_way_out_of_a_finished_task(self):
        self.assertEqual(MACHINE_TACHE.initial, "proposee")
        self.assertEqual(set(MACHINE_TACHE.etats), {"proposee", "escaladee", "validee", "en_cours", "terminee", "echouee", "refusee", "annulee"})
        self.assertEqual(MACHINE_TACHE.etats_finaux, ("terminee",))

    def test_an_unknown_transition_is_refused(self):
        with self.assertRaises(TransitionInconnue):
            MACHINE_TACHE.par_nom("detruire")


class DeclencheurTests(Base):
    def declenche(self, **champs):
        self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        declencher("demo", evenement="demo.fait.v1", action="demo.agir", titre=lambda e: "Réagir", **champs)

    def publie(self, **charge):
        from django.db import transaction
        with transaction.atomic():
            return evenements.publier("demo.fait.v1", organisation=self.agence, objet=self.agence, charge=charge)

    def test_an_event_triggers_a_task_in_the_same_agency_linked_to_the_event_chain(self):
        self.declenche()
        evenement = self.publie()
        evenements.distribuer()
        tache = Tache.objects.get()
        self.assertEqual((tache.organisation, tache.statut, tache.correlation, tache.evenement_source), (self.agence, "proposee", evenement.correlation, evenement.pk))
        self.assertEqual((tache.objet_type, tache.objet_id), ("core.organisation", str(self.agence.pk)))

    def test_a_redelivered_event_never_creates_a_second_task(self):
        self.declenche()
        evenement = self.publie()
        evenements.distribuer()
        from core.models import LivraisonEvenement
        LivraisonEvenement.objects.filter(evenement=evenement).update(livree_le=None)
        EvenementMetier.objects.filter(pk=evenement.pk).update(distribue_le=None)
        evenements.distribuer()
        self.assertEqual(Tache.objects.count(), 1)

    def test_a_condition_decides_whether_to_react(self):
        self.declenche(condition=lambda e: e.charge.get("urgent") is True)
        self.publie(urgent=False)
        evenements.distribuer()
        self.assertFalse(Tache.objects.exists())
        self.publie(urgent=True)
        evenements.distribuer()
        self.assertEqual(Tache.objects.count(), 1)

    def test_priority_and_delay_can_depend_on_the_event(self):
        self.declenche(priorite=lambda e: e.charge["p"], delai=lambda e: timedelta(hours=e.charge["h"]))
        self.publie(p=1, h=5)
        evenements.distribuer()
        tache = Tache.objects.get()
        self.assertEqual(tache.priorite, 1)
        self.assertEqual(tache.execution_prevue_le - tache.cree_le, timedelta(hours=5), "mesuré depuis la création")

    def test_a_trigger_is_named_once_and_listens_to_a_valid_event(self):
        self.declenche()
        with self.assertRaisesMessage(ValueError, "demo"):
            declencher("demo", evenement="demo.fait.v1", action="demo.agir", titre=lambda e: "x")
        with self.assertRaises(ValueError):
            declencher("autre", evenement="mauvais", action="demo.agir", titre=lambda e: "x")
        with self.assertRaises(KeyError):
            declencher("sans_action", evenement="demo.fait.v1", action="inconnue.x", titre=lambda e: "x")
