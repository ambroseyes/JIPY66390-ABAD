"""Le moteur de règles et l'échéance suivante ne lisent JAMAIS de fichier, même quand l'échéance a des pièces jointes.

Seul le dossier de preuve lit les pièces (par blocs, avec gestion des erreurs, testé ailleurs). Ici on le prouve de deux façons :
par l'analyse du code (aucun import ni appel d'entrée-sortie) et par l'exécution (toute ouverture de fichier par le stockage est piégée).
Règles FICTIVES seulement.
"""
import ast
import datetime
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.storage import Storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from md_conformite.models import EcheanceConformite
from md_conformite.moteur import Etat, evaluer
from md_GED.models import FICHE_DOCUMENT
from tests.test_conformite_regle import regle

RACINE = Path(__file__).resolve().parent.parent / "md_conformite"
MODULES = ("moteur.py", "suite.py")
IMPORTS_INTERDITS = {"io", "os", "pathlib", "shutil", "tempfile", "subprocess", "glob", "storages", "zipfile"}
APPELS_INTERDITS = {"open", "read", "write", "read_text", "write_text", "read_bytes", "write_bytes", "unlink", "remove", "rmtree"}
D = datetime.date
REALISATION = D(2026, 1, 31)


def arbre(nom):
    return ast.parse((RACINE / nom).read_text(encoding="utf-8"))


class AnalyseDuCodeTests(TestCase):
    def test_the_engine_and_the_next_deadline_code_import_nothing_that_touches_files(self):
        for nom in MODULES:
            with self.subTest(module=nom):
                importes = set()
                for noeud in ast.walk(arbre(nom)):
                    if isinstance(noeud, ast.Import):
                        importes |= {a.name.split(".")[0] for a in noeud.names}
                        if any(a.name.startswith("django.core.files") for a in noeud.names):
                            importes.add("django.core.files")
                    elif isinstance(noeud, ast.ImportFrom) and noeud.module:
                        importes.add(noeud.module.split(".")[0])
                        if noeud.module.startswith("django.core.files") or (
                                noeud.module == "django.core" and any(a.name == "files" for a in noeud.names)):
                            importes.add("django.core.files")
                self.assertFalse(importes & IMPORTS_INTERDITS, importes & IMPORTS_INTERDITS)
                self.assertNotIn("django.core.files", importes)

    def test_the_engine_and_the_next_deadline_code_call_no_file_function(self):
        for nom in MODULES:
            with self.subTest(module=nom):
                appels = set()
                for noeud in ast.walk(arbre(nom)):
                    if isinstance(noeud, ast.Call):
                        f = noeud.func
                        appels.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", ""))
                self.assertFalse(appels & APPELS_INTERDITS, appels & APPELS_INTERDITS)

    def test_the_known_replace_calls_are_a_date_replace_and_a_number_formatting_not_file_operations(self):
        moteur = (RACINE / "moteur.py").read_text(encoding="utf-8")
        self.assertIn("return date.replace(year=annee, month=mois_cible", moteur)
        preuve = (RACINE / "dossier_preuve.py").read_text(encoding="utf-8")
        self.assertIn('f"{octets:,}".replace(",", " ")', preuve)


@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class ExecutionSansFichiersTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.regle = regle()
        self.echeance = EcheanceConformite.objects.create(
            user=self.alice, intitule="Contrôle fictif", date_echeance=timezone.localdate(), regle=self.regle,
            point_de_depart=D(2025, 1, 31))
        FICHE_DOCUMENT.objects.create(user=self.alice, name="Pièce jointe", echeance_conformite=self.echeance,
                                      fichier=SimpleUploadedFile("piece.pdf", b"%PDF-1.4 piece de test", content_type="application/pdf"))
        self.client.force_login(self.alice)

    def pieges(self):
        return (mock.patch.object(Storage, "open", side_effect=AssertionError("lecture d'une pièce")),
                mock.patch("django.core.files.storage.FileSystemStorage._open", side_effect=AssertionError("lecture d'une pièce")))

    def test_the_engine_call_itself_opens_no_file_even_when_pieces_exist_in_the_database(self):
        piege_open, piege_ouvrir = self.pieges()
        with piege_open as ouvrir, piege_ouvrir as _ouvrir:
            evaluation = evaluer(self.regle.code, self.regle.profil, D(2025, 1, 31), timezone.localdate())
        self.assertEqual(evaluation.etat, Etat.ECHEANCE_CALCULEE)
        self.assertEqual((ouvrir.call_count, _ouvrir.call_count), (0, 0))

    def test_marking_done_creates_the_next_deadline_without_opening_any_piece(self):
        piege_open, piege_ouvrir = self.pieges()
        with piege_open as ouvrir, piege_ouvrir as _ouvrir:
            reponse = self.client.post(reverse("marquer_echeance_faite", args=[self.echeance.pk]),
                                       {"date_realisation": REALISATION.isoformat()})
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)
        self.assertEqual((ouvrir.call_count, _ouvrir.call_count), (0, 0))

    def test_both_traps_really_fire_on_a_piece_read_so_the_proof_is_not_empty(self):
        piege_open, piege_ouvrir = self.pieges()
        piece = self.echeance.pieces.get()
        with piege_open as ouvrir, self.assertRaises(AssertionError):
            piece.fichier.open("rb")
        self.assertEqual(ouvrir.call_count, 1)
        with piege_ouvrir as _ouvrir, self.assertRaises(AssertionError):
            piece.fichier.storage._open(piece.fichier.name, "rb")
        self.assertEqual(_ouvrir.call_count, 1)

    def test_the_import_analysis_would_catch_a_dotted_storage_import(self):
        for source in ("import django.core.files.storage", "from django.core import files", "from django.core.files import storage"):
            with self.subTest(source=source):
                importes = set()
                for noeud in ast.walk(ast.parse(source)):
                    if isinstance(noeud, ast.Import) and any(a.name.startswith("django.core.files") for a in noeud.names):
                        importes.add("django.core.files")
                    elif isinstance(noeud, ast.ImportFrom) and noeud.module and (
                            noeud.module.startswith("django.core.files")
                            or (noeud.module == "django.core" and any(a.name == "files" for a in noeud.names))):
                        importes.add("django.core.files")
                self.assertEqual(importes, {"django.core.files"})


@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class CasLimitesTests(TestCase):
    """Sans pièce, sans règle, dates limites, pièces nombreuses ou fichier disparu : le moteur ne touche jamais au stockage."""

    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.regle = regle()
        self.client.force_login(self.alice)

    def echeance(self, **champs):
        valeurs = {"user": self.alice, "intitule": "Contrôle fictif", "date_echeance": timezone.localdate(),
                   "regle": self.regle, "point_de_depart": D(2025, 1, 31)}
        return EcheanceConformite.objects.create(**{**valeurs, **champs})

    def ajouter_piece(self, echeance, nom):
        return FICHE_DOCUMENT.objects.create(user=self.alice, name=nom, echeance_conformite=echeance,
                                             fichier=SimpleUploadedFile(f"{nom}.pdf", b"%PDF-1.4 essai", content_type="application/pdf"))

    def piege_de_lecture(self):
        return mock.patch.object(Storage, "open", side_effect=AssertionError("lecture d'une pièce"))

    def marquer_faite(self, echeance, date=REALISATION):
        return self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]), {"date_realisation": date.isoformat()})

    def test_a_deadline_without_any_piece_gets_its_successor_without_opening_a_file(self):
        echeance = self.echeance()
        with self.piege_de_lecture() as ouvrir:
            reponse = self.marquer_faite(echeance)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(EcheanceConformite.objects.filter(precedente=echeance).count(), 1)
        self.assertEqual(ouvrir.call_count, 0)

    def test_a_deadline_without_a_rule_creates_nothing_and_opens_no_file(self):
        echeance = self.echeance(regle=None, point_de_depart=None)
        self.ajouter_piece(echeance, "Pièce")
        with self.piege_de_lecture() as ouvrir:
            reponse = self.marquer_faite(echeance)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(EcheanceConformite.objects.count(), 1)
        self.assertEqual(ouvrir.call_count, 0)

    def test_an_unknown_rule_code_is_undetermined_and_opens_no_file(self):
        with self.piege_de_lecture() as ouvrir:
            evaluation = evaluer("code-inconnu", "profil-inconnu", D(2025, 1, 31), timezone.localdate())
        self.assertEqual(evaluation.etat, Etat.INDETERMINE)
        self.assertEqual(ouvrir.call_count, 0)

    def test_an_unknown_start_date_is_undetermined_and_opens_no_file(self):
        with self.piege_de_lecture() as ouvrir:
            evaluation = evaluer(self.regle.code, self.regle.profil, None, timezone.localdate())
        self.assertEqual(evaluation.etat, Etat.INDETERMINE)
        self.assertEqual(ouvrir.call_count, 0)

    def test_the_boundary_dates_today_and_tomorrow_are_decided_without_opening_a_file(self):
        aujourd_hui = timezone.localdate()
        with self.piege_de_lecture() as ouvrir:
            ce_jour = evaluer(self.regle.code, self.regle.profil, aujourd_hui, aujourd_hui)
            demain = evaluer(self.regle.code, self.regle.profil, aujourd_hui + datetime.timedelta(days=1), aujourd_hui)
        self.assertEqual(ce_jour.etat, Etat.ECHEANCE_CALCULEE)
        self.assertEqual(demain.etat, Etat.INDETERMINE)
        self.assertEqual(ouvrir.call_count, 0)

    def test_many_pieces_do_not_change_the_outcome_nor_open_a_file(self):
        echeance = self.echeance()
        for numero in range(25):
            self.ajouter_piece(echeance, f"Pièce {numero:02d}")
        with self.piege_de_lecture() as ouvrir:
            reponse = self.marquer_faite(echeance)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(EcheanceConformite.objects.filter(precedente=echeance).count(), 1)
        self.assertEqual(ouvrir.call_count, 0)

    def test_a_piece_whose_file_has_vanished_from_the_disk_does_not_affect_the_engine(self):
        echeance = self.echeance()
        piece = self.ajouter_piece(echeance, "Pièce disparue")
        piece.fichier.storage.delete(piece.fichier.name)
        reponse = self.marquer_faite(echeance)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(EcheanceConformite.objects.filter(precedente=echeance).count(), 1)
