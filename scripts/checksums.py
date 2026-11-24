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
    (folder / SUMS_NAME).write_text("".join(f"{digest(p)}  {p.name}\n" for p in files), encoding="utf-8")
    return 0


def verify(folder):
    sums = folder / SUMS_NAME
    if not sums.is_file():
        print(f"{SUMS_NAME} absent : intégrité invérifiable.", file=sys.stderr)
        return 1
    expected = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        value, _, name = line.partition("  ")
        if value and name:
            expected[name] = value
    problems = []
    for name, value in expected.items():
        path = folder / name
        if not path.is_file():
            problems.append(f"MANQUANT : {name}")
        elif not hmac.compare_digest(digest(path), value):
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
    return write(folder) if argv[1] == "write" else verify(folder)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
