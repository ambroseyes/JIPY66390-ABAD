"""L3, INV-07 : entrée d'un locataire, du dossier à l'échéancier, avec reprise sans doublon.

Étant donné un locataire et la saisie d'un bail / Quand l'entrée est ouverte, interrompue puis reprise / Alors un seul bail, un seul échéancier ;
les étapes dont le module n'est pas branché restent « en attente » (jamais un succès fictif).
"""
import datetime
from decimal import Decimal
from unittest import mock

from django.urls import reverse

from core.evenements import abonnes_actuels, reinitialiser_abonnes
from core.machine import GardeRefusee, PermissionRefusee
from core.models import EvenementMetier
from md_locative import entree
from md_locative.models import EcheanceLoyer, EntreeLocataire, EtapeEntree, FICHE_CONTRAT_BAIL_locat
from tests.support_graphe import BaseGraphe


class BaseEntree(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.locataire_a = self.locataire(name="Marie Test")
        self.donnees = {"designation": "Bail Entrée", "nature": "habitation", "locataire": self.locataire_a.pk, "colocataires": [], "proprietaire": None,
                        "adresse_du_bien": "12 rue des Lilas", "date_debut": "2026-01-01", "date_fin": "2026-12-31", "loyer_mensuel": "900.00",
                        "charges_mensuelles": "50.00", "depot_garantie": "900.00"}
        sauvegarde = dict(entree._branchements)
        entree._branchements.clear()                      # chaque test choisit ses branchements
        self.addCleanup(lambda: (entree._branchements.clear(), entree._branchements.update(sauvegarde)))

    def ouvrir(self, cle="entree-1", user=None):
        return entree.ouvrir(user or self.moi, cle=cle, locataire_pk=self.locataire_a.pk, donnees=self.donnees)

    def etats(self, e):
        return dict(e.etapes.values_list("etape", "etat"))


class OrchestrationTests(BaseEntree):
    def test_the_lease_and_the_schedule_are_created_and_unplugged_steps_wait(self):
        resume = self.ouvrir()
        e = resume.entree
        self.assertFalse(resume.terminee)
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(), 1)
        self.assertEqual(e.bail.echeances_loyer.count(), 12)
        etats = self.etats(e)
        self.assertEqual((etats["dossier"], etats["bail"], etats["echeancier"]), ("faite",) * 3)
        self.assertEqual((etats["etat_des_lieux"], etats["acces_externe"]), ("attente", "attente"))
        self.assertEqual(e.etat, "en_cours")

    def test_plugged_steps_complete_the_entry_and_it_cannot_be_finished_before(self):
        e = self.ouvrir().entree
        with self.assertRaises(GardeRefusee):
            from core.machine import effectuer_transition
            effectuer_transition(entree.MACHINE_ENTREE, e, "etat", "terminer", user=self.moi, organisation=e.organisation)
        appels = []
        entree.brancher(entree.ETAT_DES_LIEUX, lambda ent, user: appels.append("edl"))
        entree.brancher(entree.ACCES_EXTERNE, lambda ent, user: appels.append("acces"))
        resume = entree.avancer(self.moi, e.pk)
        self.assertTrue(resume.terminee)
        self.assertEqual(resume.entree.etat, "terminee")
        entree.avancer(self.moi, e.pk)
        self.assertEqual(appels, ["edl", "acces"])           # rejouer ne refait pas une étape faite

    def test_the_same_key_gives_the_same_entry_without_duplicates(self):
        premiere = self.ouvrir()
        seconde = self.ouvrir()
        self.assertTrue(premiere.creee)
        self.assertFalse(seconde.creee)
        self.assertEqual(seconde.entree.pk, premiere.entree.pk)
        self.assertEqual((EntreeLocataire.objects.count(), FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(),
                          EcheanceLoyer.objects.filter(bail=premiere.entree.bail).count()), (1, 1, 12))

    def test_a_stale_entry_never_creates_a_second_lease_when_a_concurrent_request_already_did(self):
        entree._branchements.clear()
        premiere = self.ouvrir().entree
        perimee = EntreeLocataire.objects.get(pk=premiere.pk)
        EntreeLocataire.objects.filter(pk=premiere.pk).update(bail=None)
        perimee = EntreeLocataire.objects.get(pk=premiere.pk)          # vue avant la création du bail
        EntreeLocataire.objects.filter(pk=premiere.pk).update(bail=premiere.bail)  # l'autre requête vient de l'écrire
        entree._etape_bail(perimee, self.moi)
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(), 1)

    def test_an_interruption_in_the_middle_of_the_lease_creation_leaves_nothing_then_resumes_once(self):
        original = FICHE_CONTRAT_BAIL_locat.save

        def sauver_puis_tomber(instance, *args, **kwargs):
            original(instance, *args, **kwargs)
            raise RuntimeError("coupure")

        with mock.patch.object(FICHE_CONTRAT_BAIL_locat, "save", autospec=True, side_effect=sauver_puis_tomber):
            e = self.ouvrir().entree
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(), 0)   # rien d'orphelin
        self.assertEqual(self.etats(e)["bail"], "echec")
        self.assertEqual(EcheanceLoyer.objects.count(), 0)
        entree.avancer(self.moi, e.pk)
        e.refresh_from_db()
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(), 1)
        self.assertEqual(e.bail.echeances_loyer.count(), 12)
        self.assertEqual(self.etats(e)["bail"], "faite")

    def test_an_interruption_during_the_schedule_resumes_without_a_second_lease_or_schedule(self):
        with mock.patch("md_locative.entree.generer_echeances", side_effect=RuntimeError("coupure")):
            e = self.ouvrir().entree
        self.assertEqual(self.etats(e)["echeancier"], "echec")
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(), 1)
        self.assertEqual(EcheanceLoyer.objects.count(), 0)
        entree.avancer(self.moi, e.pk)
        entree.avancer(self.moi, e.pk)
        self.assertEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count(), 1)
        self.assertEqual(EcheanceLoyer.objects.filter(bail=e.bail).count(), 12)

    def test_one_event_per_finished_step_is_published(self):
        e = self.ouvrir().entree
        self.ouvrir()
        evenements = EvenementMetier.objects.filter(type="entree_locataire.etape_terminee.v1", objet_id=str(e.pk))
        self.assertEqual(sorted(x.charge["etape"] for x in evenements), ["bail", "dossier", "echeancier"])

    def test_the_error_note_never_carries_the_message(self):
        with mock.patch("md_locative.entree.generer_echeances", side_effect=RuntimeError("Marie Test 06 12 34 56 78")):
            e = self.ouvrir().entree
        detail = e.etapes.get(etape="echeancier").detail
        self.assertNotIn("Marie", detail)
        self.assertIn("RuntimeError", detail)


class AutorisationEntreeTests(BaseEntree):
    def test_a_reader_cannot_open_an_entry(self):
        with self.assertRaises(PermissionRefusee):
            self.ouvrir(user=self.lecteur)
        self.assertEqual(EntreeLocataire.objects.count(), 0)

    def test_a_tenant_of_another_agency_is_not_found(self):
        with self.assertRaises(entree.EntreeIntrouvable):
            self.ouvrir(user=self.etranger)

    def test_the_same_key_in_two_agencies_gives_two_entries(self):
        autre_loc = self.locataire(owner=self.etranger, name="Paul Autre")
        self.ouvrir(cle="meme")
        autre = entree.ouvrir(self.etranger, cle="meme", locataire_pk=autre_loc.pk, donnees={**self.donnees, "designation": "Bail B", "locataire": autre_loc.pk})
        self.assertEqual(EntreeLocataire.objects.count(), 2)
        self.assertEqual(autre.entree.organisation, self.autre_agence)

    def test_an_entry_of_another_agency_is_not_visible(self):
        e = self.ouvrir().entree
        with self.assertRaises(entree.EntreeIntrouvable):
            entree.avancer(self.etranger, e.pk)
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(reverse("detail_entree", args=[e.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("reprendre_entree", args=[e.pk])).status_code, 404)


class VuesEntreeTests(BaseEntree):
    def corps(self, **extra):
        donnees = {**self.donnees, "locataire": self.locataire_a.pk, "cle": "vue-1"}
        donnees.pop("colocataires"), donnees.pop("proprietaire")
        return {**donnees, **extra}

    def test_the_form_opens_the_entry_and_shows_each_step(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(reverse("ajouter_entree")).status_code, 200)
        reponse = self.client.post(reverse("ajouter_entree"), self.corps())
        e = EntreeLocataire.objects.get()
        self.assertRedirects(reponse, reverse("detail_entree", args=[e.pk]))
        page = self.client.get(reverse("detail_entree", args=[e.pk]))
        self.assertContains(page, "Échéancier des loyers")
        self.assertContains(page, "pas encore branché")

    def test_a_double_submit_creates_one_entry_and_one_lease(self):
        self.client.force_login(self.moi)
        self.client.post(reverse("ajouter_entree"), self.corps())
        self.client.post(reverse("ajouter_entree"), self.corps())
        self.assertEqual((EntreeLocataire.objects.count(), FICHE_CONTRAT_BAIL_locat.objects.filter(designation="Bail Entrée").count()), (1, 1))

    def test_an_invalid_form_writes_nothing(self):
        self.client.force_login(self.moi)
        reponse = self.client.post(reverse("ajouter_entree"), self.corps(date_fin="2025-01-01"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(EntreeLocataire.objects.count(), 0)

    def test_a_reader_is_refused_and_resume_reruns_the_failed_step(self):
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(reverse("ajouter_entree"), self.corps()).status_code, 403)
        self.client.force_login(self.moi)
        with mock.patch("md_locative.entree.generer_echeances", side_effect=RuntimeError("x")):
            self.client.post(reverse("ajouter_entree"), self.corps())
        e = EntreeLocataire.objects.get()
        self.client.post(reverse("reprendre_entree", args=[e.pk]), {"action": "reprendre"})
        self.assertEqual(e.bail.echeances_loyer.count(), 12)

    def test_abandoning_keeps_the_lease(self):
        self.client.force_login(self.moi)
        self.client.post(reverse("ajouter_entree"), self.corps())
        e = EntreeLocataire.objects.get()
        self.client.post(reverse("reprendre_entree", args=[e.pk]), {"action": "abandonner"})
        e.refresh_from_db()
        self.assertEqual(e.etat, "abandonnee")
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=e.bail_id).exists())
