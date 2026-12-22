"""P0-09 : les chiffres de `docs/conception_v2/CHIFFRES_MESURES.md` sont ceux du code vivant (DB-14).

Seuls des entiers exacts sont comparés. Les documents historiques ne sont PAS tenus à jour (figés par décision) :
on vérifie uniquement qu'ils portent leur bandeau « Historique ».
"""
import re
import unittest
from pathlib import Path

from core import introspection_dossier as mesure

RACINE = Path(__file__).resolve().parent.parent
FICHIER_CHIFFRES = RACINE / "docs" / "conception_v2" / "CHIFFRES_MESURES.md"
DOCUMENTS_HISTORIQUES = (
    "docs/ARCHITECTURE_AS_IS.md",
    "docs/FEATURE_INVENTORY.md",
    "docs/architecture/02_DOMAIN_MODEL.md",
)
LIGNE_VALEUR = re.compile(r"^\| `(?P<cle>[a-z_0-9]+)` \| (?P<valeur>\d+) \|", re.MULTILINE)
CONSIGNE = ("Régénérer le fichier : DJANGO_DEBUG=true .venv/bin/python scripts/generer_chiffres.py --ecrire "
            "puis committer docs/conception_v2/CHIFFRES_MESURES.md.")
BANDEAU_HISTORIQUE = "> **Historique"


def valeurs_documentees() -> dict[str, int]:
    texte = FICHIER_CHIFFRES.read_text(encoding="utf-8")
    return {m["cle"]: int(m["valeur"]) for m in LIGNE_VALEUR.finditer(texte)}


class ChiffresMesuresTests(unittest.TestCase):
    def test_le_fichier_documente_exactement_les_mesures_connues(self):
        self.assertEqual(sorted(valeurs_documentees()), sorted(mesure.MESURES), CONSIGNE)

    def test_chaque_valeur_documentee_egale_la_mesure_vivante(self):
        documentees = valeurs_documentees()
        ecarts = []
        for cle, fonction in mesure.MESURES.items():
            try:
                reel = fonction()
            except mesure.GitIndisponible:
                continue  # image sans .git : les mesures fondées sur Git ne sont pas vérifiables ici
            if documentees.get(cle) != reel:
                ecarts.append(f"{cle} : documenté {documentees.get(cle)}, mesuré {reel}")
        self.assertEqual(ecarts, [], "Chiffres périmés. " + CONSIGNE)


class BandeauHistoriqueTests(unittest.TestCase):
    def test_les_documents_figes_portent_leur_bandeau_historique(self):
        for chemin in DOCUMENTS_HISTORIQUES:
            with self.subTest(document=chemin):
                premiere_ligne = (RACINE / chemin).read_text(encoding="utf-8").splitlines()[0]
                self.assertTrue(premiere_ligne.startswith(BANDEAU_HISTORIQUE),
                                f"{chemin} cite des chiffres figés : son bandeau « Historique » en 1re ligne a disparu.")
