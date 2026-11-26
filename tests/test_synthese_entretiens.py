"""scripts/synthese_entretiens.py : la synthèse des entretiens est mécanique, pas intuitive.

La règle vient de la trame (docs/entretiens/TRAME_ENTRETIEN_PHASE6.md) : une hypothèse écartée par au moins la moitié des personnes
interrogées est corrigée avant tout nouveau développement ; une tâche hors des cinq modules citée par au moins la moitié devient
le prochain module candidat ; en dessous de 5 entretiens, aucune décision. Le dénominateur est le NOMBRE D'ENTRETIENS, pas le
nombre de réponses : un « sans avis » ne fait pas monter la part des refus.
"""
import csv
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("synthese_entretiens", ROOT / "scripts" / "synthese_entretiens.py")
synthese = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(synthese)

HYPOTHESES = [f"H{n}" for n in range(1, 22)]
MINIMUM_ENTRETIENS = 5


def row(numero, **reponses):
    base = {"entretien": str(numero), "date": "2026-12-01", "profil": "gérant", "taille": "3", "outil_actuel": "tableur",
            "consentement": "oui", "tache_hors_modules": "", "remarque_juridique": "", "promesse_faite": "non"}
    base.update({h: "-" for h in HYPOTHESES})
    base.update(reponses)
    return base


def write_csv(rows, columns=None):
    fichier = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
    colonnes = columns or synthese.COLONNES
    writer = csv.DictWriter(fichier, fieldnames=colonnes, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    fichier.close()
    return Path(fichier.name)


def summarise(rows, **kw):
    chemin = write_csv(rows, **kw)
    try:
        return synthese.synthetiser(chemin)
    finally:
        chemin.unlink()


def decision(rapport, hypothese):
    return next(h["decision"] for h in rapport["hypotheses"] if h["numero"] == hypothese)


class DecisionRuleTests(unittest.TestCase):
    def test_below_five_interviews_no_decision_is_made(self):
        rapport = summarise([row(i, H1="E") for i in range(1, MINIMUM_ENTRETIENS)])
        self.assertFalse(rapport["decidable"])
        self.assertIn("aucune décision", decision(rapport, "H1").lower())

    def test_rejected_by_more_than_half_is_corrected_first(self):
        rapport = summarise([row(i, H1="E" if i <= 3 else "C") for i in range(1, 6)])
        self.assertTrue(rapport["decidable"])
        self.assertIn("corriger", decision(rapport, "H1"))

    def test_rejected_by_just_under_half_is_kept(self):
        rapport = summarise([row(i, H1="E" if i <= 2 else "C") for i in range(1, 6)])
        self.assertNotIn("corriger", decision(rapport, "H1"))

    def test_exactly_half_counts_as_rejected(self):
        rapport = summarise([row(i, H1="E" if i <= 3 else "C") for i in range(1, 7)])
        self.assertIn("corriger", decision(rapport, "H1"))

    def test_no_opinion_does_not_inflate_the_rejection_share(self):
        # 2 refus sur 6 entretiens : un sans-avis ne doit pas faire passer le seuil (2 sur 3 réponses = 67 %)
        rapport = summarise([row(1, H1="E"), row(2, H1="E"), row(3, H1="C"), row(4), row(5), row(6)])
        self.assertNotIn("corriger", decision(rapport, "H1"))

    def test_counts_are_reported_per_hypothesis(self):
        rapport = summarise([row(1, H2="C"), row(2, H2="M"), row(3, H2="E"), row(4, H2="-"), row(5, H2="C")])
        h2 = next(h for h in rapport["hypotheses"] if h["numero"] == "H2")
        self.assertEqual((h2["confirmees"], h2["corrigees"], h2["ecartees"], h2["sans_avis"]), (2, 1, 1, 1))

    def test_rejected_hypotheses_come_before_confirmed_ones_in_the_text(self):
        rapport = summarise([row(i, H5="C", H9="E") for i in range(1, 6)])
        texte = synthese.formater(rapport)
        self.assertLess(texte.index("H9"), texte.index("H5"))

    def test_an_unmentioned_hypothesis_is_not_decided_by_default(self):
        rapport = summarise([row(i) for i in range(1, 6)])
        self.assertIn("pas d'avis", decision(rapport, "H3").lower())


class NextModuleTests(unittest.TestCase):
    def test_a_task_outside_the_five_modules_cited_by_half_is_the_next_candidate(self):
        rapport = summarise([row(1, tache_hors_modules="Régularisation des charges"),
                             row(2, tache_hors_modules="  régularisation des charges "),
                             row(3, tache_hors_modules="REGULARISATION des charges"),
                             row(4), row(5)])
        self.assertEqual([t["tache"] for t in rapport["modules_candidats"]], ["régularisation des charges"])
        self.assertEqual(rapport["modules_candidats"][0]["citations"], 3)

    def test_a_task_cited_by_exactly_half_is_a_candidate(self):
        rapport = summarise([row(i, tache_hors_modules="indexation" if i <= 3 else "") for i in range(1, 7)])
        self.assertEqual([t["tache"] for t in rapport["modules_candidats"]], ["indexation"])

    def test_a_task_cited_by_less_than_half_is_listed_but_not_a_candidate(self):
        rapport = summarise([row(1, tache_hors_modules="indexation"), row(2), row(3), row(4), row(5)])
        self.assertEqual(rapport["modules_candidats"], [])
        self.assertEqual(rapport["autres_taches"], [{"tache": "indexation", "citations": 1}])


class WarningsTests(unittest.TestCase):
    def test_legal_remarks_are_counted_and_sent_to_a_lawyer(self):
        rapport = summarise([row(1, remarque_juridique="oui"), row(2, remarque_juridique="oui"), row(3), row(4), row(5)])
        self.assertEqual(rapport["remarques_juridiques"], 2)
        self.assertIn("juriste", synthese.formater(rapport).lower())

    def test_a_promise_made_during_an_interview_is_flagged(self):
        rapport = summarise([row(1, promesse_faite="oui"), row(2), row(3), row(4), row(5)])
        self.assertEqual(rapport["promesses"], 1)
        self.assertIn("promesse", synthese.formater(rapport).lower())

    def test_an_interview_without_consent_is_not_counted(self):
        rapport = summarise([row(i, H1="E") for i in range(1, 6)] + [row(6, consentement="non", H1="C")])
        self.assertEqual(rapport["entretiens"], 5)


class UnreadableFileTests(unittest.TestCase):
    def test_a_folder_instead_of_a_file_is_an_unreadable_file_not_a_crash(self):
        with tempfile.TemporaryDirectory() as dossier:
            with self.assertRaises(synthese.SyntheseError) as ctx:
                synthese.synthetiser(Path(dossier))
            self.assertIn("Lecture impossible", str(ctx.exception))
            sortie, erreur = io.StringIO(), io.StringIO()
            with redirect_stdout(sortie), redirect_stderr(erreur):
                code = synthese.main([dossier])
        self.assertEqual(code, 2)
        self.assertIn("Lecture impossible", erreur.getvalue())

    def test_a_cell_larger_than_the_csv_limit_is_an_unreadable_file_not_a_crash(self):
        fichier = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
        writer = csv.writer(fichier)
        writer.writerow(synthese.COLONNES)
        writer.writerow(["x" * (csv.field_size_limit() + 10)] + [""] * (len(synthese.COLONNES) - 1))
        fichier.close()
        try:
            with self.assertRaises(synthese.SyntheseError) as ctx:
                synthese.synthetiser(Path(fichier.name))
            self.assertIn("Lecture impossible", str(ctx.exception))
        finally:
            Path(fichier.name).unlink()


class InvalidInputTests(unittest.TestCase):
    def test_an_unknown_answer_code_is_refused_with_its_row_and_column(self):
        with self.assertRaises(synthese.SyntheseError) as ctx:
            summarise([row(1), row(2, H4="peut-être")])
        self.assertIn("ligne 3", str(ctx.exception))
        self.assertIn("H4", str(ctx.exception))
        self.assertNotIn("peut-être", str(ctx.exception))

    def test_a_missing_column_is_refused(self):
        with self.assertRaises(synthese.SyntheseError) as ctx:
            summarise([row(1)], columns=[c for c in synthese.COLONNES if c != "H7"])
        self.assertIn("H7", str(ctx.exception))

    def test_a_file_without_interview_says_so(self):
        with self.assertRaises(synthese.SyntheseError) as ctx:
            summarise([])
        self.assertIn("Aucun entretien", str(ctx.exception))

    def test_a_missing_file_is_a_clear_error(self):
        with self.assertRaises(synthese.SyntheseError):
            synthese.synthetiser(Path(tempfile.gettempdir()) / "n-existe-pas-abad.csv")

    def test_a_file_that_is_not_text_is_a_clear_error(self):
        fichier = tempfile.NamedTemporaryFile("wb", suffix=".csv", delete=False)
        fichier.write(b"\xff\xfe\x00\x80\x81")
        fichier.close()
        try:
            with self.assertRaises(synthese.SyntheseError):
                synthese.synthetiser(Path(fichier.name))
        finally:
            Path(fichier.name).unlink()


class CommandLineTests(unittest.TestCase):
    def test_exit_codes_and_output(self):
        chemin = write_csv([row(i, H1="E") for i in range(1, 6)])
        try:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = synthese.main([str(chemin)])
            self.assertEqual(code, 0)
            self.assertIn("H1", out.getvalue())
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = synthese.main([str(chemin) + ".absent"])
            self.assertEqual(code, 2)
            self.assertTrue(err.getvalue())
        finally:
            chemin.unlink()


class TrackingSheetTests(unittest.TestCase):
    def test_the_delivered_sheet_is_empty_and_matches_the_script_columns(self):
        fichier = ROOT / "docs" / "entretiens" / "suivi_entretiens.csv"
        with fichier.open(encoding="utf-8", newline="") as source:
            lecteur = csv.reader(source)
            entete = next(lecteur)
            lignes = list(lecteur)
        self.assertEqual(entete, synthese.COLONNES)
        self.assertEqual(lignes, [], "le suivi livré ne contient aucune donnée : on le remplit après les entretiens")
