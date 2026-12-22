"""Contrôles exécutés par scripts/migrations_postgresql.sh sur une PostgreSQL JETABLE (jamais sur une base réelle).

    python scripts/migrations_postgresql_checks.py rights      # droits du rôle d'exécution sur la piste d'audit
    python scripts/migrations_postgresql_checks.py roundtrip   # aller-retour des migrations récentes avec des lignes synthétiques

Variables : MIGRATIONS_PG_ADMIN_URL (superutilisateur de l'instance jetable, pour poser des lignes sans clés étrangères),
DJANGO_DATABASE_URL_OWNER, MIGRATIONS_PG_RUNTIME_URL. Toutes pointent 127.0.0.1 ; aucune n'est affichée.
Les valeurs de test sont synthétiques (« x », 1, 0) ; aucune donnée réelle.
"""
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg import errors

ROOT = Path(__file__).resolve().parent.parent
PRET = "md_finance_fiche_pret_immobilier"
DEVIS = "md_travaux_fiche_proposition_travaux"
ECHEANCE = "md_locative_echeanceloyer"
# (application, migration d'arrivée « récente », migration juste avant)
RECENTES = (("md_finance", "0009", "0007"), ("md_travaux", "0009", "0008"), ("md_locative", "0018", "0017"))
FILLERS = {"integer": 1, "bigint": 1, "smallint": 1, "numeric": Decimal("0"), "boolean": False, "date": "2026-01-01",
           "timestamp with time zone": "2026-01-01T00:00:00+00", "jsonb": "{}", "text": "x", "character varying": "x"}


def url(name):
    value = (os.environ.get(name) or "").strip()
    if not value:
        raise SystemExit(f"Variable manquante : {name}")
    return value


def manage(*args):
    """manage.py avec le rôle propriétaire ; renvoie (code, sortie). L'URL n'est pas affichée."""
    env = {**os.environ, "DJANGO_DEBUG": "true", "DJANGO_DATABASE_URL": url("DJANGO_DATABASE_URL_OWNER"), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT, env=env, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes
    return done.returncode, done.stdout + done.stderr


def must_manage(*args):
    code, output = manage(*args)
    if code != 0:
        raise SystemExit(f"échec : manage.py {' '.join(args)}\n{output[-1500:]}")


def insert(connection, table, **values):
    """Insère UNE ligne : colonnes obligatoires remplies par type, clés étrangères ignorées (réplica), `values` prioritaire."""
    columns = connection.execute(
        "SELECT column_name, data_type FROM information_schema.columns WHERE table_schema='public' AND table_name=%s "
        "AND is_nullable='NO' AND column_default IS NULL AND is_identity='NO'", (table,)).fetchall()
    row = {name: FILLERS[kind] for name, kind in columns}
    row.update(values)
    names = list(row)
    connection.execute(f'INSERT INTO "{table}" ({", ".join(names)}) VALUES ({", ".join(["%s"] * len(names))})', [row[n] for n in names])


def rows(connection, query):
    return connection.execute(query).fetchall()


def constraints(connection, table):
    return sorted(r[0] for r in rows(connection, f"SELECT conname FROM pg_constraint WHERE conrelid = '{table}'::regclass AND contype = 'c'"))


def indexes(connection):
    return sorted(r[0] for r in rows(connection, f"SELECT indexname FROM pg_indexes WHERE tablename = '{ECHEANCE}'"))


def verdicts():
    failures = []

    def check(label, condition):
        print(("OK   " if condition else "ÉCHEC"), label)
        if not condition:
            failures.append(label)
    return check, failures


def rights():
    """Écriture d'audit autorisée ; UPDATE, DELETE, TRUNCATE refusés par les DROITS (pas seulement par les déclencheurs)."""
    check, failures = verdicts()
    with psycopg.connect(url("MIGRATIONS_PG_RUNTIME_URL"), autocommit=True) as run:
        run.execute("INSERT INTO audit_auditevent (horodatage, action, objet_type, objet_id, resultat, details) "
                    "VALUES (now(), 'connexion', '', '', 'succes', '{}')")
        check("rôle d'exécution : INSERT dans audit_auditevent accepté", rows(run, "SELECT count(*) FROM audit_auditevent")[0][0] == 1)
        for label, statement in (("UPDATE", "UPDATE audit_auditevent SET resultat = 'echec'"), ("DELETE", "DELETE FROM audit_auditevent"),
                                 ("TRUNCATE", "TRUNCATE audit_auditevent")):
            try:
                run.execute(statement)
                check(f"rôle d'exécution : {label} refusé", False)
            except errors.InsufficientPrivilege:
                check(f"rôle d'exécution : {label} refusé (droit insuffisant)", True)
        check("rôle d'exécution : écriture ordinaire accordée (INSERT sur une autre table)",
              run.execute("SELECT has_table_privilege(current_user, 'auth_user', 'INSERT')").fetchone()[0])
        check("rôle d'exécution : pas propriétaire du schéma (CREATE TABLE refusé)",
              not run.execute("SELECT has_schema_privilege(current_user, 'public', 'CREATE')").fetchone()[0])
    with psycopg.connect(url("DJANGO_DATABASE_URL_OWNER"), autocommit=True) as owner:
        try:
            owner.execute("UPDATE audit_auditevent SET resultat = 'echec'")
            check("propriétaire : UPDATE refusé par le déclencheur (seconde ligne de défense)", False)
        except errors.Error as error:
            check("propriétaire : UPDATE refusé par le déclencheur (seconde ligne de défense)", not isinstance(error, errors.InsufficientPrivilege))
    return failures


def roundtrip():
    check, failures = verdicts()
    new = {"md_finance": "0009", "md_travaux": "0009", "md_locative": "0018"}
    with psycopg.connect(url("MIGRATIONS_PG_ADMIN_URL"), autocommit=True) as admin:
        admin.execute("SET session_replication_role = replica")
        # --- A. lignes posées à l'état récent, aller-retour
        insert(admin, PRET, duree_pret=60, designation="synthetique-60")
        insert(admin, PRET, duree_pret=18, designation="synthetique-18", code="b")
        insert(admin, DEVIS, reference_devis="devis-synthetique", montant_ht=Decimal("100.10"), tva=Decimal("20.02"), montant_ttc=Decimal("120.12"))
        insert(admin, ECHEANCE, numero=1, date_echeance="2026-01-05", montant=Decimal("500.00"), montant_regle=Decimal("200.00"))
        before_constraints = {t: constraints(admin, t) for t in (PRET, DEVIS)}
        before_indexes = indexes(admin)
        for app, _, previous in RECENTES:
            must_manage("migrate", app, previous, "--noinput")
        check("retour arrière : durée en mois recopiée en texte « N mois »",
              rows(admin, f"SELECT duree_pret FROM {PRET} ORDER BY designation") == [("18 mois",), ("60 mois",)])
        check("retour arrière : contraintes de montant du devis retirées",
              "fiche_proposition_travaux_montants_positifs_ou_nuls" not in constraints(admin, DEVIS))
        check("retour arrière : index partiel des impayés retiré", "echeance_loyer_impayes" not in indexes(admin))
        check("retour arrière : montants du devis et de l'échéance inchangés",
              rows(admin, f"SELECT montant_ht, tva, montant_ttc FROM {DEVIS}") == [(Decimal("100.10"), Decimal("20.02"), Decimal("120.12"))]
              and rows(admin, f"SELECT montant, montant_regle FROM {ECHEANCE}") == [(Decimal("500.00"), Decimal("200.00"))])
        for app, arrival, _ in RECENTES:
            must_manage("migrate", app, arrival, "--noinput")
        check("aller de nouveau : durées entières conservées (60 et 18 mois)",
              rows(admin, f"SELECT duree_pret FROM {PRET} ORDER BY designation") == [(18,), (60,)])
        check("aller de nouveau : contraintes CHECK identiques à l'état initial",
              {t: constraints(admin, t) for t in (PRET, DEVIS)} == before_constraints)
        check("aller de nouveau : index identiques à l'état initial", indexes(admin) == before_indexes)
        check("aller de nouveau : montants conservés",
              rows(admin, f"SELECT montant_ht, tva, montant_ttc FROM {DEVIS}") == [(Decimal("100.10"), Decimal("20.02"), Decimal("120.12"))])
        # --- B. lignes posées à l'état ANCIEN (texte libre), migration en avant
        for app, _, previous in RECENTES:
            must_manage("migrate", app, previous, "--noinput")
        admin.execute(f"DELETE FROM {PRET}")
        insert(admin, PRET, duree_pret="5ans", designation="a")
        insert(admin, PRET, duree_pret="18 mois", designation="b", code="b")
        must_manage("migrate", "md_finance", "0009", "--noinput")
        check("anciennes durées texte converties (« 5ans » → 60, « 18 mois » → 18)",
              rows(admin, f"SELECT duree_pret FROM {PRET} ORDER BY designation") == [(60,), (18,)])
        # --- C. refus : durée non convertible. DDL transactionnel : la colonne ajoutée par 0008 ne doit pas rester.
        must_manage("migrate", "md_finance", "0007", "--noinput")
        insert(admin, PRET, duree_pret="12jr", designation="c", code="c")
        code, output = manage("migrate", "md_finance", "0008", "--noinput")
        columns = [r[0] for r in rows(admin, f"SELECT column_name FROM information_schema.columns WHERE table_name='{PRET}'")]
        check("durée en jours : migration 0008 refusée (code ≠ 0)", code != 0 and "refusée" in output)
        check("durée en jours : rien n'est resté (PostgreSQL annule aussi l'AddField)", "duree_pret_mois" not in columns)
        admin.execute(f"DELETE FROM {PRET}")
        # --- D. refus : montant négatif avant 0009 de md_travaux
        must_manage("migrate", "md_travaux", "0008", "--noinput")
        insert(admin, DEVIS, reference_devis="devis-negatif", montant_ht=Decimal("-1.00"), tva=Decimal("0"), montant_ttc=Decimal("0"))
        code, output = manage("migrate", "md_travaux", "0009", "--noinput")
        check("montant négatif : migration md_travaux.0009 refusée", code != 0 and "refusée" in output)
        admin.execute(f"DELETE FROM {DEVIS}")
        for app, arrival in new.items():
            must_manage("migrate", app, arrival, "--noinput")
        check("état final : plus aucune migration en attente", "[ ]" not in manage("showmigrations")[1])
    return failures


def main(argv):
    action = {"rights": rights, "roundtrip": roundtrip}.get(argv[1] if len(argv) > 1 else "")
    if action is None:
        print(__doc__)
        return 2
    failures = action()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
