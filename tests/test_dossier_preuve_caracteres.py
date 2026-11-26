"""Dossier de preuve : les caractères que la police du PDF ne sait pas dessiner sont comptés et signalés.

Avant : un intitulé en japonais ou en cyrillique devenait « ? » dans le PDF sans que rien ne le dise. Maintenant le dossier le déclare,
en tête et en pied, avec le nombre de caractères remplacés ; le texte d'origine reste dans l'application. Règles FICTIVES seulement.
"""
import datetime

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from md_conformite.dossier_preuve import construire_contenu, rendre_pdf
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT

D = datetime.date
AUJOURD_HUI = D(2026, 11, 26)
MOT_CLE = "caractère(s) que la police du PDF ne sait pas dessiner"
ACCENTS = "é è à ç ô œ € « » ' ’ – … ñ ü ß"          # tous dessinables (alphabet cp1252)
JAPONAIS = "検査"                                      # 2 caractères non dessinables
CYRILLIQUE = "Проверка"                                # 8 caractères non dessinables
EMOJI = "😀"                                          # 1 caractère non dessinable
MENTION = "Ce document ne certifie pas que l'obligation est remplie"


def texte(contenu):
    return "\n".join(ligne for _, ligne in contenu.blocs)


def phrase_d_avertissement(nombre):
    return f"{nombre} {MOT_CLE}"


class Base(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def echeance(self, intitule="Contrôle périodique", notes=""):
        return EcheanceConformite.objects.create(user=self.alice, intitule=intitule, notes=notes, date_echeance=D(2026, 3, 1))

    def dossier(self, **champs):
        return construire_contenu(self.echeance(**champs), AUJOURD_HUI)


class ComptageTests(Base):
    def test_a_dossier_with_only_drawable_characters_carries_no_warning(self):
        self.assertNotIn(MOT_CLE, texte(self.dossier(intitule=f"Contrôle {ACCENTS}")))

    def test_an_empty_notes_field_carries_no_warning(self):
        self.assertNotIn(MOT_CLE, texte(self.dossier(notes="")))

    def test_the_boundary_of_one_unsupported_character_is_announced(self):
        self.assertIn(phrase_d_avertissement(1), texte(self.dossier(intitule=f"Contrôle {EMOJI}")))

    def test_the_boundary_of_zero_unsupported_characters_is_not_announced(self):
        self.assertNotIn(MOT_CLE, texte(self.dossier(intitule="Contrôle ordinaire")))

    def test_each_script_is_counted_by_its_own_length(self):
        self.assertIn(phrase_d_avertissement(len(JAPONAIS)), texte(self.dossier(intitule=JAPONAIS)))
        self.assertIn(phrase_d_avertissement(len(CYRILLIQUE)), texte(self.dossier(intitule=CYRILLIQUE)))

    def test_the_count_adds_up_over_every_field(self):
        attendu = len(JAPONAIS) + len(CYRILLIQUE) + len(EMOJI)
        self.assertEqual(attendu, 11)
        contenu = self.dossier(intitule=JAPONAIS, notes=f"{CYRILLIQUE} {EMOJI}")
        self.assertIn(phrase_d_avertissement(attendu), texte(contenu))

    def test_the_count_includes_the_name_of_an_attached_piece(self):
        echeance = self.echeance()
        FICHE_DOCUMENT.objects.create(user=self.alice, name=f"Attestation {JAPONAIS}", echeance_conformite=echeance,
                                      fichier=SimpleUploadedFile("a.pdf", b"%PDF-1.4 essai", content_type="application/pdf"))
        self.assertIn(phrase_d_avertissement(len(JAPONAIS)), texte(construire_contenu(echeance, AUJOURD_HUI)))

    def test_a_literal_question_mark_is_not_counted_as_a_replacement(self):
        self.assertNotIn(MOT_CLE, texte(self.dossier(intitule="Vérifié ? Oui ?")))

    def test_control_characters_are_cleaned_without_being_counted_as_unsupported(self):
        contenu = texte(self.dossier(intitule="Contrôle\tavec\x07tabulation"))
        self.assertNotIn(MOT_CLE, contenu)
        self.assertNotIn("\x07", contenu)
        self.assertNotIn("\t", contenu)
        self.assertIn("Contrôle avec tabulation", contenu)

    def test_a_very_long_unsupported_text_is_counted_exactly_and_stays_bounded(self):
        contenu = self.dossier(intitule="Contrôle", notes=JAPONAIS * 400)      # 800 caractères, sous la borne de 1 500 des notes
        self.assertIn(phrase_d_avertissement(800), texte(contenu))
        self.assertLess(len(contenu.blocs), 400)


class PresentationTests(Base):
    def test_the_warning_appears_at_the_top_and_at_the_bottom(self):
        lignes = [ligne for _, ligne in self.dossier(intitule=JAPONAIS).blocs]
        indices = [i for i, ligne in enumerate(lignes) if MOT_CLE in ligne]
        self.assertEqual(len(indices), 2)
        self.assertLess(indices[0], 10)
        self.assertGreater(indices[1], len(lignes) - 6)

    def test_the_warning_comes_after_the_certification_notice_never_before_it(self):
        lignes = [ligne for _, ligne in self.dossier(intitule=JAPONAIS).blocs]
        premier = next(i for i, ligne in enumerate(lignes) if MOT_CLE in ligne)
        self.assertIn(MENTION, lignes[premier - 2])
        self.assertTrue(lignes[premier - 1].startswith("Il rassemble seulement"))

    def test_the_warning_says_the_original_text_is_still_in_the_application(self):
        self.assertIn("reste dans l'application", texte(self.dossier(intitule=JAPONAIS)))

    def test_the_warning_itself_only_uses_drawable_characters(self):
        for _, ligne in self.dossier(intitule=JAPONAIS).blocs:
            self.assertEqual(ligne.encode("cp1252").decode("cp1252"), ligne)   # sinon : un caractère non dessinable subsiste

    def test_the_certification_notice_is_still_present_with_the_warning(self):
        self.assertIn(MENTION, texte(self.dossier(intitule=JAPONAIS)))

    def test_the_pdf_is_still_produced_and_carries_the_warning(self):
        pdf = rendre_pdf(self.dossier(intitule=JAPONAIS), comprime=False)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(b"police du PDF ne sait pas dessiner", pdf)

    def test_the_file_name_and_title_never_contain_unsupported_characters(self):
        contenu = self.dossier(intitule=f"{JAPONAIS} {CYRILLIQUE}")
        self.assertTrue(contenu.nom_fichier.isascii(), contenu.nom_fichier)
        self.assertEqual(contenu.titre_document.encode("cp1252").decode("cp1252"), contenu.titre_document)
