"""SEC-20 : détection de secrets dans les fichiers suivis par Git, sans réseau ni dépendance (bibliothèque standard).

Usage : python scripts/analyse_secrets.py [racine]    -> code 1 si un motif est trouvé, 0 sinon.
La sortie donne fichier, ligne et règle, JAMAIS la valeur trouvée. Une ligne volontairement factice se marque `# secret-scan: ok` (avec la raison).
Limite : motifs connus et affectations littérales ; ce n'est pas un remplaçant de gitleaks (historique Git non parcouru).
"""
import re
import subprocess
import sys
from pathlib import Path

REGLES = (
    ("clé privée", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("clé d'accès AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("jeton GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("jeton Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("clé API Stripe", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}\b")),
    ("identifiants dans une URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s/:@'\"{}$<>]+:(?![$<{*%])[^\s/@'\"{}$<>]{6,}@[^\s'\"/]+")),
    ("secret littéral", re.compile(r"""(?ix)\b(?:secret_key|api_key|apikey|password|passwd|private_key|token)\w*\s*[:=]\s*['"]([A-Za-z0-9+/=_\-]{20,})['"]""")),
)
MARQUE = "secret-scan: ok"
EXTENSIONS_BINAIRES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".pdf", ".zip", ".xlsx", ".docx", ".sqlite3", ".mo", ".svg"}
TAILLE_MAX = 1_000_000
# Valeurs d'exemple évidentes (jamais de vrais secrets) : refusées par la règle « littéral » pour ne pas noyer le signal.
FACTICE = re.compile(r"(?i)(exemple|example|changeme|changer|placeholder|xxxx|0000|votre|your[-_]|dummy|factice|fictif|motdepasse|mot_de_passe|pa%40ss|test)")


def fichiers_suivis(racine: Path):
    sortie = subprocess.run(["git", "ls-files", "-z"], cwd=racine, capture_output=True, check=True)  # noqa: S603, S607 - commande fixe, sans shell
    return [racine / n for n in sortie.stdout.decode("utf-8", "replace").split("\0") if n]


def analyser(racine: Path):
    trouvailles = []
    for chemin in fichiers_suivis(racine):
        if chemin.suffix.lower() in EXTENSIONS_BINAIRES or not chemin.is_file() or chemin.stat().st_size > TAILLE_MAX:
            continue
        try:
            lignes = chemin.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for numero, ligne in enumerate(lignes, 1):
            if MARQUE in ligne:
                continue
            for nom, motif in REGLES:
                if nom == "secret littéral" and chemin.relative_to(racine).parts[0] == "tests":
                    continue  # mots de passe de comptes de test : déjà couverts par ruff S105/S106 dans scripts/ci.sh
                trouve = motif.search(ligne)
                if trouve and not (nom in ("secret littéral", "identifiants dans une URL") and FACTICE.search(ligne)):
                    trouvailles.append((str(chemin.relative_to(racine)), numero, nom))
    return trouvailles


def main(argv):
    racine = Path(argv[1] if len(argv) > 1 else ".").resolve()
    trouvailles = analyser(racine)
    for fichier, numero, nom in trouvailles:
        print(f"{fichier}:{numero}: {nom} (valeur non affichée)")
    print(f"analyse_secrets : {len(trouvailles)} trouvaille(s).")
    return 1 if trouvailles else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
