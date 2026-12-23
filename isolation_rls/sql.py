"""SQL de la protection Row-Level Security : fonctions de lecture du contexte, politiques, activation.

Tout est exécuté par le PROPRIÉTAIRE du schéma (rôle de migration), jamais par le rôle d'exécution : ce dernier ne peut ni créer, ni modifier,
ni supprimer une fonction ou une politique, ni désactiver RLS sur une table (il n'en est pas propriétaire).

Le contexte vit dans trois paramètres de transaction (`set_config(..., true)`), lus par des fonctions STABLE :
    app.organisation_id  agence courante (entier) ; absent, vide ou non numérique => NULL => aucune ligne (FAIL SECURE)
    app.user_id          auteur courant (entier), pour les fiches sans agence
    app.technique        'on' seulement pour une tâche ou une opération d'exploitation explicite
Les noms de table viennent du registre (valeurs statiques), jamais d'une entrée utilisateur ; ils sont néanmoins cités par le moteur.
"""
from isolation_rls.registre import AGENCE, AGENCE_OU_AUTEUR, TableProtegee

FONCTIONS = ("rls_organisation_courante", "rls_utilisateur_courant", "rls_acces_technique")

SQL_FONCTIONS = (
    """CREATE OR REPLACE FUNCTION rls_organisation_courante() RETURNS bigint LANGUAGE sql STABLE AS $f$
        SELECT CASE WHEN current_setting('app.organisation_id', true) ~ '^[0-9]{1,18}$'
                    THEN current_setting('app.organisation_id', true)::bigint END $f$""",
    """CREATE OR REPLACE FUNCTION rls_utilisateur_courant() RETURNS bigint LANGUAGE sql STABLE AS $f$
        SELECT CASE WHEN current_setting('app.user_id', true) ~ '^[0-9]{1,18}$'
                    THEN current_setting('app.user_id', true)::bigint END $f$""",
    """CREATE OR REPLACE FUNCTION rls_acces_technique() RETURNS boolean LANGUAGE sql STABLE AS $f$
        SELECT COALESCE(current_setting('app.technique', true) = 'on', false) $f$""",
)

COMMANDES = ("select", "insert", "update", "delete")


def condition(entree: TableProtegee) -> str:
    agence = "organisation_id = (SELECT rls_organisation_courante())"
    technique = "(SELECT rls_acces_technique())"
    if entree.forme == AGENCE:
        return f"{agence} OR {technique}"
    if entree.forme == AGENCE_OU_AUTEUR:
        return f"{agence} OR (organisation_id IS NULL AND user_id = (SELECT rls_utilisateur_courant())) OR {technique}"
    raise ValueError(f"forme de politique inconnue : {entree.forme}")


def _table(connection, entree):
    return connection.ops.quote_name(entree.table)


def executer(connection, instructions):
    with connection.cursor() as curseur:
        for instruction in instructions:
            curseur.execute(instruction)


def installer_fonctions(connection):
    executer(connection, SQL_FONCTIONS)


def supprimer_fonctions(connection):
    executer(connection, [f"DROP FUNCTION IF EXISTS {nom}()" for nom in FONCTIONS])


def creer_politiques(connection, entree):
    """Quatre politiques (SELECT, INSERT, UPDATE, DELETE), idempotent. Sans ENABLE, elles sont sans effet."""
    table, cond = _table(connection, entree), condition(entree)
    instructions = [f"DROP POLICY IF EXISTS rls_{c} ON {table}" for c in COMMANDES]
    instructions += [
        f"CREATE POLICY rls_select ON {table} FOR SELECT USING ({cond})",
        f"CREATE POLICY rls_insert ON {table} FOR INSERT WITH CHECK ({cond})",
        f"CREATE POLICY rls_update ON {table} FOR UPDATE USING ({cond}) WITH CHECK ({cond})",
        f"CREATE POLICY rls_delete ON {table} FOR DELETE USING ({cond})",
    ]
    executer(connection, instructions)


def supprimer_politiques(connection, entree):
    table = _table(connection, entree)
    executer(connection, [f"DROP POLICY IF EXISTS rls_{c} ON {table}" for c in COMMANDES])


def activer(connection, entree):
    """ENABLE + FORCE : le propriétaire de la table est lui aussi soumis aux politiques."""
    table = _table(connection, entree)
    executer(connection, [f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY", f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"])


def desactiver(connection, entree):
    table = _table(connection, entree)
    executer(connection, [f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY", f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"])


def etat(connection, entree):
    """(RLS activé, FORCE, nombre de politiques) lus dans le catalogue ; None si la table n'existe pas."""
    with connection.cursor() as curseur:
        curseur.execute(
            "SELECT c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) "
            "FROM pg_class c WHERE c.relname = %s AND c.relkind = 'r' AND pg_table_is_visible(c.oid)", [entree.table])
        ligne = curseur.fetchone()
    return None if ligne is None else (ligne[0], ligne[1], ligne[2])
