"""Écrans d'évolution et d'organisation : CSRF, confirmation explicite, aucune écriture sans elle, isolation entre agences."""
from django.test import Client, TestCase
from django.urls import reverse

from comptes.models import EvenementCompte
from core.models import Membre, Organisation, Role, TypeCompte
from tests.support_comptes import (
    agence_de,
    ajouter_membre,
    creer_compte,
    inviter_dans,
    mot_de_passe,
)
from tests.test_comptes_transformations import passer_pro

DONNEES = {"raison_sociale": "Agence Dupont", "siret": "12345678901234", "perimetre": "tout_conserver", "motif": "pro", "accepte": "on", "confirmation": "CONFIRMER"}


class VuesBase(TestCase):
    def connecte(self, nom, **extra):
        mdp = mot_de_passe()
        user = creer_compte(nom)
        user.set_password(mdp)
        user.save()
        client = Client(**extra)
        self.assertTrue(client.login(username=nom, password=mdp))
        return user, client


class EvolutionVueTests(VuesBase):
    def test_anonymous_is_redirected_to_login(self):
        reponse = Client().get(reverse("comptes_evolution"))
        self.assertEqual(reponse.status_code, 302)

    def test_page_shows_current_and_future_situation_consequences_and_cost(self):
        _, client = self.connecte("ana")
        page = client.get(reverse("comptes_evolution")).content.decode()
        for attendu in ("Situation actuelle", "Situation future", "Nouvelles fonctionnalités", "Limitations", "Conséquences sur vos données", "Coût", "Actions nécessaires", "CONFIRMER"):
            self.assertIn(attendu, page)

    def test_post_without_csrf_token_is_refused(self):
        _, client = self.connecte("ana", enforce_csrf_checks=True)
        reponse = client.post(reverse("comptes_evolution_appliquer", args=["personnel_vers_professionnel"]), DONNEES)
        self.assertEqual(reponse.status_code, 403)

    def test_without_the_confirmation_word_nothing_is_written(self):
        ana, client = self.connecte("ana")
        reponse = client.post(reverse("comptes_evolution_appliquer", args=["personnel_vers_professionnel"]), {**DONNEES, "confirmation": "oui"})
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(agence_de(ana).type_compte, TypeCompte.PERSONNEL)
        self.assertEqual(EvenementCompte.objects.count(), 0)

    def test_without_the_checkbox_nothing_is_written(self):
        ana, client = self.connecte("ana")
        donnees = {k: v for k, v in DONNEES.items() if k != "accepte"}
        self.assertEqual(client.post(reverse("comptes_evolution_appliquer", args=["personnel_vers_professionnel"]), donnees).status_code, 400)
        self.assertEqual(agence_de(ana).type_compte, TypeCompte.PERSONNEL)

    def test_confirmed_post_applies_the_transformation(self):
        ana, client = self.connecte("ana")
        reponse = client.post(reverse("comptes_evolution_appliquer", args=["personnel_vers_professionnel"]), DONNEES)
        self.assertRedirects(reponse, reverse("comptes_evolution"))
        self.assertEqual(agence_de(ana).type_compte, TypeCompte.PROFESSIONNEL)

    def test_a_scenario_that_does_not_start_from_the_current_type_is_refused(self):
        ana, client = self.connecte("ana")
        reponse = client.post(reverse("comptes_evolution_appliquer", args=["equipe_vers_entreprise"]), DONNEES)
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(agence_de(ana).type_compte, TypeCompte.PERSONNEL)

    def test_get_is_not_allowed_on_the_apply_endpoint(self):
        _, client = self.connecte("ana")
        self.assertEqual(client.get(reverse("comptes_evolution_appliquer", args=["personnel_vers_professionnel"])).status_code, 405)

    def test_a_collaborator_cannot_apply(self):
        ana, _ = self.connecte("ana")
        passer_pro(ana)
        bob, client = self.connecte("bob")
        Membre.objects.filter(user=bob).update(organisation=agence_de(ana), role=Role.COLLABORATEUR)
        reponse = client.post(reverse("comptes_evolution_appliquer", args=["professionnel_vers_equipe"]), {"accepte": "on", "confirmation": "CONFIRMER"})
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(agence_de(ana).type_compte, TypeCompte.PROFESSIONNEL)


class OrganisationVueTests(VuesBase):
    def test_manager_sees_members_and_can_promote_with_confirmation_and_reason(self):
        ana, client = self.connecte("ana")
        bob = ajouter_membre(agence_de(ana), "bob")
        adhesion = Membre.objects.get(user=bob)
        page = client.get(reverse("comptes_organisation"))
        self.assertContains(page, "Membres (2)")
        url = reverse("comptes_promouvoir", args=[adhesion.pk])
        client.post(url, {"accepte": "on", "confirmation": "CONFIRMER", "motif": ""})
        self.assertEqual(Membre.objects.get(pk=adhesion.pk).role, Role.COLLABORATEUR)       # motif manquant : refus
        client.post(url, {"accepte": "on", "confirmation": "CONFIRMER", "motif": "associé"})
        self.assertEqual(Membre.objects.get(pk=adhesion.pk).role, Role.GERANT)

    def test_cannot_promote_a_member_of_another_agency(self):
        _, client = self.connecte("ana")
        autre = creer_compte("eve")
        adhesion = Membre.objects.get(user=autre)
        reponse = client.post(reverse("comptes_promouvoir", args=[adhesion.pk]), {"accepte": "on", "confirmation": "CONFIRMER", "motif": "x"})
        self.assertEqual(reponse.status_code, 404)

    def test_collaborator_cannot_promote(self):
        ana, _ = self.connecte("ana")
        bob, client = self.connecte("bob")
        Membre.objects.filter(user=bob).update(organisation=agence_de(ana), role=Role.COLLABORATEUR)
        cible = Membre.objects.get(user=ana)
        self.assertEqual(client.post(reverse("comptes_promouvoir", args=[cible.pk]), {"accepte": "on", "confirmation": "CONFIRMER", "motif": "x"}).status_code, 403)


class RejoindreVueTests(VuesBase):
    def test_preview_then_confirmed_join_gives_no_admin_right(self):
        gerant = creer_compte("gerant")
        agence = agence_de(gerant)
        zoe, client = self.connecte("zoe")
        _, jeton = inviter_dans(agence, gerant, "zoe@x.fr")
        url = reverse("comptes_rejoindre", args=[jeton])
        self.assertContains(client.get(url), agence.nom)
        self.assertFalse(Membre.objects.filter(user=zoe, organisation=agence).exists())
        self.assertEqual(client.post(url, {}).status_code, 400)
        client.post(url, {"accepte": "on", "confirmation": "CONFIRMER"})
        self.assertEqual(Membre.objects.get(user=zoe, organisation=agence).role, Role.COLLABORATEUR)

    def test_wrong_account_gets_a_refusal_and_the_invitation_stays_usable(self):
        gerant = creer_compte("gerant")
        agence = agence_de(gerant)
        _, client = self.connecte("eve")
        invitation, jeton = inviter_dans(agence, gerant, "zoe@x.fr")
        reponse = client.post(reverse("comptes_rejoindre", args=[jeton]), {"accepte": "on", "confirmation": "CONFIRMER"})
        self.assertEqual(reponse.status_code, 422)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.utilisee_le)

    def test_isolation_agencies_are_unchanged_for_others(self):
        gerant, autre = creer_compte("gerant"), creer_compte("autre")
        _, client = self.connecte("zoe")
        _, jeton = inviter_dans(agence_de(gerant), gerant, "zoe@x.fr")
        client.post(reverse("comptes_rejoindre", args=[jeton]), {"accepte": "on", "confirmation": "CONFIRMER"})
        self.assertEqual(Organisation.objects.get(pk=agence_de(autre).pk).type_compte, TypeCompte.PERSONNEL)
