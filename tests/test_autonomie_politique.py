"""AUTO-1 : politique d'autonomie. Trois niveaux, plafonnés par le risque : une action financière, juridique, irréversible ou sensible
ne s'exécute JAMAIS sans validation humaine, quel que soit le réglage de l'agence ; une action sans exécuteur reste une suggestion.
"""
from datetime import timedelta

from core.autonomie import (ActionDef, Niveau, PermissionRefusee, Risque, action_de, enregistrer_action, niveau_effectif, plafond,
                            regler_niveau)
from core.models import EvenementMetier, ReglageAutonomie
from tests.support_autonomie import BaseAutonomie


def rien(tache):
    return None


class RisqueEtPlafondTests(BaseAutonomie):
    def test_a_risk_is_high_as_soon_as_one_criterion_applies(self):
        self.assertFalse(Risque().eleve)
        for critere in ("financier", "juridique", "irreversible", "sensible"):
            with self.subTest(critere=critere):
                self.assertTrue(Risque(**{critere: True}).eleve)

    def test_the_ceiling_follows_the_risk_and_the_presence_of_an_executor(self):
        self.assertEqual(plafond(self.action("a.faible.v", risque=Risque(), niveau=Niveau.AUTOMATIQUE)), Niveau.AUTOMATIQUE)
        self.assertEqual(plafond(self.action("a.eleve.v", risque=Risque(financier=True))), Niveau.SEMI_AUTOMATIQUE)
        self.assertEqual(plafond(self.action("a.humain.v", handler=None, niveau=Niveau.ASSISTE)), Niveau.ASSISTE)

    def test_an_action_cannot_default_above_its_ceiling(self):
        with self.assertRaisesMessage(ValueError, "plafond"):
            ActionDef(code="a.b", libelle="x", risque=Risque(juridique=True), niveau_defaut=Niveau.AUTOMATIQUE, handler=rien)
        with self.assertRaisesMessage(ValueError, "plafond"):
            ActionDef(code="a.b", libelle="x", risque=Risque(), niveau_defaut=Niveau.SEMI_AUTOMATIQUE, handler=None)

    def test_a_malformed_code_or_a_zero_attempt_budget_is_refused(self):
        for code in ("", "Majuscule", "sans_point", "a..b"):
            with self.subTest(code=code), self.assertRaisesMessage(ValueError, "code"):
                ActionDef(code=code, libelle="x", risque=Risque(), niveau_defaut=Niveau.ASSISTE, handler=None)
        with self.assertRaisesMessage(ValueError, "tentative"):
            ActionDef(code="a.b", libelle="x", risque=Risque(), niveau_defaut=Niveau.SEMI_AUTOMATIQUE, handler=rien, max_tentatives=0)

    def test_the_validation_permission_follows_the_risk(self):
        self.assertEqual(self.action("a.faible.v").permission_validation, "taches.valider")
        self.assertEqual(self.action("a.eleve.v", risque=Risque(sensible=True)).permission_validation, "taches.valider_sensible")

    def test_an_action_is_registered_once_and_found_by_code(self):
        definition = self.action("a.unique.v")
        self.assertIs(action_de("a.unique.v"), definition)
        with self.assertRaisesMessage(ValueError, "a.unique.v"):
            enregistrer_action(definition)
        with self.assertRaisesMessage(KeyError, "inconnue.x"):
            action_de("inconnue.x")


class NiveauEffectifTests(BaseAutonomie):
    def test_the_default_level_applies_without_a_setting(self):
        definition = self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        self.assertEqual(niveau_effectif(self.agence, definition), Niveau.SEMI_AUTOMATIQUE)

    def test_an_agency_can_lower_the_level(self):
        definition = self.action(niveau=Niveau.AUTOMATIQUE)
        ReglageAutonomie.objects.create(organisation=self.agence, code_action=definition.code, niveau=Niveau.ASSISTE)
        self.assertEqual(niveau_effectif(self.agence, definition), Niveau.ASSISTE)

    def test_a_setting_above_the_ceiling_is_clamped_even_if_it_got_into_the_database(self):
        definition = self.action(risque=Risque(financier=True), niveau=Niveau.SEMI_AUTOMATIQUE)
        ReglageAutonomie.objects.create(organisation=self.agence, code_action=definition.code, niveau=Niveau.AUTOMATIQUE)
        self.assertEqual(niveau_effectif(self.agence, definition), Niveau.SEMI_AUTOMATIQUE)

    def test_the_setting_of_another_agency_is_not_applied(self):
        definition = self.action(niveau=Niveau.AUTOMATIQUE)
        ReglageAutonomie.objects.create(organisation=self.autre_agence, code_action=definition.code, niveau=Niveau.ASSISTE)
        self.assertEqual(niveau_effectif(self.agence, definition), Niveau.AUTOMATIQUE)


class ReglerNiveauTests(BaseAutonomie):
    def test_the_manager_lowers_the_level_and_the_change_is_journalised(self):
        definition = self.action(niveau=Niveau.AUTOMATIQUE)
        regler_niveau(self.gerant, self.agence, definition.code, Niveau.SEMI_AUTOMATIQUE)
        self.assertEqual(niveau_effectif(self.agence, definition), Niveau.SEMI_AUTOMATIQUE)
        evenement = EvenementMetier.objects.get(type="autonomie.reglee.v1")
        self.assertEqual((evenement.organisation, evenement.acteur), (self.agence, self.gerant))
        self.assertEqual(evenement.charge, {"action": definition.code, "avant": "automatique", "apres": "semi_automatique"})

    def test_changing_a_setting_twice_keeps_one_row(self):
        definition = self.action(niveau=Niveau.AUTOMATIQUE)
        regler_niveau(self.gerant, self.agence, definition.code, Niveau.SEMI_AUTOMATIQUE)
        regler_niveau(self.gerant, self.agence, definition.code, Niveau.ASSISTE)
        self.assertEqual(ReglageAutonomie.objects.filter(organisation=self.agence).count(), 1)
        self.assertEqual(niveau_effectif(self.agence, definition), Niveau.ASSISTE)

    def test_only_a_user_allowed_to_configure_can_change_it(self):
        definition = self.action(niveau=Niveau.AUTOMATIQUE)
        for qui in (self.collab, self.lecteur, self.etranger):
            with self.subTest(qui=qui.username), self.assertRaises(PermissionRefusee):
                regler_niveau(qui, self.agence, definition.code, Niveau.ASSISTE)
        self.assertFalse(ReglageAutonomie.objects.exists())
        self.assertFalse(EvenementMetier.objects.filter(type="autonomie.reglee.v1").exists())

    def test_a_level_above_the_ceiling_is_refused_and_nothing_is_written(self):
        definition = self.action(risque=Risque(irreversible=True), niveau=Niveau.SEMI_AUTOMATIQUE)
        with self.assertRaisesMessage(ValueError, "plafond"):
            regler_niveau(self.gerant, self.agence, definition.code, Niveau.AUTOMATIQUE)
        self.assertFalse(ReglageAutonomie.objects.exists())

    def test_an_unknown_action_or_level_is_refused(self):
        self.action("a.connue.v")
        with self.assertRaises(KeyError):
            regler_niveau(self.gerant, self.agence, "inconnue.x", Niveau.ASSISTE)
        with self.assertRaisesMessage(ValueError, "niveau"):
            regler_niveau(self.gerant, self.agence, "a.connue.v", "turbo")

    def test_an_unchanged_level_publishes_nothing(self):
        definition = self.action(niveau=Niveau.SEMI_AUTOMATIQUE)
        regler_niveau(self.gerant, self.agence, definition.code, Niveau.SEMI_AUTOMATIQUE)
        self.assertFalse(EvenementMetier.objects.filter(type="autonomie.reglee.v1").exists())

    def test_the_default_delays_are_durations(self):
        self.assertIsInstance(self.action("a.delai.v").delai_validation, timedelta)
