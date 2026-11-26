"""Exercice de restauration : sauvegarde RÉELLE, restauration dans une base neuve, puis comparaison.

Il crée deux bases de contrôle à partir de DJANGO_DATABASE_URL (rôle avec CREATEDB requis), jamais sur la base
elle-même : la source est migrée puis peuplée d'un jeu d'exemple, sauvegardée avec scripts/backup.sh, restaurée
avec scripts/restore.sh, et la copie est comparée à l'original.

Vérifie : mêmes effectifs dans toutes les tables ; déclencheurs d'ajout seul de l'audit restaurés ET effectifs ;
migrations à jour ; fichiers identiques ; écriture possible ensuite (séquences) ; sauvegarde altérée refusée ;
base non vide refusée.

Code de sortie : 0 tout est vérifié ; 1 échec ; 77 outils clients PostgreSQL plus anciens que le serveur (non testable).
Les bases de contrôle ne sont PAS supprimées (leurs noms sont affichés) : à retirer par vous, après vérification.
Aucun message n'affiche d'URL ni de mot de passe.
"""
import hashlib
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
PY = os.environ.get("PYTHON") or sys.executable
SKIP = 77

SEED = """
from django.contrib.auth.models import User
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from audit.services import record
from audit.models import Action
from core.models import Membre
gerant = User.objects.create_user("gerant", "gerant@agence.fr")
collegue = User.objects.create_user("collegue", "collegue@agence.fr")
Membre.objects.filter(user=collegue).update(organisation=gerant.membre.organisation, role="collaborateur")
FICHE_CLASSE_COMPTABLE.objects.create(user=gerant, designation="Classe 4")
for _ in range(3):
    record(Action.CONNEXION, user=gerant)
"""
WRITE_AFTER = ("from django.contrib.auth.models import User; "
               "User.objects.create_user('apres-restauration', 'apres@agence.fr')")
EXPECTED_TRIGGERS = "audit_auditevent_no_delete,audit_auditevent_no_truncate,audit_auditevent_no_update"

failures = []


def check(label, condition, detail=""):
    if condition:
        print(f"OK    {label}")
    else:
        failures.append(label)
        print(f"ÉCHEC {label}" + (f" : {detail}" if detail else ""))
    return condition


def url_for(url, database):
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path="/" + database))


DELAI_OUTIL = 60          # secondes : version de pg_dump, simple interrogation
DELAI_MAXIMAL = 900       # secondes : migration, sauvegarde, restauration d'un jeu d'exemple


def pg(url, *command, check_rc=False):
    """Commande PostgreSQL avec la connexion de `url` dans l'environnement (jamais en argument)."""
    env = {**os.environ, "DRILL_URL": url}
    done = subprocess.run([PY, str(SCRIPTS / "with_pg_env.py"), "--url-var", "DRILL_URL", "--", *command],  # noqa: S603 - arguments internes, sans shell
                          env=env, capture_output=True, text=True, timeout=DELAI_MAXIMAL)
    if check_rc and done.returncode != 0:
        raise RuntimeError(f"{command[0]} a échoué : {done.stderr.strip()[-300:]}")
    return done


def query(url, sql):
    return pg(url, "psql", "--no-psqlrc", "-tAc", sql, check_rc=True).stdout.strip()


def manage(url, *args):
    env = {**os.environ, "DJANGO_DATABASE_URL": url, "DJANGO_DEBUG": "true"}
    return subprocess.run([PY, "manage.py", *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=DELAI_MAXIMAL)  # noqa: S603 - arguments internes, sans shell


def script(name, **env):
    return subprocess.run(["sh", str(SCRIPTS / name)], cwd=ROOT, capture_output=True, text=True, timeout=DELAI_MAXIMAL,  # noqa: S603, S607 - sh du système, script du dépôt
                          env={**os.environ, "PYTHON": PY, **env})


def major(text):
    found = re.search(r"(\d+)(?:\.\d+)*", text)
    return int(found.group(1)) if found else 0


def quote_identifier(name):
    """Identifiant SQL entre guillemets, guillemets internes doublés (jamais de nom interpolé tel quel)."""
    return '"' + name.replace('"', '""') + '"'


def row_counts(url):
    tables = query(url, "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY 1").splitlines()
    return {t: int(query(url, f"SELECT count(*) FROM {quote_identifier(t)}")) for t in tables}  # noqa: S608 - identifiant échappé


def sha(path):
    """Empreinte du fichier, ou None s'il manque ou est illisible (la vérification échoue alors, sans trace)."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def main():
    base_url = os.environ.get("DJANGO_DATABASE_URL", "")
    if not base_url.startswith(("postgres://", "postgresql://")):
        print("DJANGO_DATABASE_URL doit désigner une base PostgreSQL (rôle avec CREATEDB).", file=sys.stderr)
        return 2
    admin = url_for(base_url, "postgres")

    try:
        tool = subprocess.run(["pg_dump", "--version"], capture_output=True, text=True, timeout=DELAI_OUTIL).stdout  # noqa: S603, S607 - outil client cherché dans le PATH, voulu
    except FileNotFoundError:
        print("pg_dump est introuvable : installer les outils clients PostgreSQL.", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"pg_dump n'a pas pu être lancé : {error.strerror}", file=sys.stderr)
        return 2
    except subprocess.TimeoutExpired:  # jamais le texte de l'erreur : il reprend la commande
        print(f"pg_dump n'a pas répondu dans le délai de {DELAI_OUTIL} s : exercice impossible.", file=sys.stderr)
        return 2
    try:
        server = int(query(admin, "SHOW server_version_num")) // 10000
    except subprocess.TimeoutExpired:
        print("Impossible d'interroger le serveur PostgreSQL : délai dépassé.", file=sys.stderr)
        return 2
    except (RuntimeError, ValueError, OSError) as error:
        print(f"Impossible d'interroger le serveur PostgreSQL : {error}", file=sys.stderr)
        return 2
    if major(tool) < server:
        print(f"pg_dump {major(tool)} est plus ancien que le serveur {server} : exercice impossible.", file=sys.stderr)
        return SKIP

    stamp = f"{int(time.time())}_{secrets.token_hex(2)}"
    names = {k: f"abad_drill_{k}_{stamp}" for k in ("src", "dst", "dst2")}
    urls = {k: url_for(base_url, n) for k, n in names.items()}
    try:
        work = Path(tempfile.mkdtemp(prefix="abad-drill-"))
    except OSError as error:
        print(f"Impossible de créer le dossier temporaire de l'exercice : {error.strerror}", file=sys.stderr)
        return 1
    try:
        for name in names.values():
            pg(admin, "psql", "--no-psqlrc", "-qc", f"CREATE DATABASE {quote_identifier(name)}", check_rc=True)

        # 1. source : schéma, jeu d'exemple, fichiers
        migrated = manage(urls["src"], "migrate", "--noinput")
        check("source migrée depuis une base vide", migrated.returncode == 0, migrated.stderr[-300:])
        seeded = manage(urls["src"], "shell", "-c", SEED)
        check("jeu d'exemple créé (comptes, agence partagée, fiche, événements d'audit)",
              seeded.returncode == 0, seeded.stderr[-300:])
        data = work / "data"
        (data / "media").mkdir(parents=True)
        (data / "private_media").mkdir()
        (data / "media" / "logo.bin").write_bytes(secrets.token_bytes(4096))
        (data / "private_media" / "document.bin").write_bytes(secrets.token_bytes(8192))

        # 2. sauvegarde réelle
        saved = script("backup.sh", BACKUP_DIR=str(work / "sauvegardes"), DATA_DIR=str(data), DJANGO_DATABASE_URL=urls["src"])
        check("sauvegarde réussie", saved.returncode == 0, saved.stderr[-300:])
        if saved.returncode != 0:
            return finish(names)
        lignes = saved.stdout.strip().splitlines()
        if not lignes:
            check("sauvegarde : chemin de la sauvegarde indiqué", False, "aucun chemin affiché par backup.sh")
            return finish(names)
        backup = Path(lignes[-1])
        check("sauvegarde en droits privés (dossier et fichiers)",
              (backup.stat().st_mode & 0o077) == 0 and all((f.stat().st_mode & 0o077) == 0 for f in backup.iterdir()))

        # 3. restauration réelle dans une base neuve
        restored_files = work / "restaure"
        restored_files.mkdir()
        restored = script("restore.sh", BACKUP=str(backup), RESTORE_DATABASE_URL=urls["dst"], RESTORE_DATA_DIR=str(restored_files))
        check("restauration réussie", restored.returncode == 0, restored.stderr[-400:])
        if restored.returncode != 0:
            return finish(names)

        # 4. comparaisons
        before, after = row_counts(urls["src"]), row_counts(urls["dst"])
        check(f"effectifs identiques ({len(before)} tables, {sum(before.values())} lignes)",
              before == after and sum(before.values()) > 0,
              str({t: (before.get(t), after.get(t)) for t in set(before) | set(after) if before.get(t) != after.get(t)}))
        triggers = query(urls["dst"], "SELECT coalesce(string_agg(tgname, ',' ORDER BY tgname), '') FROM pg_trigger "
                                      "WHERE tgrelid = 'audit_auditevent'::regclass AND NOT tgisinternal")
        refusal = pg(urls["dst"], "psql", "--no-psqlrc", "-qc", "UPDATE audit_auditevent SET resultat = 'echec'")
        check("déclencheurs d'ajout seul restaurés et effectifs",
              triggers == EXPECTED_TRIGGERS and refusal.returncode != 0 and "ajout seul" in refusal.stderr,
              f"triggers={triggers!r} rc={refusal.returncode}")
        check("migrations à jour sur la base restaurée", manage(urls["dst"], "migrate", "--check").returncode == 0)
        check("fichier restauré identique",
              all(sha(data / r) is not None and sha(data / r) == sha(restored_files / r)
                  for r in ("media/logo.bin", "private_media/document.bin")))
        wrote = manage(urls["dst"], "shell", "-c", WRITE_AFTER)
        check("écriture possible après restauration (séquences correctes)", wrote.returncode == 0, wrote.stderr[-300:])

        # 5. refus attendus
        tampered = work / "alteree"
        shutil.copytree(backup, tampered)
        with open(tampered / "base.dump", "ab") as handle:
            handle.write(b"x")
        refused = script("restore.sh", BACKUP=str(tampered), RESTORE_DATABASE_URL=urls["dst2"])
        check("sauvegarde altérée refusée", refused.returncode == 4 and query(urls["dst2"], "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'") == "0",
              f"rc={refused.returncode}")
        not_empty = script("restore.sh", BACKUP=str(backup), RESTORE_DATABASE_URL=urls["dst"])
        check("base non vide refusée", not_empty.returncode == 3, f"rc={not_empty.returncode}")
    except subprocess.TimeoutExpired:
        failures.append("délai dépassé")
        print(f"ÉCHEC un sous-processus a dépassé le délai maximal ({DELAI_MAXIMAL} s) : exercice interrompu")
    except (RuntimeError, OSError) as error:
        failures.append(str(error))
        print(f"ÉCHEC {error}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return finish(names)


def finish(names):
    print("Bases de contrôle conservées (à supprimer après vérification) : " + ", ".join(names.values()))
    if failures:
        print(f"{len(failures)} vérification(s) en échec.")
        return 1
    print("RESTAURATION VÉRIFIÉE : la copie restaurée est identique à l'original, protections comprises.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
