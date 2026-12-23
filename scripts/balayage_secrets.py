#!/usr/bin/env python3
"""Balayage local de secrets (SEC-03, SEC-17) : sans réseau, sans dépendance, sans jamais écrire une valeur de secret.

Modes (un seul à la fois) :
  --diff [BASE]   lignes ajoutées par l'index (défaut) ou par BASE...HEAD : pre-commit et CI ;
  --tree          fichiers suivis par Git (et non suivis non ignorés) de l'arbre de travail ;
  --history       toutes les branches, tags, remisages, journaux de références et objets inaccessibles.

Sortie : « type | emplacement | empreinte | détail ». L'empreinte est le début (12 caractères) du SHA-256 de la valeur :
elle permet de reconnaître une valeur sans la révéler. Les fichiers qui ne sont pas lus sont listés :
`NON ANALYSÉ : chemin (raison)`.

Codes de sortie : 0 aucun constat ; 1 au moins un constat ; 2 fichier suivi illisible ou erreur Git (jamais traité comme un succès).
Valeurs factices connues : `scripts/balayage_secrets_connus.txt` du dépôt analysé, une empreinte (12 caractères au moins, 64 de préférence)
par ligne et un motif ; la valeur n'y est jamais écrite. Il n'y a aucune marque d'exemption dans les fichiers analysés.
Limites : une valeur entre guillemets qui contient une espace est ignorée ; ce n'est pas un remplaçant de gitleaks.
"""
import argparse
import hashlib
import math
import re
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Iterator, NamedTuple

ROOT = Path(__file__).resolve().parent.parent
LISTE_CONNUS = Path("scripts") / "balayage_secrets_connus.txt"
LONGUEUR_FENETRE = 2000  # une ligne plus longue (fichier minifié) est analysée par fenêtres qui se recouvrent
RECOUVREMENT = 300
TAILLE_MAX = 5_000_000
EMPREINTE_MIN = 12  # caractères minimum d'une entrée de la liste des valeurs connues
EMPREINTE_AFFICHEE = 12

EXTENSIONS_NON_TEXTE = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".woff", ".woff2", ".ttf", ".pdf", ".zip", ".svg", ".map",
                        ".xlsx", ".docx", ".sqlite3", ".sqlite", ".db", ".mo", ".gz", ".whl"}
FICHIERS_NON_ANALYSES = {"uv.lock": "verrou de dépendances (empreintes de paquets)", "package-lock.json": "verrou de dépendances (empreintes de paquets)"}
# Hors code : une valeur nue (sans guillemets) y est une affectation. En code, `x = autre_variable` n'en est pas une.
EXTENSIONS_SANS_VALEUR_NUE = {".py", ".js", ".ts", ".html", ".css", ".sh", ".md", ".rst", ".txt"}
CHEMINS_SENSIBLES = re.compile(r"(?i)(^|/)(\.env(\.(?!example|sample|exemple)[^/]*)?|id_rsa|id_ed25519|[^/]+\.(pem|p12|pfx|jks|keystore|sqlite3?|db))$")

NOM_SENSIBLE = r"[\w.-]*(?:secret|passw(?:or)?d|pwd|token|api[_-]?key|private[_-]?key|access[_-]?key|credential)[\w.-]*"
MOTIFS_FIXES = (  # (type, expression, groupe contenant la valeur)
    ("clé d'accès AWS", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"), 1),
    ("jeton GitHub", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b"), 1),
    ("jeton Slack", re.compile(r"\b(xox[baprs]-[A-Za-z0-9-]{10,})\b"), 1),
    ("URL de webhook Slack", re.compile(r"hooks\.slack\.com/services/[A-Za-z0-9]+/[A-Za-z0-9]+/([A-Za-z0-9]{16,})"), 1),
    ("clé Stripe", re.compile(r"\b((?:sk|rk)_live_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{16,})\b"), 1),
    ("clé d'API Google", re.compile(r"\b(AIza[0-9A-Za-z_-]{35})\b"), 1),
    ("jeton JWT", re.compile(r"\b(eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b"), 1),
    ("SECRET_KEY Django littérale", re.compile(r"""SECRET_KEY\s*=\s*['"]([^'"\s]{20,})['"]"""), 1),
)
MOTIF_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
MOTIF_BEARER = re.compile(r"""(?i)\bauthorization\b["']?\s*[:=]\s*["']?(?:bearer|basic|token)\s+([A-Za-z0-9._~+/=-]{16,})""")
MOTIF_URL = re.compile(r"""\b[a-z][a-z0-9+.-]*://[^\s/:@'"{}$<>]+:((?![$<{*%])[^\s/@'"{}$<>]{3,})@[^\s'"/]+""", re.IGNORECASE)
# Nom évocateur, puis « : » ou « = », puis une valeur entre guillemets (8 caractères au moins) ou, hors code, une valeur nue.
MOTIF_AFFECTATION = re.compile(
    rf"""(?ix)\b{NOM_SENSIBLE}["']?\s*[:=](?!:)\s*(?:"(?P<dq>[^"\n]{{8,}})"|'(?P<sq>[^'\n]{{8,}})'|(?P<nue>[^\s"'#,;=$<{{(\[][^\s"'#,;]{{7,}}))""")
MOTIF_COMMENTAIRE = re.compile(r"""(?i)#.{0,40}\bpass(?:word)?\b[^=:\n]{0,25}[=:]\s*([^\s'"]{6,})""")

# Mots ENTIERS qui désignent une valeur factice (jamais une sous-chaîne : « attestation » ne contient pas le mot « test »).
MOTS_FACTICES = {"exemple", "example", "changeme", "changer", "placeholder", "dummy", "factice", "fictif", "fictive", "motdepasse",
                 "votre", "your", "test", "xxx", "xxxx", "password", "passwd", "pass"}
MODELE_FACTICE = re.compile(r"(?i)(<[^>]*>|\$\{|%\(|\{\{|\.\.\.|…|redacted|masqué|\*{3,})")


def empreinte(valeur: str) -> str:
    return hashlib.sha256(valeur.encode("utf-8", "replace")).hexdigest()


def entropie(texte: str) -> float:
    if not texte:
        return 0.0
    return -sum((texte.count(c) / len(texte)) * math.log2(texte.count(c) / len(texte)) for c in set(texte))


def est_factice(valeur: str) -> bool:
    mots = [m for m in re.split(r"[^a-z0-9]+", valeur.lower()) if m]
    if set(mots) & MOTS_FACTICES or "".join(mots) == "motdepasse":
        return True
    if re.fullmatch(r"[x*0-]{4,}", valeur.lower()) or valeur.startswith(("$", "{", "<", "%(")):
        return True
    return bool(MODELE_FACTICE.search(valeur))


class Constat(NamedTuple):
    commit: str
    chemin: str
    numero: int
    type_: str
    empreinte: str  # SHA-256 complet : jamais la valeur


def charger_connus(depot: Path) -> list:
    chemin = depot / LISTE_CONNUS
    if not chemin.is_file():
        return []
    entrees = [ligne.split("#", 1)[0].strip().lower() for ligne in chemin.read_text(encoding="utf-8").splitlines()]
    entrees = [e for e in entrees if e]
    trop_courtes = [e for e in entrees if len(e) < EMPREINTE_MIN or not re.fullmatch(r"[0-9a-f]+", e)]
    if trop_courtes:
        print(f"{LISTE_CONNUS} : {len(trop_courtes)} entrée(s) de moins de {EMPREINTE_MIN} caractères hexadécimaux, refusées.", file=sys.stderr)
        raise SystemExit(2)
    return entrees


def fenetres(ligne: str) -> Iterator[str]:
    if len(ligne) <= LONGUEUR_FENETRE:
        yield ligne
        return
    for debut in range(0, len(ligne), LONGUEUR_FENETRE - RECOUVREMENT):
        yield ligne[debut:debut + LONGUEUR_FENETRE]


class Balayage:
    """Un dépôt analysé, avec la liste des valeurs connues, les fichiers non analysés et les fichiers illisibles."""

    def __init__(self, depot: Path):
        self.depot = depot
        self.connus = charger_connus(depot)
        self.non_analyses: dict = {}
        self.illisibles: list = []

    # --- Git -------------------------------------------------------------------------------------------------------
    def git_octets(self, *args: str) -> bytes:
        done = subprocess.run(["git", *args], cwd=self.depot, capture_output=True, check=False)  # noqa: S603, S607 - arguments internes, sans shell
        if done.returncode != 0:
            print(f"git {args[0]} a échoué : {done.stderr.decode('utf-8', 'replace')[:200]}", file=sys.stderr)
            raise SystemExit(2)
        return done.stdout

    def git(self, *args: str) -> str:
        return self.git_octets(*args).decode("utf-8", "replace")

    # --- Règles ----------------------------------------------------------------------------------------------------
    def est_connu(self, complet: str) -> bool:
        return any(complet.startswith(entree) for entree in self.connus)

    def raison_non_analyse(self, chemin: str):
        nom = chemin.rsplit("/", 1)[-1]
        if nom in FICHIERS_NON_ANALYSES:
            return FICHIERS_NON_ANALYSES[nom]
        if Path(chemin).suffix.lower() in EXTENSIONS_NON_TEXTE or nom.endswith(".min.js"):
            return "binaire ou non texte"
        return None

    def constats_chemin(self, chemin: str) -> Iterator[tuple]:
        if CHEMINS_SENSIBLES.search(chemin):
            complet = empreinte("chemin:" + chemin)
            if not self.est_connu(complet):
                yield "fichier sensible suivi", complet

    def constats_ligne(self, ligne: str, chemin: str, numero: int) -> Iterator[tuple]:
        """(type, empreinte complète) trouvés dans UNE ligne ; jamais la valeur."""
        vus = set()
        for fenetre in fenetres(ligne):
            vus.update(self._constats_fenetre(fenetre, chemin, numero))
        for type_, complet in sorted(vus):
            if not self.est_connu(complet):
                yield type_, complet

    def _constats_fenetre(self, ligne: str, chemin: str, numero: int) -> Iterator[tuple]:
        if MOTIF_PEM.search(ligne):
            yield "clé privée PEM", empreinte(f"{chemin}:{numero}")  # le corps de la clé est sur les lignes suivantes : emplacement
        for type_, motif, groupe in MOTIFS_FIXES:
            for trouve in motif.finditer(ligne):
                valeur = trouve.group(groupe)
                if type_ != "SECRET_KEY Django littérale" or not est_factice(valeur):
                    yield type_, empreinte(valeur)
        for trouve in MOTIF_BEARER.finditer(ligne):
            if not est_factice(trouve.group(1)):
                yield "en-tête Authorization", empreinte(trouve.group(1))
        for trouve in MOTIF_URL.finditer(ligne):
            if not est_factice(trouve.group(1)):
                yield "mot de passe dans une URL", empreinte(trouve.group(1))
        extension = Path(chemin).suffix.lower()
        for trouve in MOTIF_AFFECTATION.finditer(ligne):
            nue = trouve.group("nue") if extension not in EXTENSIONS_SANS_VALEUR_NUE else None
            valeur = trouve.group("dq") or trouve.group("sq") or nue
            if valeur and " " not in valeur and not est_factice(valeur):
                yield "affectation littérale de secret", empreinte(valeur)
        for trouve in MOTIF_COMMENTAIRE.finditer(ligne):
            valeur = trouve.group(1)
            if not est_factice(valeur) and entropie(valeur) >= 2.5:
                yield "mot de passe en commentaire", empreinte(valeur)

    # --- Parcours --------------------------------------------------------------------------------------------------
    def balayer_texte(self, chemin: str, contenu: str) -> Iterator[Constat]:
        for type_, complet in self.constats_chemin(chemin):
            yield Constat("", chemin, 0, type_, complet)
        raison = self.raison_non_analyse(chemin)
        if raison:
            self.non_analyses[chemin] = raison
            return
        for numero, ligne in enumerate(contenu.splitlines(), 1):
            for type_, complet in self.constats_ligne(ligne, chemin, numero):
                yield Constat("", chemin, numero, type_, complet)

    def balayer_diff(self, texte: str) -> Iterator[Constat]:
        """Lignes ajoutées d'un `git diff` / `git log -p`. L'en-tête d'un fichier va de « diff --git » au premier « @@ » :
        une ligne ajoutée qui commence par `++ ` (donc `+++ ` dans le diff) après un « @@ » est du contenu, pas un en-tête."""
        commit, chemin, numero, en_tete = "", "", 0, False
        for brute in texte.splitlines():
            if brute.startswith("\x01commit "):
                commit, en_tete = brute[8:20], False
            elif brute.startswith("diff --git "):
                en_tete = True
                trouve = re.search(r" b/(.+)$", brute)
                chemin = trouve.group(1) if trouve else ""
                for type_, complet in self.constats_chemin(chemin) if chemin else ():
                    yield Constat(commit, chemin, 0, type_, complet)
                raison = self.raison_non_analyse(chemin) if chemin else None
                if raison:
                    self.non_analyses[chemin] = raison
            elif en_tete and not brute.startswith("@@"):
                continue
            elif brute.startswith("@@"):
                en_tete = False
                trouve = re.search(r"\+(\d+)", brute)
                numero = int(trouve.group(1)) - 1 if trouve else 0
            elif brute.startswith("\\"):
                continue  # « \ No newline at end of file » : ne compte pas comme une ligne
            elif brute.startswith("+") and chemin and chemin not in self.non_analyses:
                numero += 1
                for type_, complet in self.constats_ligne(brute[1:], chemin, numero):
                    yield Constat(commit, chemin, numero, type_, complet)
            elif not brute.startswith("-"):
                numero += 1

    def constats_arbre(self) -> Iterator[Constat]:
        supprimes = set(filter(None, self.git("ls-files", "-z", "--deleted").split("\0")))
        for chemin in sorted(set(filter(None, self.git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"))) - supprimes):
            fichier = self.depot / chemin
            if fichier.is_dir() and not fichier.is_symlink():
                continue  # sous-module
            raison = self.raison_non_analyse(chemin)
            try:
                if raison:
                    self.non_analyses[chemin] = raison
                    yield from (Constat("", chemin, 0, t, e) for t, e in self.constats_chemin(chemin))
                    continue
                if fichier.stat().st_size > TAILLE_MAX:
                    self.non_analyses[chemin] = f"plus de {TAILLE_MAX // 1_000_000} Mo"
                    continue
                contenu = fichier.read_bytes().decode("utf-8", errors="replace")
            except OSError:
                self.illisibles.append(chemin)
                continue
            if chemin == str(LISTE_CONNUS):
                continue
            yield from self.balayer_texte(chemin, contenu)

    def constats_historique(self) -> Iterator[Constat]:
        base = ("log", "--all", "--reflog", "--root", "-p", "--no-color", "--no-ext-diff", "--pretty=%x01commit %H")
        yield from self.balayer_diff(self.git(*base, "-m", "--first-parent"))
        yield from self.balayer_diff(self.git(*base))
        # Objets inaccessibles (fichiers supprimés puis détachés des références) : blobs orphelins.
        for ligne in self.git("fsck", "--unreachable", "--no-reflogs", "--no-progress").splitlines():
            morceaux = ligne.split()
            if len(morceaux) == 3 and morceaux[1] == "blob":
                if int(self.git("cat-file", "-s", morceaux[2]).strip() or 0) > TAILLE_MAX:
                    self.non_analyses["blob " + morceaux[2][:8]] = f"plus de {TAILLE_MAX // 1_000_000} Mo"
                    continue
                for c in self.balayer_texte("(objet inaccessible)", self.git("cat-file", "-p", morceaux[2])):
                    yield c._replace(commit="orphelin:" + morceaux[2][:8])

    def constats_diff(self, base) -> Iterator[Constat]:
        arguments = ("diff", "--no-color", "--no-ext-diff", "-U0")
        yield from self.balayer_diff(self.git(*arguments, f"{base}...HEAD") if base else self.git(*arguments, "--cached"))

    def branches_contenant(self, commit: str) -> str:
        if not commit or commit.startswith("orphelin:"):
            return "-"
        noms = [ligne.split()[-1].removeprefix("refs/") for ligne in self.git("for-each-ref", "--contains", commit).splitlines() if ligne.split()]
        return (",".join(noms[:5]) + ("…" if len(noms) > 5 else "")) if noms else "(aucune référence)"


def regrouper(constats: Iterator[Constat]) -> OrderedDict:
    groupes: OrderedDict = OrderedDict()
    for c in constats:
        entree = groupes.setdefault((c.type_, c.empreinte, c.chemin), {"commits": [], "lignes": set()})
        if c.commit and c.commit not in entree["commits"]:
            entree["commits"].append(c.commit)
        if c.numero:
            entree["lignes"].add(c.numero)
    return groupes


def main(argv=None) -> int:
    analyse = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = analyse.add_mutually_exclusive_group()
    mode.add_argument("--diff", nargs="?", const="", metavar="BASE", help="lignes ajoutées (index, ou BASE...HEAD)")
    mode.add_argument("--tree", action="store_true", help="arbre de travail")
    mode.add_argument("--history", action="store_true", help="tout l'historique")
    analyse.add_argument("--depot", type=Path, default=ROOT, help="dépôt à analyser (défaut : celui du script)")
    analyse.add_argument("--empreintes-completes", action="store_true", help="affiche le SHA-256 complet (pour alimenter la liste des valeurs connues)")
    analyse.add_argument("--rapport-seul", action="store_true", help="code de sortie 0 même avec des constats (jamais avec un fichier illisible)")
    args = analyse.parse_args(argv)
    balayage = Balayage(args.depot.resolve())
    if args.history:
        constats, libelle = balayage.constats_historique(), "historique"
    elif args.tree:
        constats, libelle = balayage.constats_arbre(), "arbre"
    else:
        constats, libelle = balayage.constats_diff(args.diff or None), "diff"
    groupes = regrouper(constats)
    longueur = None if args.empreintes_completes else EMPREINTE_AFFICHEE
    for (type_, complet, chemin), entree in groupes.items():
        premier = entree["commits"][-1] if entree["commits"] else ""
        lignes = ",".join(str(n) for n in sorted(entree["lignes"])[:5])
        emplacement = f"{chemin}:{lignes}" if lignes else chemin
        detail = f"commits={len(entree['commits'])} premier={premier[:8] or '-'} refs={balayage.branches_contenant(premier)}" if libelle == "historique" else ""
        print(f"{type_} | {emplacement} | {complet[:longueur]} | {detail}".rstrip(" |"))
    for chemin, raison in sorted(balayage.non_analyses.items()):
        print(f"NON ANALYSÉ : {chemin} ({raison})")
    for chemin in balayage.illisibles:
        print(f"ILLISIBLE : {chemin}", file=sys.stderr)
    print(f"[balayage {libelle}] {len(groupes)} constat(s), {len(balayage.non_analyses)} non analysé(s), {len(balayage.illisibles)} illisible(s)", file=sys.stderr)
    if balayage.illisibles:
        return 2
    return 0 if (not groupes or args.rapport_seul) else 1


if __name__ == "__main__":
    sys.exit(main())
