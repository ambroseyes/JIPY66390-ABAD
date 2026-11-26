"""Le parcours de démonstration de 30 minutes (docs/entretiens/PARCOURS_DEMO_30_MIN.md) fonctionne de bout en bout.

Avant chaque entretien, la personne qui montre la démo doit pouvoir dérouler les mêmes écrans sans surprise. Ce test fait ce
parcours sur les données fictives de `seed_demo` : écrans de chaque module, un règlement puis la quittance, une relance puis son
PDF, les refus du collaborateur et du lecteur, et l'étanchéité entre agences. Il ne touche qu'à des données fictives.
"""
import datetime
import os
import tempfile
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from md_conformite.models import EcheanceConformite
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat

MEDIA = tempfile.mkdtemp(prefix="abad-parcours-media-")
GERANT, COLLABORATEUR, LECTEUR, AUTRE_AGENCE = ("gerant@demo.example", "collaborateur@demo.example",
                                                 "lecteur@demo.example", "agence-b@demo.example")
ECRANS_PRINCIPAUX = ("index_annones", "liste_proprietaires", "liste_locataires", "liste_baux", "liste_relances", "list_prets",
                     "liste_dossier_travaux", "liste_mandat", "index_GED", "list_extranet", "equipe_membres",
                     "liste_echeances_conformite")
ACCES_REFUSE = 403


@override_settings(MEDIA_ROOT=MEDIA, PRIVATE_MEDIA_ROOT=MEDIA)
class DemoWalkthroughTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Mot de passe imposé par l'environnement du test : tiré au hasard ici, jamais écrit dans le dépôt.
        with mock.patch.dict(os.environ, {"DEMO_PASSWORD": "Parcours-" + os.urandom(6).hex()}), override_settings(DEMO_MODE=True):
            call_command("seed_demo", stdout=StringIO())
        cls.aujourd_hui = timezone.localdate()

    def _premier(self, modele, **filtres):
        """Le premier objet de la démo, ou un échec clair si la démo est vide (jamais une AttributeError)."""
        objet = modele.objects.filter(**filtres).order_by("pk").first()
        self.assertIsNotNone(objet, f"la démo ne contient aucun {modele.__name__} pour {filtres}")
        return objet

    def _as(self, adresse):
        self.client.force_login(User.objects.get(email=adresse))

    def _en_retard(self, adresse, sans_relance=False):
        """Identifiants des loyers en retard (reste à payer) de ce compte, dans l'ordre ; connecte ce compte."""
        self._as(adresse)
        compte = User.objects.get(email=adresse)
        retard = [e for e in EcheanceLoyer.objects.filter(user=compte, date_echeance__lt=self.aujourd_hui).order_by("pk")
                  if e.reste_a_payer > 0 and not (sans_relance and e.relances.exists())]
        return [e.pk for e in retard]

    # -- le gérant déroule le parcours -----------------------------------------------------------------------------
    def test_manager_opens_every_main_screen(self):
        self._as(GERANT)
        for route in ECRANS_PRINCIPAUX:
            with self.subTest(ecran=route):
                self.assertEqual(self.client.get(reverse(route)).status_code, 200)

    def test_manager_records_a_payment_then_downloads_the_receipt(self):
        candidates = self._en_retard(GERANT)
        self.assertTrue(candidates, "la démo doit offrir au moins un loyer en retard à régler")
        echeance = EcheanceLoyer.objects.get(pk=candidates[0])
        reponse = self.client.post(reverse("enregistrer_reglement", args=[echeance.pk]),
                                   {"montant": str(echeance.reste_a_payer)})
        self.assertEqual(reponse.status_code, 302)
        echeance.refresh_from_db()
        self.assertEqual(echeance.reste_a_payer, 0)
        quittance = self.client.get(reverse("telecharger_quittance", args=[echeance.pk]))
        self.assertEqual((quittance.status_code, quittance["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(quittance.content.startswith(b"%PDF"))

    def test_manager_creates_a_reminder_edits_it_and_downloads_its_pdf(self):
        candidates = self._en_retard(GERANT, sans_relance=True)
        self.assertTrue(candidates, "la démo doit offrir au moins un loyer en retard sans relance")
        echeance_id = candidates[0]
        reponse = self.client.post(reverse("creer_relance", args=[echeance_id, 1]))
        self.assertEqual(reponse.status_code, 302)
        brouillon = EcheanceLoyer.objects.get(pk=echeance_id).relances.get()
        self.assertEqual(self.client.get(reverse("modifier_relance", args=[brouillon.pk])).status_code, 200)
        pdf = self.client.get(reverse("telecharger_relance", args=[brouillon.pk]))
        self.assertEqual((pdf.status_code, pdf["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_manager_adds_a_compliance_deadline_marks_it_done_and_reopens_it(self):
        self._as(GERANT)
        self.client.post(reverse("add_echeance_conformite"), {"intitule": "Contrôle annuel", "date_echeance": (self.aujourd_hui + datetime.timedelta(days=30)).isoformat(), "notes": ""})
        echeance = EcheanceConformite.objects.get(user__email=GERANT)
        self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]))
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.FAIT)
        self.client.post(reverse("rouvrir_echeance_conformite", args=[echeance.pk]))
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.A_FAIRE)

    def test_manager_sees_the_alerts_announced_by_the_demo_guide(self):
        self._as(GERANT)
        page = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn("loyers impayés", page)

    # -- les autres profils ----------------------------------------------------------------------------------------
    def test_collaborator_cannot_delete_and_cannot_open_the_team_screen(self):
        self._as(COLLABORATEUR)
        locataire = self._premier(FICHE_LOCATAIRE_locat, user__email=GERANT)
        self.assertEqual(self.client.post(reverse("supprimer_locataire", args=[locataire.pk])).status_code, ACCES_REFUSE)
        self.assertTrue(FICHE_LOCATAIRE_locat.objects.filter(pk=locataire.pk).exists())
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, ACCES_REFUSE)

    def test_read_only_user_can_read_but_not_write(self):
        self._as(LECTEUR)
        self.assertEqual(self.client.get(reverse("liste_locataires")).status_code, 200)
        avant = FICHE_LOCATAIRE_locat.objects.count()
        self.assertEqual(self.client.post(reverse("add_locataire"), {"name": "Essai"}).status_code, ACCES_REFUSE)
        self.assertEqual(FICHE_LOCATAIRE_locat.objects.count(), avant)

    def test_the_other_agency_sees_none_of_the_first_agency_data(self):
        self._as(AUTRE_AGENCE)
        page = self.client.get(reverse("liste_locataires")).content.decode()
        locataires = list(FICHE_LOCATAIRE_locat.objects.filter(user__email=GERANT))
        self.assertTrue(locataires, "témoin : la première agence a des locataires que l'autre ne doit pas voir")
        for locataire in locataires:
            self.assertNotIn(locataire.name, page)
        bail = self._premier(FICHE_CONTRAT_BAIL_locat, user__email=GERANT)
        self.assertEqual(self.client.get(reverse("liste_loyers", args=[bail.pk])).status_code, 404)
