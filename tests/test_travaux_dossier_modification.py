"""QA-2 : modification d'un dossier de travaux (`UpdateDossierTravaux`) — chemin heureux, formulaire refusé, isolation entre agences."""
from django.urls import reverse

from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.support_graphe import BaseGraphe, jour


class ModificationDossierTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.dossier_a = self.dossier(designation="Toiture", date_deb=jour(1, 5), date_fin=jour(2, 5))
        self.url = reverse("update_dossier_travaux", args=[self.dossier_a.pk])
        self.client.force_login(self.moi)

    def donnees(self, **changements):
        initial = self.client.get(self.url).context["form"].initial
        base = {nom: ("" if valeur is None else valeur) for nom, valeur in initial.items()}
        return {**base, **changements}

    def test_the_edit_page_shows_the_form_of_the_dossier(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["form"].instance, self.dossier_a)

    def test_a_valid_post_saves_and_redirects_to_the_list(self):
        reponse = self.client.post(self.url, self.donnees(designation="Toiture refaite"))
        self.assertRedirects(reponse, reverse("liste_dossier_travaux"), fetch_redirect_response=False)
        self.dossier_a.refresh_from_db()
        self.assertEqual(self.dossier_a.designation, "Toiture refaite")

    def test_an_invalid_post_redisplays_the_form_and_saves_nothing(self):
        reponse = self.client.post(self.url, self.donnees(designation="Toiture", date_deb="2026-03-01", date_fin="2026-02-01"))
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors)
        self.dossier_a.refresh_from_db()
        self.assertEqual(self.dossier_a.date_deb, jour(1, 5))

    def test_another_agency_gets_a_404_on_read_and_on_write_and_nothing_changes(self):
        donnees = self.donnees(designation="Piraté")
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, donnees).status_code, 404)
        self.assertEqual(FICHE_DOSSIER_TRAVAUX.objects.get(pk=self.dossier_a.pk).designation, "Toiture")

    def test_a_reader_cannot_write(self):
        donnees = self.donnees(designation="Lecteur")
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(self.url, donnees).status_code, 403)
        self.assertEqual(FICHE_DOSSIER_TRAVAUX.objects.get(pk=self.dossier_a.pk).designation, "Toiture")

    def test_an_anonymous_visitor_is_sent_to_the_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
