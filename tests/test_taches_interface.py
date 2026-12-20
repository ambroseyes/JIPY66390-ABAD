"""AUTO-2 : écran des tâches de l'agence (liste, décisions) et réglage des niveaux d'autonomie. Les droits sont ceux du moteur (jamais recopiés dans la vue)."""
import datetime

from django.urls import reverse

from core.autonomie import Niveau, Risque, action_de, niveau_effectif
from core.models import ReglageAutonomie, Tache
from tests.support_autonomie import MAINTENANT, BaseAutonomie

CODE = "demo.agir"


class Base(BaseAutonomie):
    def setUp(self):
        super().setUp()
        self.client.raise_request_exception = False
        self.action(CODE, niveau=Niveau.SEMI_AUTOMATIQUE)
        self.tache = self.tache_de(self.agence, titre="Relancer le syndic")

    def tache_de(self, agence, titre, statut="proposee", niveau="semi_automatique", cle=None):
        return Tache.objects.create(organisation=agence, code_action=CODE, titre=titre, cle=cle or titre, niveau=niveau, statut=statut,
                                    echeance_validation=MAINTENANT + datetime.timedelta(days=2), execution_prevue_le=MAINTENANT)

    def decider(self, user, decision, tache=None):
        self.client.force_login(user)
        return self.client.post(reverse("taches_decider", args=[(tache or self.tache).pk, decision]))


class ListeTests(Base):
    def test_the_list_requires_login_and_the_right_to_read(self):
        self.assertEqual(self.client.get(reverse("taches_liste")).status_code, 302)
        self.client.force_login(self.lecteur)
        self.assertContains(self.client.get(reverse("taches_liste")), "Relancer le syndic")

    def test_only_the_tasks_of_the_agency_are_listed(self):
        self.tache_de(self.autre_agence, "Tâche secrète B")
        self.client.force_login(self.collab)
        page = self.client.get(reverse("taches_liste"))
        self.assertContains(page, "Relancer le syndic")
        self.assertNotContains(page, "Tâche secrète B")

    def test_the_status_filter_ignores_an_unknown_value_and_the_list_is_paginated(self):
        self.tache_de(self.agence, "Déjà close", statut="terminee")
        self.client.force_login(self.collab)
        self.assertNotContains(self.client.get(reverse("taches_liste"), {"statut": "terminee"}), "Relancer le syndic")
        self.assertContains(self.client.get(reverse("taches_liste"), {"statut": "<x>"}), "Relancer le syndic")
        self.assertEqual(self.client.get(reverse("taches_liste"), {"page": "abc"}).status_code, 200)

    def test_decision_buttons_only_for_those_who_may_decide(self):
        self.client.force_login(self.lecteur)
        self.assertNotContains(self.client.get(reverse("taches_liste")), reverse("taches_decider", args=[self.tache.pk, "valider"]))
        self.client.force_login(self.collab)
        self.assertContains(self.client.get(reverse("taches_liste")), reverse("taches_decider", args=[self.tache.pk, "valider"]))


class DecisionTests(Base):
    def test_a_collaborator_validates_a_low_risk_task(self):
        reponse = self.decider(self.collab, "valider")
        self.assertRedirects(reponse, reverse("taches_liste"), fetch_redirect_response=False)
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "validee")

    def test_a_refusal_by_the_engine_is_shown_as_a_message_and_changes_nothing(self):
        sensible = self.tache_de(self.agence, "Paiement à valider")
        Tache.objects.filter(pk=sensible.pk).update(risque_eleve=True)
        reponse = self.decider(self.collab, "valider", sensible)
        self.assertEqual(reponse.status_code, 302)
        sensible.refresh_from_db()
        self.assertEqual(sensible.statut, "proposee")
        self.assertContains(self.client.get(reverse("taches_liste")), "alert")

    def test_a_reader_cannot_decide_at_all(self):
        self.assertEqual(self.decider(self.lecteur, "valider").status_code, 403)
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "proposee")

    def test_a_task_refused_then_reopened_goes_through_the_engine(self):
        self.decider(self.gerant, "refuser")
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "refusee")
        self.decider(self.gerant, "rouvrir")
        self.tache.refresh_from_db()
        self.assertEqual(self.tache.statut, "proposee")

    def test_an_unknown_decision_is_a_404_and_a_get_is_not_allowed(self):
        self.assertEqual(self.decider(self.gerant, "detruire").status_code, 404)
        self.client.force_login(self.gerant)
        self.assertEqual(self.client.get(reverse("taches_decider", args=[self.tache.pk, "valider"])).status_code, 405)

    def test_another_agency_task_is_a_404(self):
        autre = self.tache_de(self.autre_agence, "Tâche B")
        self.assertEqual(self.decider(self.gerant, "valider", autre).status_code, 404)
        autre.refresh_from_db()
        self.assertEqual(autre.statut, "proposee")


class ReglagesTests(Base):
    def test_the_page_lists_the_actions_with_their_effective_level_and_ceiling(self):
        self.client.force_login(self.gerant)
        page = self.client.get(reverse("taches_reglages"))
        self.assertContains(page, CODE)
        self.assertContains(page, "Semi-automatique")

    def test_the_manager_lowers_a_level_and_it_is_recorded(self):
        self.client.force_login(self.gerant)
        reponse = self.client.post(reverse("taches_reglages"), {"code": CODE, "niveau": "assiste"})
        self.assertRedirects(reponse, reverse("taches_reglages"), fetch_redirect_response=False)
        self.assertEqual(niveau_effectif(self.agence, action_de(CODE)), Niveau.ASSISTE)

    def test_a_level_above_the_ceiling_a_bad_value_and_a_non_manager_change_nothing(self):
        self.action("demo.risque", risque=Risque(financier=True), niveau=Niveau.SEMI_AUTOMATIQUE)
        self.client.force_login(self.gerant)
        self.client.post(reverse("taches_reglages"), {"code": "demo.risque", "niveau": "automatique"})
        self.client.post(reverse("taches_reglages"), {"code": CODE, "niveau": "n'importe quoi"})
        self.client.post(reverse("taches_reglages"), {"code": "inconnue.action", "niveau": "assiste"})
        self.client.force_login(self.collab)
        self.assertEqual(self.client.post(reverse("taches_reglages"), {"code": CODE, "niveau": "assiste"}).status_code, 403)
        self.assertEqual(ReglageAutonomie.objects.count(), 0)
