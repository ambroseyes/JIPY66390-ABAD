"""Lance une commande PostgreSQL (pg_dump, pg_restore, psql...) avec la connexion dans l'ENVIRONNEMENT.

    DJANGO_DATABASE_URL=postgresql://... python scripts/with_pg_env.py -- pg_dump --format=custom ...
    python scripts/with_pg_env.py --url-var RESTORE_DATABASE_URL -- psql -c "SELECT 1"

Pourquoi : un mot de passe passé en argument est visible de tous les utilisateurs de la machine (`ps`) et
s'inscrit dans les journaux de commandes. Ici il passe par PGPASSWORD, que seul le processus lancé voit.
L'analyse de l'URL est celle de l'application (src/dburl.py) : mêmes règles, dont TLS exigé pour une base distante.
Aucun message n'affiche l'URL ni le mot de passe.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.dburl import database_from_url  # noqa: E402


def fail(message, code=2):
    print(f"with_pg_env : {message}", file=sys.stderr)
    return code


def main(argv):
    args = argv[1:]
    url_var = "DJANGO_DATABASE_URL"
    if args[:1] == ["--url-var"] and len(args) >= 2:
        url_var, args = args[1], args[2:]
    if args[:1] != ["--"] or len(args) < 2:
        return fail("usage : with_pg_env.py [--url-var NOM] -- commande [arguments]")
    command = args[1:]
    url = os.environ.get(url_var, "").strip()
    if not url:
        return fail(f"la variable {url_var} est vide ou absente")
    try:
        conf = database_from_url(url, debug=False, base_dir=ROOT)
    except RuntimeError as error:  # le message ne reproduit jamais l'URL
        return fail(f"{url_var} : {error}")
    if not conf["ENGINE"].endswith("postgresql"):
        return fail(f"{url_var} doit désigner une base PostgreSQL")
    env = dict(os.environ)
    env.update(PGHOST=conf["HOST"], PGPORT=conf["PORT"], PGUSER=conf["USER"],
               PGPASSWORD=conf["PASSWORD"], PGDATABASE=conf["NAME"])
    sslmode = conf.get("OPTIONS", {}).get("sslmode")
    if sslmode:
        env["PGSSLMODE"] = sslmode
    for key in [k for k, v in env.items() if k.startswith("PG") and v == ""]:
        del env[key]  # une variable PG vide est lue par libpq comme une valeur : mieux vaut l'omettre
    try:
        os.execvpe(command[0], command, env)  # noqa: S606 - lancer cette commande est l'objet du script, sans shell
    except FileNotFoundError:
        return fail(f"commande introuvable : {command[0]}", 127)
    except OSError as error:  # permission refusée, format d'exécutable invalide...
        return fail(f"impossible d'exécuter {command[0]} : {error.strerror}", 126)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
