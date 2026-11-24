"""Contrôle d'intégrité d'une sauvegarde : fichier SHA256SUMS dans le dossier de la sauvegarde.

    python scripts/checksums.py write  DOSSIER   écrit SHA256SUMS pour les fichiers du dossier
    python scripts/checksums.py verify DOSSIER   code 0 seulement si tout correspond

La vérification est stricte : fichier altéré, manquant, ou **en trop** (non listé) fait échouer. Sans fichier
SHA256SUMS, rien n'est considéré comme fiable.
"""
import hashlib
import hmac
import sys
from pathlib import Path

SUMS_NAME = "SHA256SUMS"
CHUNK = 1024 * 1024


def digest(path):
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            sha.update(block)
    return sha.hexdigest()


def backup_files(folder):
    return sorted(p for p in folder.iterdir() if p.is_file() and p.name != SUMS_NAME)


def write(folder):
    files = backup_files(folder)
    if not files:
        print("Aucun fichier à signer.", file=sys.stderr)
        return 1
    lines = []
    for path in files:
        try:
            lines.append(f"{digest(path)}  {path.name}\n")
        except OSError:
            print(f"ILLISIBLE : {path.name}", file=sys.stderr)
            return 1
    (folder / SUMS_NAME).write_text("".join(lines), encoding="utf-8")
    return 0


def verify(folder):
    sums = folder / SUMS_NAME
    if not sums.is_file():
        print(f"{SUMS_NAME} absent : intégrité invérifiable.", file=sys.stderr)
        return 1
    try:
        text = sums.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        print(f"ILLISIBLE : {SUMS_NAME}", file=sys.stderr)
        return 1
    expected = {}
    for line in text.splitlines():
        value, _, name = line.partition("  ")
        if value and name:
            expected[name] = value
    problems = []
    for name, value in expected.items():
        if name in (".", "..") or name != Path(name).name:
            # Un nom avec séparateur désignerait un fichier hors du dossier de la sauvegarde.
            problems.append(f"NOM INVALIDE : {name}")
            continue
        path = folder / name
        if not path.is_file():
            problems.append(f"MANQUANT : {name}")
            continue
        try:
            actual = digest(path)
        except OSError:
            problems.append(f"ILLISIBLE : {name}")
            continue
        if not hmac.compare_digest(actual, value):
            problems.append(f"ALTÉRÉ : {name}")
    problems += [f"NON LISTÉ : {p.name}" for p in backup_files(folder) if p.name not in expected]
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


def main(argv):
    if len(argv) != 3 or argv[1] not in ("write", "verify"):
        print(__doc__, file=sys.stderr)
        return 2
    folder = Path(argv[2])
    if not folder.is_dir():
        print(f"Dossier introuvable : {folder}", file=sys.stderr)
        return 2
    try:
        return write(folder) if argv[1] == "write" else verify(folder)
    except OSError as error:
        print(f"Erreur d'accès au dossier : {error.strerror}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
