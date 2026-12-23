"""Offres : changement de formule (évaluation en lecture seule, application atomique, idempotente, journalisée) — aucune donnée supprimée, aucun paiement simulé."""
import datetime
import unittest
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext

from abonnements.formule import appliquer, evaluer
from abonnements.models import (
    Abonnement,
    ChangementFormule,
    EvenementAbonnement,
    FonctionnalitePlan,
    Plan,
    QuotaPlan,
)
from abonnements.services import (
    AbonnementRefuseError,
    fonctionnalite_active,
    verifier_quota,
)
from core.models import Membre, Organisation, Role
from tests.support_nettoyage import supprimer_brut
from tests.test_concurrence_agence import lancer_ensemble

JOUR = datetime.date(2026, 12, 10)       # décembre : 31 jours, 22 restants (10 au 31 inclus)


def plan(code, rang, prix, famille, utilisateurs=None, agences=None, fonctions=(), preavis=30):
    p = Plan.objects.create(code=code, nom=code.title(), prix_mensuel=Decimal(prix), famille=famille, rang=rang, preavis_jours=preavis)
    for ressource, limite in (("utilisateurs", utilisateurs), ("agences", agences)):
        if limite is not None:
            QuotaPlan.objects.create(plan=p, ressource=ressource, limite=limite)
    for code_f in fonctions:
        FonctionnalitePlan.objects.create(plan=p, code=code_f)
    return p


class Base(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        self.gerant = self.membre("gerant", self.agence, Role.GERANT)
        self.collab = self.membre("collab", self.agence, Role.COLLABORATEUR)
        self.gerant_b = self.membre("gerantb", self.autre, Role.GERANT)
        self.perso = plan("personnel", 1, "0.00", "personnel", utilisateurs=1, agences=1, fonctions=("graphe",))
        self.pro = plan("professionnel", 2, "30.00", "professionnel", utilisateurs=3, agences=1, fonctions=("graphe", "export"))
        self.equipe = plan("equipe", 3, "80.00", "equipe", utilisateurs=10, agences=2, fonctions=("graphe", "export", "api"))

    def membre(self, nom, agence, role):
        user = User.objects.create_user(nom, f"{nom}@x.fr")
        Membre.objects.filter(user=user).update(organisation=agence, role=role)
        return user

    def abonner(self, p, statut=Abonnement.ACTIF, agence=None):
        return Abonnement.objects.create(organisation=agence or self.agence, plan=p, statut=statut, debut=JOUR)


class EvaluationTests(Base):
    def test_upgrade_computes_a_decimal_prorata_and_lists_new_limits_and_features(self):
        self.abonner(self.pro)
        e = evaluer(self.agence, self.equipe, JOUR)
        self.assertEqual((e.sens, e.eligible), ("montee", True))
        self.assertEqual(e.frais, (Decimal("50.00") * 22 / 31).quantize(Decimal("0.01")))
        self.assertIsInstance(e.frais, Decimal)
        self.assertEqual(e.reglement, "a_regler")
        self.assertEqual(e.nouvelles_limites["utilisateurs"], 10)
        self.assertEqual(e.fonctionnalites_activees, ("api",))
        self.assertEqual(e.fonctionnalites_desactivees, ())

    def test_evaluation_is_read_only(self):
        self.abonner(self.pro)
        with CaptureQueriesContext(connection) as requetes:
            evaluer(self.agence, self.equipe, JOUR)
        ecritures = [q["sql"] for q in requetes if q["sql"].split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}]
        self.assertEqual(ecritures, [])

    def test_trial_upgrade_has_no_fee(self):
        self.abonner(self.pro, Abonnement.ESSAI)
        e = evaluer(self.agence, self.equipe, JOUR)
        self.assertEqual((e.frais, e.reglement), (Decimal("0.00"), "sans_frais"))

    def test_downgrade_lists_overshoots_and_disabled_features_and_schedules_a_transition(self):
        self.abonner(self.equipe)
        for i in range(4):
            self.membre(f"u{i}", self.agence, Role.COLLABORATEUR)       # 2 + 4 = 6 membres > 3
        e = evaluer(self.agence, self.pro, JOUR)
        self.assertEqual(e.sens, "descente")
        self.assertEqual([(d.ressource, d.consommation, d.limite) for d in e.depassements], [("utilisateurs", 6, 3)])
        self.assertEqual(e.fonctionnalites_desactivees, ("api",))
        self.assertTrue(e.transition)
        self.assertEqual(e.effectif_le, JOUR + datetime.timedelta(days=30))
        self.assertEqual(e.frais, Decimal("0.00"))

    def test_downgrade_without_overshoot_or_lost_feature_is_immediate(self):
        autre = plan("equipe-bis", 3, "80.00", "equipe", utilisateurs=10, fonctions=("graphe", "export"))
        self.abonner(autre)
        e = evaluer(self.agence, self.pro, JOUR)
        self.assertFalse(e.transition)
        self.assertEqual(e.effectif_le, JOUR)

    def test_refusals(self):
        self.abonner(self.pro, Abonnement.IMPAYE)
        self.assertFalse(evaluer(self.agence, self.equipe, JOUR).eligible)
        Abonnement.objects.update(statut=Abonnement.ACTIF)
        self.assertFalse(evaluer(self.agence, self.pro, JOUR).eligible)              # même formule
        Plan.objects.filter(pk=self.equipe.pk).update(actif=False)
        self.assertFalse(evaluer(self.agence, Plan.objects.get(pk=self.equipe.pk), JOUR).eligible)


class ApplicationTests(Base):
    def test_upgrade_applies_plan_features_journal_and_records_amount_to_settle_without_payment(self):
        self.abonner(self.pro)
        self.assertFalse(fonctionnalite_active(self.agence, "api"))
        r = appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)
        self.assertTrue(r.cree)
        self.assertEqual(Abonnement.objects.get().plan, self.equipe)
        self.assertTrue(fonctionnalite_active(self.agence, "api"))
        c = ChangementFormule.objects.get()
        self.assertEqual((c.reglement, c.sens), ("a_regler", "montee"))
        self.assertIsInstance(c.frais, Decimal)
        self.assertEqual(EvenementAbonnement.objects.filter(abonnement=c.abonnement).count(), 1)
        from abonnements.models import PaiementRecu
        self.assertEqual(PaiementRecu.objects.count(), 0)          # aucun paiement simulé

    def test_upgrade_notifies_the_author(self):
        self.abonner(self.pro)
        with self.captureOnCommitCallbacks(execute=True):
            appliquer(self.agence, self.equipe, self.gerant, "cle-n", JOUR)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["gerant@x.fr"])

    def test_same_key_is_idempotent(self):
        self.abonner(self.pro)
        a = appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)
        b = appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)
        self.assertEqual((a.cree, b.cree, a.changement.pk), (True, False, b.changement.pk))
        self.assertEqual(ChangementFormule.objects.count(), 1)
        self.assertEqual(EvenementAbonnement.objects.count(), 1)

    def test_same_key_for_another_target_is_refused(self):
        self.abonner(self.perso)
        appliquer(self.agence, self.pro, self.gerant, "cle-1", JOUR)
        with self.assertRaisesMessage(AbonnementRefuseError, "clé"):
            appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)

    def test_second_key_after_the_change_is_refused_already_on_plan(self):
        self.abonner(self.pro)
        appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)
        with self.assertRaisesMessage(AbonnementRefuseError, "déjà"):
            appliquer(self.agence, self.equipe, self.gerant, "cle-2", JOUR)
        self.assertEqual(ChangementFormule.objects.count(), 1)

    def test_only_a_manager_of_the_agency_can_change_the_plan(self):
        self.abonner(self.pro)
        for auteur in (self.collab, self.gerant_b, None):
            with self.assertRaises(AbonnementRefuseError):
                appliquer(self.agence, self.equipe, auteur, "cle-x", JOUR)
        self.assertEqual(Abonnement.objects.get().plan, self.pro)
        self.assertEqual(ChangementFormule.objects.count(), 0)

    def test_failure_in_the_journal_rolls_everything_back(self):
        self.abonner(self.pro)
        with mock.patch("abonnements.formule.EvenementAbonnement.objects.create", side_effect=RuntimeError("panne")), self.assertRaises(RuntimeError):
            appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)
        self.assertEqual(Abonnement.objects.get().plan, self.pro)
        self.assertEqual(ChangementFormule.objects.count(), 0)

    def test_downgrade_with_overshoot_keeps_current_plan_until_the_end_of_the_notice_and_deletes_nothing(self):
        self.abonner(self.equipe)
        for i in range(4):
            self.membre(f"u{i}", self.agence, Role.COLLABORATEUR)
        membres = Membre.objects.filter(organisation=self.agence).count()
        r = appliquer(self.agence, self.pro, self.gerant, "cle-d", JOUR)
        ab = Abonnement.objects.get()
        self.assertEqual((ab.plan, ab.plan_suivant, ab.plan_suivant_le), (self.equipe, self.pro, JOUR + datetime.timedelta(days=30)))
        self.assertEqual(r.changement.depassements, [{"ressource": "utilisateurs", "consommation": 6, "limite": 3}])
        self.assertEqual(Membre.objects.filter(organisation=self.agence).count(), membres)

    def test_due_transition_is_applied_lazily_then_creations_are_blocked_but_data_stays(self):
        self.abonner(self.equipe)
        for i in range(4):
            self.membre(f"u{i}", self.agence, Role.COLLABORATEUR)
        appliquer(self.agence, self.pro, self.gerant, "cle-d", JOUR)
        membres = Membre.objects.filter(organisation=self.agence).count()
        with mock.patch("abonnements.services.date_du_jour", return_value=JOUR + datetime.timedelta(days=30)):
            self.assertFalse(fonctionnalite_active(self.agence, "api"))
            with self.assertRaisesMessage(AbonnementRefuseError, "quota"):
                verifier_quota(self.agence, "utilisateurs")
        ab = Abonnement.objects.get()
        self.assertEqual((ab.plan, ab.plan_suivant, ab.plan_suivant_le), (self.pro, None, None))
        self.assertEqual(Membre.objects.filter(organisation=self.agence).count(), membres)

    def test_before_the_end_of_the_notice_the_current_plan_still_applies(self):
        self.abonner(self.equipe)
        for i in range(4):
            self.membre(f"u{i}", self.agence, Role.COLLABORATEUR)
        appliquer(self.agence, self.pro, self.gerant, "cle-d", JOUR)
        self.assertTrue(fonctionnalite_active(self.agence, "api"))

    def test_subscription_without_plan_creates_a_trial_on_the_chosen_plan(self):
        r = appliquer(self.agence, self.pro, self.gerant, "cle-s", JOUR)
        ab = Abonnement.objects.get()
        self.assertEqual((ab.plan, ab.statut, r.changement.reglement), (self.pro, Abonnement.ESSAI, "sans_frais"))

    def test_isolation_between_agencies(self):
        self.abonner(self.pro)
        self.abonner(self.pro, agence=self.autre)
        appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR)
        self.assertEqual(Abonnement.objects.get(organisation=self.autre).plan, self.pro)
        self.assertEqual(ChangementFormule.objects.filter(abonnement__organisation=self.autre).count(), 0)

    def test_the_change_journal_is_immutable(self):
        self.abonner(self.pro)
        c = appliquer(self.agence, self.equipe, self.gerant, "cle-1", JOUR).changement
        with self.assertRaises(AbonnementRefuseError):
            c.save()
        with self.assertRaises(AbonnementRefuseError):
            ChangementFormule.objects.all().update(frais=Decimal(0))
        with self.assertRaises(AbonnementRefuseError):
            c.delete()


class QuotasTests(Base):
    def test_user_quota_blocks_invitations_with_a_readable_message(self):
        self.abonner(self.perso)
        with self.assertRaisesMessage(AbonnementRefuseError, "quota"):
            verifier_quota(self.agence, "utilisateurs")

    def test_agency_counter_counts_agencies_managed_by_the_managers(self):
        from abonnements.compteurs import compteur_de
        self.assertEqual(compteur_de("agences")(self.agence), 1)
        Membre.objects.create(user=self.gerant, organisation=self.autre, role=Role.GERANT)
        self.assertEqual(compteur_de("agences")(self.agence), 2)

    def test_agency_quota_is_enforced(self):
        self.abonner(self.pro)
        Membre.objects.create(user=self.gerant, organisation=self.autre, role=Role.GERANT)
        with self.assertRaisesMessage(AbonnementRefuseError, "quota"):
            verifier_quota(self.agence, "agences")

    def test_existing_unlimited_resource_is_untouched(self):
        self.abonner(self.pro)
        verifier_quota(self.agence, "documents")          # pas de ligne de quota : illimité


class CatalogueTests(TestCase):
    def test_seed_is_idempotent_additive_and_never_overwrites_an_existing_plan(self):
        Plan.objects.create(code="personnel", nom="Perso modifié", prix_mensuel=Decimal("1.00"))
        call_command("semer_offres", verbosity=0)
        call_command("semer_offres", verbosity=0)
        self.assertEqual(set(Plan.objects.values_list("code", flat=True)), {"personnel", "professionnel", "equipe", "entreprise"})
        self.assertEqual(Plan.objects.get(code="personnel").prix_mensuel, Decimal("1.00"))
        e = Plan.objects.get(code="entreprise")
        self.assertIsInstance(e.prix_mensuel, Decimal)
        self.assertTrue({"utilisateurs", "agences", "stockage_mo"} <= set(e.quotas.values_list("ressource", flat=True)))
        self.assertEqual(QuotaPlan.objects.filter(plan__code="professionnel", ressource="utilisateurs").count(), 1)
        rangs = list(Plan.objects.order_by("rang").values_list("code", flat=True))
        self.assertEqual(rangs[-3:], ["professionnel", "equipe", "entreprise"])


class PasDePaiementSimuleTests(TestCase):
    def test_the_module_never_creates_payments(self):
        import inspect

        import abonnements.formule as f
        self.assertNotIn("PaiementRecu", inspect.getsource(f))


@unittest.skipUnless(connection.vendor == "postgresql", "la concurrence réelle ne se prouve que sur PostgreSQL")
class ConcurrenceTests(TransactionTestCase):
    def _fixture_teardown(self):
        # Le nettoyage habituel vide aussi le journal d'audit, que PostgreSQL protège (table en ajout seul) : il échouerait.
        pass

    def tearDown(self):
        supprimer_brut(ChangementFormule.objects.filter(abonnement__organisation__nom="C"), EvenementAbonnement.objects.filter(abonnement__organisation__nom="C"),
                       Abonnement.objects.filter(organisation__nom="C"))   # clés étrangères PROTECT : avant l'agence
        Organisation.objects.filter(nom="C").delete()   # emporte en cascade membres, abonnement et changements ; l'audit n'est jamais supprimé

    def test_two_simultaneous_upgrades_apply_once(self):
        agence = Organisation.objects.create(nom="C")
        user = User.objects.create_user("gc", "gc@x.fr")
        Membre.objects.filter(user=user).update(organisation=agence, role=Role.GERANT)
        a = plan("p-a", 1, "10.00", "personnel")
        b = plan("p-b", 2, "20.00", "professionnel")
        Abonnement.objects.create(organisation=agence, plan=a, statut=Abonnement.ACTIF, debut=JOUR)
        resultats, bloque = lancer_ensemble([lambda: appliquer(agence, b, user, "k1", JOUR), lambda: appliquer(agence, b, user, "k2", JOUR)])
        self.assertFalse(bloque)
        self.assertEqual(ChangementFormule.objects.count(), 1)
        self.assertEqual(sum(isinstance(r, AbonnementRefuseError) for r in resultats), 1)
