"""Génère `docs/conception_v2/CHIFFRES_MESURES.md` à partir de `core/introspection_dossier.py`.

Sans option : affiche le document. Avec `--ecrire` : l'écrit dans `docs/conception_v2/CHIFFRES_MESURES.md`.

    DJANGO_DEBUG=true PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/generer_chiffres.py --ecrire
"""
from __future__ import annotations

import argparse
import datetime
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CIBLE = RACINE / "docs" / "conception_v2" / "CHIFFRES_MESURES.md"
ENTETE_TABLEAU = "| Clé | Valeur | Périmètre de comptage |"


def _initialiser_django() -> None:
    sys.path.insert(0, str(RACINE))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.settings")
    import django

    django.setup()


def construire_document() -> str:
    from core import introspection_dossier as mesure

    lignes = [
        "# Chiffres mesurés sur le code",
        "",
        "> **Fichier GÉNÉRÉ** par `scripts/generer_chiffres.py --ecrire` : ne pas modifier à la main. "
        "`tests/test_chiffres_documentation.py` le compare à la mesure vivante et échoue au moindre écart.",
        "",
        f"Date : {datetime.date.today().isoformat()} · commit mesuré : `{mesure.commit_court()}`.",
        "",
        ENTETE_TABLEAU,
        "|---|---|---|",
    ]
    for cle, valeur in mesure.mesurer_tout().items():
        lignes.append(f"| `{cle}` | {valeur} | {mesure.perimetre(cle).replace('|', '/')} |")
    lignes.append("")
    return "\n".join(lignes)


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyseur.add_argument("--ecrire", action="store_true", help=f"écrit {CIBLE.relative_to(RACINE)} (sinon : affiche)")
    options = analyseur.parse_args(argv)
    _initialiser_django()
    document = construire_document()
    if options.ecrire:
        CIBLE.write_text(document, encoding="utf-8")
        print(f"écrit : {CIBLE.relative_to(RACINE)}")
    else:
        print(document)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
