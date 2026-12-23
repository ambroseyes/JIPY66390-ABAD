"""SEC-20 : détection de secrets dans les fichiers suivis par Git, sans réseau ni dépendance (bibliothèque standard).

Usage : python scripts/analyse_secrets.py [racine]
Codes de sortie : 0 aucune trouvaille ; 1 au moins une trouvaille ; 2 fichier suivi illisible (jamais traité comme un succès).
La sortie donne fichier, ligne et règle, JAMAIS la valeur trouvée. Elle liste aussi les fichiers NON analysés (binaires, trop gros).
Ligne volontairement factice : `# secret-scan: ok (raison)`. Valeur factice récurrente : empreinte SHA-256 dans `scripts/secrets_factices.txt`
(une par ligne, `empreinte  # raison`) : la valeur elle-même n'est jamais écrite.
Limites : une valeur entre guillemets contenant une espace (phrase) est ignorée ; motifs connus et affectations littérales ; ce n'est pas un remplaçant de gitleaks (historique Git non parcouru).
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

MOTIF_NOM_SENSIBLE = r"[\w.-]*(?:secret|passw(?:or)?d|token|api[_-]?key|private[_-]?key|access[_-]?key)[\w.-]*"
REGLES = (
    ("clé privée", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("clé d'accès AWS", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("clé API Google", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("jeton JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("jeton GitHub à portée fine", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("jeton GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("jeton Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("clé API Stripe", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}\b")),
)
MOT_DE_PASSE_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s/:@'\"{}$<>]+:(?P<valeur>(?![$<{*%])[^\s/@'\"{}$<>]{6,})@[^\s'\"/]+", re.IGNORECASE)
# Nom évocateur d'un secret, puis « : » ou « = », puis une valeur entre guillemets (8 caractères au moins, tous caractères admis)
# ou, hors code Python, une valeur nue d'un seul tenant.
AFFECTATION = re.compile(rf"""(?ix)\b{MOTIF_NOM_SENSIBLE}["']?\s*[:=]\s*(?:"(?P<dq>[^"\n]{{8,}})"|'(?P<sq>[^'\n]{{8,}})'|(?P<nue>[^\s"'#,;=$<{{(\[][^\s"'#,;]{{7,}}))""")
MARQUE = "secret-scan: ok"
EXTENSIONS_BINAIRES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".pdf", ".zip", ".xlsx", ".docx", ".sqlite3", ".mo"}
EXTENSIONS_SANS_VALEUR_NUE = {".py", ".js", ".ts", ".html", ".css", ".sh", ".md", ".rst", ".txt"}  # code (`mot_de_passe = autre_variable`) et prose
TAILLE_MAX = 5_000_000
LISTE_BLANCHE = Path("scripts") / "secrets_factices.txt"
# Mots ENTIERS qui désignent une valeur d'exemple (jamais une sous-chaîne : « attestation » ne contient pas le mot « test »).
MOTS_FACTICES = {"exemple", "example", "changeme", "changer", "placeholder", "dummy", "factice", "fictif", "fictive", "motdepasse", "votre", "your", "test", "xxxx", "password", "passwd"}


def est_factice(valeur: str) -> bool:
    mots = [m for m in re.split(r"[^a-z0-9]+", valeur.lower()) if m]
    return bool(set(mots) & MOTS_FACTICES) or "".join(mots) == "motdepasse" or bool(re.fullmatch(r"[x*0-]{4,}", valeur.lower()))


def empreinte(valeur: str) -> str:
    return hashlib.sha256(valeur.encode("utf-8")).hexdigest()


def charger_liste_blanche(racine: Path) -> set:
    chemin = racine / LISTE_BLANCHE
    if not chemin.is_file():
        return set()
    return {ligne.split("#")[0].strip() for ligne in chemin.read_text(encoding="utf-8").splitlines() if ligne.split("#")[0].strip()}


def fichiers_suivis(racine: Path):
    sortie = subprocess.run(["git", "ls-files", "-z"], cwd=racine, capture_output=True, check=True)  # noqa: S603, S607 - commande fixe, sans shell
    return [racine / n for n in sortie.stdout.decode("utf-8", "replace").split("\0") if n]


def trouvailles_de_ligne(ligne: str, extension: str, autorisees: set):
    for nom, motif in REGLES:
        if motif.search(ligne):
            yield nom
    for m in MOT_DE_PASSE_URL.finditer(ligne):
        if not est_factice(m.group("valeur")) and empreinte(m.group("valeur")) not in autorisees:
            yield "identifiants dans une URL"
    for m in AFFECTATION.finditer(ligne):
        nue_admise = extension not in EXTENSIONS_SANS_VALEUR_NUE or (extension == ".sh" and ligne.lstrip().startswith("export "))
        valeur = m.group("dq") or m.group("sq") or (m.group("nue") if nue_admise else None)
        if not valeur or valeur.startswith(("$", "{", "<", "%(")) or (" " in valeur) or est_factice(valeur) or empreinte(valeur) in autorisees:
            continue
        yield "secret littéral"


def analyser(racine: Path):
    """(trouvailles, ignorés, illisibles) : jamais de valeur dans les résultats."""
    autorisees = charger_liste_blanche(racine)
    trouvailles, ignores, illisibles = [], [], []
    for chemin in fichiers_suivis(racine):
        relatif = str(chemin.relative_to(racine))
        if chemin.suffix.lower() in EXTENSIONS_BINAIRES:
            ignores.append((relatif, "binaire"))
            continue
        try:
            if chemin.stat().st_size > TAILLE_MAX:
                ignores.append((relatif, "plus de 5 Mo"))
                continue
            lignes = chemin.read_bytes().decode("utf-8", errors="replace").splitlines()
        except OSError:
            illisibles.append(relatif)
            continue
        if relatif == str(LISTE_BLANCHE):
            continue
        for numero, ligne in enumerate(lignes, 1):
            if MARQUE not in ligne:
                trouvailles.extend((relatif, numero, nom) for nom in dict.fromkeys(trouvailles_de_ligne(ligne, chemin.suffix.lower(), autorisees)))
    return trouvailles, ignores, illisibles


def main(argv):
    racine = Path(argv[1] if len(argv) > 1 else ".").resolve()
    trouvailles, ignores, illisibles = analyser(racine)
    for fichier, numero, nom in trouvailles:
        print(f"{fichier}:{numero}: {nom} (valeur non affichée)")
    for fichier, raison in ignores:
        print(f"NON ANALYSÉ : {fichier} ({raison})")
    for fichier in illisibles:
        print(f"ILLISIBLE : {fichier}", file=sys.stderr)
    print(f"analyse_secrets : {len(trouvailles)} trouvaille(s), {len(ignores)} fichier(s) non analysé(s), {len(illisibles)} illisible(s).")
    if illisibles:
        return 2
    return 1 if trouvailles else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
