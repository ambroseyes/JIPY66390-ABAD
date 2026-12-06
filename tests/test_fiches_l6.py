"""Lot L6 : fiche en consultation du locataire et du bail (texte statique, « Modifier » seulement pour qui peut écrire, périmètre de l'agence)."""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Membre, Role
from md_locative.models import FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat


def compte(nom, role):
    user = User.objects.create_user(nom, f"{nom}@example.com", "x")
    Membre.objects.filter(user=user).update(role=role)
    return user


class FichesTests(TestCase):
    def setUp(self):
        self.gerant = compte("gerant-l6", Role.GERANT)
        self.locataire = FICHE_LOCATAIRE_locat.objects.create(user=self.gerant, name="Alice Martin", email="alice@example.com", telephone="0600000000", adress="1 rue A\n75001 Paris")
        self.bail = FICHE_CONTRAT_BAIL_locat.objects.create(
            user=self.gerant, designation="B-001", locataire=self.locataire, date_debut=date(2020, 1, 1),
            loyer_mensuel=Decimal("750.00"), charges_mensuelles=Decimal("50.00"), depot_garantie=Decimal("750.00"), adresse_du_bien="2 rue B")
        self.client.force_login(self.gerant)

    def test_the_tenant_sheet_is_static_text_with_an_edit_link_for_who_can_write(self):
        html = self.client.get(reverse("detail_locataire", args=[self.locataire.pk])).content.decode()
        for texte in ("Alice Martin", "alice@example.com", "0600000000", "75001 Paris", "B-001"):
            self.assertIn(texte, html)
        self.assertNotIn("<input", html.split('<main id="contenu"')[1].split("</main>")[0].replace('type="search"', ""))
        self.assertIn(reverse("modifier_locataire", args=[self.locataire.pk]), html)

    def test_the_bail_sheet_shows_status_amounts_and_tenant(self):
        html = self.client.get(reverse("detail_bail", args=[self.bail.pk])).content.decode()
        for texte in ("B-001", "En cours", "750", "50", "Alice Martin", "2 rue B", "01/01/2020"):
            self.assertIn(texte, html)
        self.assertIn(reverse("modifier_bail", args=[self.bail.pk]), html)
        self.assertIn(reverse("liste_loyers", args=[self.bail.pk]), html)

    def test_a_read_only_member_sees_no_edit_link(self):
        lecteur = compte("lecteur-l6", Role.LECTURE_SEULE)
        Membre.objects.filter(user=lecteur).update(organisation=self.gerant.membre.organisation)
        self.client.force_login(lecteur)
        for url in (reverse("detail_locataire", args=[self.locataire.pk]), reverse("detail_bail", args=[self.bail.pk])):
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, 200)
            self.assertNotIn("/modifier", reponse.content.decode())

    def test_another_agency_gets_a_404(self):
        autre = compte("autre-l6", Role.GERANT)
        self.client.force_login(autre)
        self.assertEqual(self.client.get(reverse("detail_locataire", args=[self.locataire.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("detail_bail", args=[self.bail.pk])).status_code, 404)

    def test_the_lists_link_names_to_the_sheets(self):
        self.assertIn(reverse("detail_locataire", args=[self.locataire.pk]), self.client.get(reverse("liste_locataires")).content.decode())
        self.assertIn(reverse("detail_bail", args=[self.bail.pk]), self.client.get(reverse("liste_baux")).content.decode())

    def test_anonymous_visitors_are_sent_to_login_and_writes_are_refused(self):
        self.client.logout()
        for nom, pk in (("detail_locataire", self.locataire.pk), ("detail_bail", self.bail.pk)):
            self.assertEqual(self.client.get(reverse(nom, args=[pk])).status_code, 302)
        self.client.force_login(self.gerant)
        self.assertEqual(self.client.post(reverse("detail_locataire", args=[self.locataire.pk])).status_code, 405)


class AlerteDeModificationsTests(TestCase):
    def test_the_form_script_warns_before_leaving_with_unsaved_changes_and_not_after_submitting(self):
        from pathlib import Path
        from django.conf import settings
        source = (Path(settings.BASE_DIR) / "static" / "js" / "formulaire.js").read_text()
        self.assertIn('addEventListener("beforeunload"', source)
        self.assertIn("!envoi && photo() !== depart", source)
        self.assertNotRegex(source, r"fetch\(|XMLHttpRequest|sendBeacon|localStorage|document\.cookie")
