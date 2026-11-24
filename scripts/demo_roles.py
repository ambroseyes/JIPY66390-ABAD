"""Crée le rôle d'exécution de l'application et lui applique les droits de scripts/postgresql_roles.sql.

Lancé une fois par déploiement, avec le rôle PROPRIÉTAIRE (DJANGO_DATABASE_URL_OWNER), après `migrate` : sans psql dans
l'image, le fichier SQL de référence est lu ici, ses variables (:"app_role", :"db") remplacées par des identifiants
protégés. Une seule source de vérité pour les droits. Jamais d'affichage de l'adresse ni du mot de passe.
"""
import os
import re
import sys
from pathlib import Path

import psycopg
from psycopg import sql

ROLES_SQL = Path(__file__).resolve().parent / "postgresql_roles.sql"
MISSING_MESSAGE = "Variable manquante ou vide : {}"


def required(name, environ):
    value = (environ.get(name) or "").strip()
    if not value:
        raise SystemExit(MISSING_MESSAGE.format(name))
    return value


def reference_statements(text):
    """Les instructions du fichier SQL, sans commentaires, avec :"app_role" et :"db" comme paramètres nommés."""
    without_comments = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    return [statement.strip() for statement in without_comments.split(";") if statement.strip()]


def render(statement, app_role, database):
    """Remplace les variables psql par des identifiants protégés (aucune valeur n'est collée dans le texte)."""
    pieces = re.split(r':"(app_role|db)"', statement)
    parts = []
    for index, piece in enumerate(pieces):
        if index % 2 == 0:
            parts.append(sql.SQL(piece))
        else:
            parts.append(sql.Identifier(app_role if piece == "app_role" else database))
    return sql.Composed(parts)


def ensure_role(connection, app_role, password):
    exists = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (app_role,)).fetchone()
    verb = "ALTER" if exists else "CREATE"
    connection.execute(sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(
        sql.SQL(verb), sql.Identifier(app_role), sql.Literal(password)))


def main(environ=None):
    environ = os.environ if environ is None else environ
    owner_url = required("DJANGO_DATABASE_URL_OWNER", environ)
    app_role = required("POSTGRES_RUNTIME_USER", environ)
    password = required("POSTGRES_RUNTIME_PASSWORD", environ)
    database = required("POSTGRES_DB", environ)
    try:
        with psycopg.connect(owner_url, autocommit=True) as connection:
            ensure_role(connection, app_role, password)
            for statement in reference_statements(ROLES_SQL.read_text(encoding="utf-8")):
                connection.execute(render(statement, app_role, database))
    except (psycopg.Error, OSError) as error:
        # Le type de l'erreur suffit : le message du pilote peut citer la connexion.
        print(f"Impossible d'appliquer les droits du rôle d'exécution ({type(error).__name__}).", file=sys.stderr)
        return 1
    print(f"Rôle d'exécution « {app_role} » prêt : droits appliqués, piste d'audit en ajout seul.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
