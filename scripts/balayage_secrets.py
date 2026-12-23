#!/usr/bin/env python3
"""Balayage local de secrets (SEC-03, SEC-17) : sans réseau, sans dépendance, sans jamais écrire une valeur de secret.

Modes (un seul à la fois) :
  --diff [BASE]   lignes ajoutées par l'index (défaut) ou par BASE...HEAD : pre-commit et CI ;
  --tree          fichiers suivis par Git (et fichiers non suivis non ignorés) dans l'arbre de travail ;
  --history       toutes les branches, tous les tags, les remisages et les objets inaccessibles (fichiers supprimés).

Sortie : un constat par ligne, « type | emplacement | empreinte | détail ». L'empreinte est un SHA-256 tronqué à 8
caractères : elle permet de reconnaître une valeur déjà vue sans la révéler. Code de sortie 1 s'il y a un constat,
sauf avec --rapport-seul. Les valeurs de remplissage évidentes (exemple, CHANGER, ${VAR}, <...>) sont ignorées ;
les empreintes listées dans scripts/balayage_secrets_connus.txt (décisions humaines motivées) sont ignorées aussi.
"""
import argparse
import hashlib
import math
import re
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPOT = ROOT  # dépôt analysé ; --depot le change (dépôts temporaires des tests)
CONNUS = ROOT / "scripts" / "balayage_secrets_connus.txt"
LONGUEUR_MAX_LIGNE = 2000  # les fichiers minifiés produisent des lignes énormes : on borne le travail
TAILLE_MAX_BLOB = 2_000_000

# (type, expression, groupe contenant la valeur)
MOTIFS = [
    ("clé privée PEM", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), 0),
    ("clé d'accès AWS", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"), 1),
    ("jeton GitHub", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b"), 1),
    ("jeton Slack", re.compile(r"\b(xox[baprs]-[A-Za-z0-9-]{10,})\b"), 1),
    ("clé Stripe", re.compile(r"\b((?:sk|rk)_live_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{16,})\b"), 1),
    ("clé d'API Google", re.compile(r"\b(AIza[0-9A-Za-z_-]{35})\b"), 1),
    ("jeton JWT", re.compile(r"\b(eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b"), 1),
    ("mot de passe dans une URL", re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@'\"<>${}]+:([^\s@'\"/<>${}]{6,})@"), 1),
    ("SECRET_KEY Django littérale", re.compile(r"""SECRET_KEY\s*=\s*['"]([^'"\s]{20,})['"]"""), 1),
    ("mot de passe en commentaire", re.compile(r"""(?i)#.{0,40}\bpass(?:word)?\b[^=:\n]{0,25}[=:]\s*([^\s'"]{6,})"""), 1),
    ("affectation littérale de secret", re.compile(
        r"""(?i)\b\w*(?:secret|passw(?:or)?d|passwd|pwd|token|api[_-]?key|private[_-]?key|credential)\w*"?\s*[:=]\s*['"]([^'"\s]{12,})['"]"""), 1),
]
# Variables d'environnement : NOM=valeur (fichiers .env, Dockerfile, compose, CI).
AFFECTATION_ENV = re.compile(r"""(?i)^\s*(?:export\s+|ENV\s+)?([A-Z0-9_]*(?:SECRET|PASSWORD|PASSWD|TOKEN|API_?KEY|PRIVATE_?KEY)[A-Z0-9_]*)\s*[:=]\s*([^\s#'"]{12,})\s*(?:#.*)?$""")

REMPLISSAGE = re.compile(
    r"(?i)(exemple|example|changer|change.?me|placeholder|votre|your[_-]|xxx|\.\.\.|…|<[^>]*>|^\$\{?[A-Za-z_]+\}?$|\$\{|%\(|\{\{|\{[a-z_]+\}"
    r"|os\.environ|getenv|token_urlsafe|get_random|secrets\.|motdepasse|mot-de-passe|\bpassword\b|\bdummy|\bfake|factice|fictif|\btest|aleatoire|aléatoire"
    r"|^(?:none|null|true|false)$|redacted|masqué|\*{3,})")
CHEMINS_SENSIBLES = re.compile(r"(?i)(^|/)(\.env(\.(?!example|sample|exemple)[^/]*)?|id_rsa|id_ed25519|[^/]+\.(pem|p12|pfx|jks|keystore|sqlite3?|db))$")
CHEMINS_IGNORES = re.compile(r"(^|/)(uv\.lock|package-lock\.json|[^/]+\.(min\.js|map|svg|woff2?|png|jpe?g|gif|ico|pdf|zip))$")


def empreinte(valeur: str) -> str:
    return hashlib.sha256(valeur.encode("utf-8", "replace")).hexdigest()[:8]


def entropie(texte: str) -> float:
    if not texte:
        return 0.0
    return -sum((texte.count(c) / len(texte)) * math.log2(texte.count(c) / len(texte)) for c in set(texte))


def empreintes_connues() -> set:
    if not CONNUS.exists():
        return set()
    lignes = (ligne.split("#", 1)[0].strip() for ligne in CONNUS.read_text(encoding="utf-8").splitlines())
    return {ligne.split()[0] for ligne in lignes if ligne}


def valeur_plausible(valeur: str, generique: bool) -> bool:
    if REMPLISSAGE.search(valeur):
        return False
    if not generique:
        return True
    # Affectation générique : une vraie valeur mélange lettres et chiffres/symboles et n'est pas un mot courant.
    return entropie(valeur) >= 2.5 and bool(re.search(r"[A-Za-z]", valeur))


def constats_ligne(ligne: str, connus: set, chemin: str = ""):
    """Types et empreintes trouvés dans UNE ligne (jamais la valeur)."""
    if len(ligne) > LONGUEUR_MAX_LIGNE:
        return
    vus = set()
    for type_, motif, groupe in MOTIFS:
        for trouve in motif.finditer(ligne):
            valeur = trouve.group(groupe)
            generique = type_ in ("affectation littérale de secret", "mot de passe en commentaire")
            if type_ == "clé privée PEM" or valeur_plausible(valeur, generique):
                vus.add((type_, empreinte(valeur)))
    # Affectations NOM=valeur : fichiers de configuration seulement (en Python, `x = f(y)` est du code, couvert par les motifs ci-dessus).
    env = None if chemin.endswith(".py") else AFFECTATION_ENV.match(ligne)
    if env and valeur_plausible(env.group(2), True):
        vus.add(("variable d'environnement renseignée", empreinte(env.group(2))))
    for type_, empr in sorted(vus):
        if empr not in connus:
            yield type_, empr


def constats_chemin(chemin: str, connus: set):
    if CHEMINS_SENSIBLES.search(chemin):
        empr = empreinte("chemin:" + chemin)
        if empr not in connus:
            yield "fichier sensible suivi", empr


def git_octets(*args: str) -> bytes:
    done = subprocess.run(["git", *args], cwd=DEPOT, capture_output=True, check=False)  # noqa: S603, S607 - arguments internes, sans shell
    if done.returncode != 0:
        raise SystemExit(f"git {args[0]} a échoué : {done.stderr.decode('utf-8', 'replace')[:200]}")
    return done.stdout


def git(*args: str) -> str:
    return git_octets(*args).decode("utf-8", "replace")


def balayer_diff(texte: str, connus: set):
    """Lignes ajoutées d'un `git diff`/`git log -p` : produit (commit, chemin, numéro, type, empreinte)."""
    commit, chemin, numero = "", "", 0
    for brute in texte.splitlines():
        if brute.startswith("\x01commit "):
            commit = brute[8:20]
        elif brute.startswith("+++ "):
            continue
        elif brute.startswith("diff --git "):
            correspond = re.search(r" b/(.+)$", brute)
            chemin = correspond.group(1) if correspond else ""
            for type_, empr in constats_chemin(chemin, connus) if chemin else ():
                yield commit, chemin, 0, type_, empr
        elif brute.startswith("@@"):
            correspond = re.search(r"\+(\d+)", brute)
            numero = int(correspond.group(1)) - 1 if correspond else 0
        elif brute.startswith("+") and chemin and not CHEMINS_IGNORES.search(chemin):
            numero += 1
            for type_, empr in constats_ligne(brute[1:], connus, chemin):
                yield commit, chemin, numero, type_, empr
        elif not brute.startswith("-"):
            numero += 1


def balayer_texte(chemin: str, contenu: str, connus: set):
    for type_, empr in constats_chemin(chemin, connus):
        yield "", chemin, 0, type_, empr
    if CHEMINS_IGNORES.search(chemin):
        return
    for numero, ligne in enumerate(contenu.splitlines(), 1):
        for type_, empr in constats_ligne(ligne, connus, chemin):
            yield "", chemin, numero, type_, empr


def constats_arbre(connus: set):
    fichiers = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    for chemin in filter(None, fichiers):
        fichier = DEPOT / chemin
        if not fichier.is_file() or fichier.stat().st_size > TAILLE_MAX_BLOB:
            continue
        try:
            contenu = fichier.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            yield from balayer_texte(chemin, "", connus)  # binaire : seul le chemin est examiné
            continue
        yield from balayer_texte(chemin, contenu, connus)


def constats_historique(connus: set):
    sortie = git("log", "--all", "--reflog", "--root", "-p", "-m", "--first-parent", "--no-color", "--no-ext-diff", "--format=%x01commit %H")
    # --first-parent : un secret introduit sur une branche apparaît à son commit ; les fusions n'ajoutent rien de neuf.
    # Branches fusionnées non couvertes par la première lignée : second passage sans -m ni --first-parent.
    yield from balayer_diff(sortie, connus)
    sortie = git("log", "--all", "--reflog", "--root", "-p", "--no-color", "--no-ext-diff", "--format=%x01commit %H")
    yield from balayer_diff(sortie, connus)
    # Objets inaccessibles (fichiers supprimés puis purgés des références) : blobs orphelins.
    for ligne in git("fsck", "--unreachable", "--no-reflogs", "--no-progress").splitlines():
        morceaux = ligne.split()
        if len(morceaux) == 3 and morceaux[1] == "blob":
            taille = int(git("cat-file", "-s", morceaux[2]).strip() or 0)
            if taille > TAILLE_MAX_BLOB:
                continue
            contenu = git("cat-file", "-p", morceaux[2])
            for _c, _p, numero, type_, empr in balayer_texte("(objet inaccessible)", contenu, connus):
                yield "orphelin:" + morceaux[2][:8], "(objet inaccessible)", numero, type_, empr


def constats_diff(base, connus: set):
    texte = git("diff", "--no-color", "--no-ext-diff", "-U0", f"{base}...HEAD") if base else git("diff", "--cached", "--no-color", "--no-ext-diff", "-U0")
    yield from balayer_diff(texte, connus)


def regrouper(constats):
    groupes = OrderedDict()
    for commit, chemin, numero, type_, empr in constats:
        cle = (type_, empr, chemin)
        entree = groupes.setdefault(cle, {"commits": [], "lignes": set()})
        if commit and commit not in entree["commits"]:
            entree["commits"].append(commit)
        if numero:
            entree["lignes"].add(numero)
    return groupes


def branches_contenant(commit: str) -> str:
    if not commit or commit.startswith("orphelin:"):
        return "-"
    sortie = git("for-each-ref", "--contains", commit, "--format=%(refname:short)").split()
    return ",".join(sortie[:5]) + ("…" if len(sortie) > 5 else "") if sortie else "(aucune référence)"


def main(argv=None) -> int:
    analyse = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = analyse.add_mutually_exclusive_group()
    mode.add_argument("--diff", nargs="?", const="", metavar="BASE", help="lignes ajoutées (index, ou BASE...HEAD)")
    mode.add_argument("--tree", action="store_true", help="arbre de travail")
    mode.add_argument("--history", action="store_true", help="tout l'historique")
    analyse.add_argument("--depot", type=Path, default=ROOT, help="dépôt à analyser (défaut : celui du script)")
    analyse.add_argument("--rapport-seul", action="store_true", help="code de sortie 0 même avec des constats")
    args = analyse.parse_args(argv)
    global DEPOT
    DEPOT = args.depot.resolve()
    connus = empreintes_connues()
    if args.history:
        constats, libelle = constats_historique(connus), "historique"
    elif args.tree:
        constats, libelle = constats_arbre(connus), "arbre"
    else:
        constats, libelle = constats_diff(args.diff or None, connus), "diff"
    groupes = regrouper(constats)
    for (type_, empr, chemin), entree in groupes.items():
        premier = entree["commits"][-1] if entree["commits"] else ""
        lignes = ",".join(str(n) for n in sorted(entree["lignes"])[:5])
        where = f"{chemin}:{lignes}" if lignes else chemin
        detail = f"commits={len(entree['commits'])} premier={premier[:8] or '-'} refs={branches_contenant(premier)}" if libelle == "historique" else ""
        print(f"{type_} | {where} | {empr} | {detail}".rstrip(" |"))
    print(f"[balayage {libelle}] {len(groupes)} constat(s)", file=sys.stderr)
    return 0 if (not groupes or args.rapport_seul) else 1


if __name__ == "__main__":
    sys.exit(main())
