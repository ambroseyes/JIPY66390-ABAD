"""RLS (SEC-04) : preuves au niveau de la BASE, sous le rôle d'EXÉCUTION, couche applicative contournée (SQL brut).

Prérequis : PostgreSQL et un rôle d'exécution non propriétaire, sans BYPASSRLS ni super-utilisateur (RLS_TEST_RUNTIME_ROLE, créé par
scripts/rls_postgresql.sh). Le propriétaire du schéma est le rôle qui exécute les tests. Sans eux, ces tests sont SAUTÉS (jamais verts à vide).
"""
import shutil
import subprocess
import unittest

import psycopg
from django.db import connection
from django.test import TransactionTestCase

from isolation_rls import contexte, registre, sql
from tests.support_nettoyage import RetireLesMembresCrees
from tests.support_rls import (
    ROLE_EXECUTION,
    DeuxAgences,
    connexion_execution,
    donner_les_droits_au_role_d_execution,
    poser_contexte_brut,
)

TABLE = "comptes_proprieteorganisation"
COMPTER = f"SELECT count(*) FROM {TABLE}"
LIGNES = f"SELECT organisation_id FROM {TABLE} ORDER BY organisation_id"
PRET = connection.vendor == "postgresql" and bool(ROLE_EXECUTION)


def lignes(curseur, requete=LIGNES):
    curseur.execute(requete)
    return [ligne[0] for ligne in curseur.fetchall()]


@unittest.skipUnless(PRET, "PostgreSQL et RLS_TEST_RUNTIME_ROLE requis (sh scripts/rls_postgresql.sh)")
class IsolationParLaBaseTests(RetireLesMembresCrees, TransactionTestCase):
    entrees_actives = registre.LOT_1

    def _fixture_teardown(self):
        pass

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        donner_les_droits_au_role_d_execution()

    def setUp(self):
        super().setUp()
        self.agences = DeuxAgences()
        self.a, self.b, self.c = self.agences.a.pk, self.agences.b.pk, self.agences.c.pk
        sql.installer_fonctions(connection)
        for entree in self.entrees_actives:
            sql.creer_politiques(connection, entree)
            sql.activer(connection, entree)
        self.addCleanup(self._remettre_en_etat)
        self.execution = connexion_execution()
        self.addCleanup(self.execution.close)

    def _remettre_en_etat(self):
        for entree in registre.TOUTES:
            sql.desactiver(connection, entree)

    # ---- le rôle d'exécution et le propriétaire -------------------------------------------------------------
    def test_runtime_role_is_not_owner_superuser_nor_bypassrls(self):
        with self.execution.cursor() as c:
            c.execute("SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = current_user")
            self.assertEqual(c.fetchone(), (False, False, False, False))
            c.execute("SELECT tableowner FROM pg_tables WHERE tablename = %s", [TABLE])
            self.assertNotEqual(c.fetchone()[0], ROLE_EXECUTION)
        with connection.cursor() as c:
            c.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
            self.assertEqual(c.fetchone(), (False, False), "le propriétaire de test lui-même n'est ni super-utilisateur ni BYPASSRLS")

    # ---- fail secure ----------------------------------------------------------------------------------------
    def test_without_context_the_runtime_role_sees_no_row(self):
        with self.execution.cursor() as c:
            self.assertEqual(lignes(c, COMPTER), [0])

    def test_unreadable_context_values_give_no_row(self):
        with self.execution.cursor() as c:
            for mauvais in ("abc", "1 OR 1=1", "-1", "0", " ", "9" * 40, "1;DROP TABLE x"):
                c.execute("SELECT set_config('app.organisation_id', %s, true)", [mauvais])
                self.assertEqual(lignes(c, COMPTER), [0], mauvais)

    def test_technical_flag_must_be_exactly_on(self):
        with self.execution.cursor() as c:
            for faux in ("true", "ON ", "1", "yes", ""):
                c.execute("SELECT set_config('app.technique', %s, true)", [faux])
                self.assertEqual(lignes(c, COMPTER), [0], faux)

    # ---- SELECT / INSERT / UPDATE / DELETE inter-agences -----------------------------------------------------
    def test_select_is_limited_to_the_context_agency(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, self.a)
            self.assertEqual(lignes(c), [self.a])
            c.execute(f"SELECT count(*) FROM {TABLE} WHERE organisation_id = %s", [self.b])
            self.assertEqual(c.fetchone()[0], 0, "la ligne de B reste invisible même nommée explicitement")

    def test_insert_for_another_agency_is_refused_by_the_database(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, self.a)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute(f"INSERT INTO {TABLE} (organisation_id, proprietaire_id, depuis) VALUES (%s, %s, now())", [self.c, self.agences.gerant_c.pk])

    def test_insert_without_context_is_refused(self):
        with self.execution.cursor() as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute(f"INSERT INTO {TABLE} (organisation_id, proprietaire_id, depuis) VALUES (%s, %s, now())", [self.c, self.agences.gerant_c.pk])

    def test_update_of_another_agency_row_matches_nothing(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, self.a)
            c.execute(f"UPDATE {TABLE} SET proprietaire_id = %s WHERE organisation_id = %s", [self.agences.gerant_a.pk, self.b])
            self.assertEqual(c.rowcount, 0)
        self.assertEqual(self._proprietaire_vu_en_technique(self.b), self.agences.gerant_b.pk)

    def test_moving_an_own_row_to_another_agency_is_refused(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, self.a)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute(f"UPDATE {TABLE} SET organisation_id = %s WHERE organisation_id = %s", [self.c, self.a])

    def test_delete_of_another_agency_row_matches_nothing(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, self.a)
            c.execute(f"DELETE FROM {TABLE} WHERE organisation_id = %s", [self.b])
            self.assertEqual(c.rowcount, 0)
            c.execute(f"DELETE FROM {TABLE}")
            self.assertEqual(c.rowcount, 1, "un DELETE sans WHERE n'atteint que l'agence du contexte")
        self.assertEqual(self._proprietaire_vu_en_technique(self.b), self.agences.gerant_b.pk)

    def test_own_agency_can_be_read_and_written(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, self.a)
            c.execute(f"UPDATE {TABLE} SET depuis = now() WHERE organisation_id = %s", [self.a])
            self.assertEqual(c.rowcount, 1)
            c.execute(f"DELETE FROM {TABLE} WHERE organisation_id = %s", [self.a])
            self.assertEqual(c.rowcount, 1)
            c.execute(f"INSERT INTO {TABLE} (organisation_id, proprietaire_id, depuis) VALUES (%s, %s, now())", [self.a, self.agences.gerant_a.pk])
            self.assertEqual(lignes(c), [self.a])

    # ---- réutilisation d'une connexion ----------------------------------------------------------------------
    def test_a_reused_connection_leaks_nothing_between_requests(self):
        connexion = self.execution
        with connexion.cursor() as c:
            poser_contexte_brut(c, self.a)
            self.assertEqual(lignes(c), [self.a])
        connexion.commit()
        with connexion.cursor() as c:                      # requête suivante, même connexion, aucun contexte posé
            self.assertEqual(lignes(c, COMPTER), [0])
            poser_contexte_brut(c, self.b)
            self.assertEqual(lignes(c), [self.b], "l'agence B ne voit pas A")
        connexion.rollback()                               # requête en erreur : retour en arrière
        with connexion.cursor() as c:
            self.assertEqual(lignes(c, COMPTER), [0])
            c.execute("SELECT current_setting('app.organisation_id', true), current_setting('app.technique', true)")
            self.assertEqual(c.fetchone(), ("", ""), "valeurs retombées à vide, jamais celles de la requête précédente")

    def test_a_session_level_context_would_leak_which_is_why_it_is_never_used(self):
        """Contrôle de sensibilité : avec un contexte de SESSION (`false`), la connexion réutilisée verrait l'agence précédente."""
        connexion = self.execution
        with connexion.cursor() as c:
            c.execute("SELECT set_config('app.organisation_id', %s, false)", [str(self.a)])
        connexion.commit()
        with connexion.cursor() as c:
            self.assertEqual(lignes(c), [self.a], "preuve que le test détecterait une fuite : c'est ce que `true` empêche")

    # ---- le propriétaire de la table n'échappe pas à FORCE ---------------------------------------------------
    def test_the_table_owner_is_subject_to_the_policies(self):
        with connection.cursor() as c:                    # `connection` = propriétaire des tables
            self.assertEqual(lignes(c, COMPTER), [0])
        with contexte.contexte_agence(self.a), connection.cursor() as c:
            self.assertEqual(lignes(c), [self.a])

    def test_without_force_the_owner_would_see_everything_control(self):
        """Contrôle de sensibilité : ENABLE sans FORCE laisserait le propriétaire tout lire ; c'est FORCE qui le contient."""
        table = connection.ops.quote_name(TABLE)
        with connection.cursor() as c:
            c.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            self.assertGreaterEqual(lignes(c, COMPTER)[0], 2)
            c.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            self.assertEqual(lignes(c, COMPTER), [0])

    # ---- contexte technique ----------------------------------------------------------------------------------
    def test_technical_context_sees_every_agency(self):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, technique=True)
            self.assertLessEqual({self.a, self.b}, set(lignes(c)), "le contexte technique voit toutes les agences, les deux de ce test comprises")
            self.assertGreater(len(set(lignes(c))), 1)

    def _proprietaire_vu_en_technique(self, organisation_id):
        with contexte.contexte_technique(), connection.cursor() as c:
            c.execute(f"SELECT proprietaire_id FROM {TABLE} WHERE organisation_id = %s", [organisation_id])
            ligne = c.fetchone()
        return ligne[0] if ligne else None

    # ---- le rôle d'exécution ne peut pas défaire la protection ----------------------------------------------
    def test_runtime_role_cannot_disable_or_alter_the_protection(self):
        for instruction in (f"ALTER TABLE {TABLE} DISABLE ROW LEVEL SECURITY", f"ALTER TABLE {TABLE} NO FORCE ROW LEVEL SECURITY",
                            f"DROP POLICY rls_select ON {TABLE}", f"CREATE POLICY ouvert ON {TABLE} FOR SELECT USING (true)",
                            "CREATE OR REPLACE FUNCTION rls_organisation_courante() RETURNS bigint LANGUAGE sql AS 'SELECT 1::bigint'",
                            "CREATE OR REPLACE FUNCTION public.rls_acces_technique() RETURNS boolean LANGUAGE sql AS 'SELECT true'",
                            "ALTER ROLE CURRENT_USER BYPASSRLS"):
            with self.subTest(instruction=instruction):
                with self.execution.cursor() as c:
                    with self.assertRaises(psycopg.errors.Error):
                        c.execute(instruction)
                self.execution.rollback()

    def test_row_security_off_never_widens_access(self):
        with self.execution.cursor() as c:
            c.execute("SET row_security = off")
            poser_contexte_brut(c, self.a)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                lignes(c)
        self.execution.rollback()

    # ---- sauvegarde : jamais de sauvegarde silencieusement vide -------------------------------------------------
    @unittest.skipUnless(shutil.which("pg_dump"), "pg_dump absent du PATH")
    def test_a_backup_by_a_role_without_bypassrls_fails_instead_of_being_empty(self):
        reglages = connection.settings_dict
        resultat = subprocess.run([shutil.which("pg_dump"), "-h", reglages["HOST"], "-p", str(reglages["PORT"]), "-U", reglages["USER"], "-t", TABLE, "--data-only", reglages["NAME"]],  # noqa: S603 - arguments fixes, binaire résolu par which
                                  capture_output=True, text=True, timeout=60, check=False)
        self.assertNotEqual(resultat.returncode, 0, "pg_dump (row_security=off) doit REFUSER, pas produire un fichier sans ligne")
        self.assertIn("row-level security", resultat.stderr.lower())


@unittest.skipUnless(PRET, "PostgreSQL et RLS_TEST_RUNTIME_ROLE requis (sh scripts/rls_postgresql.sh)")
class SansActivationTests(RetireLesMembresCrees, TransactionTestCase):
    """État livré par défaut : politiques créées par la migration mais RLS NON activé => comportement inchangé, et c'est le défaut que RLS corrige."""

    def _fixture_teardown(self):
        pass

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        donner_les_droits_au_role_d_execution()

    def test_the_migration_leaves_rls_off_but_installs_the_policies(self):
        for entree in registre.LOT_1:
            self.assertEqual(sql.etat(connection, entree), (False, False, 4))

    def test_without_rls_the_runtime_role_reads_every_agency_the_defect(self):
        agences = DeuxAgences()
        connexion = connexion_execution()
        self.addCleanup(connexion.close)
        with connexion.cursor() as c:
            poser_contexte_brut(c, agences.a.pk)
            vues = set(lignes(c))
        self.assertTrue({agences.a.pk, agences.b.pk} <= vues, "SANS RLS, un contexte d'agence A ne limite rien : B est lisible en SQL brut")


@unittest.skipUnless(connection.vendor == "postgresql", "RLS : PostgreSQL seulement")
class MigrationReversibleTests(TransactionTestCase):
    """La migration s'applique, s'inverse et se rejoue ; RLS_ENABLED décide seul de l'activation à la migration."""

    def _fixture_teardown(self):
        pass

    def _migrer(self, cible, **reglages):
        from io import StringIO

        from django.core.management import call_command
        from django.test import override_settings
        with override_settings(**reglages):
            call_command("migrate", "isolation_rls", cible, verbosity=0, stdout=StringIO())

    def _fonctions(self):
        with connection.cursor() as c:
            c.execute("SELECT count(*) FROM pg_proc WHERE proname = ANY(%s)", [list(sql.FONCTIONS)])
            return c.fetchone()[0]

    def test_forward_backward_forward_with_and_without_activation(self):
        entree = registre.LOT_1[0]
        self.addCleanup(self._migrer, "0001", RLS_ENABLED=False)
        self._migrer("zero")
        self.assertEqual((self._fonctions(), sql.etat(connection, entree)), (0, (False, False, 0)), "inversé : ni fonction ni politique, RLS coupé")
        self._migrer("0001", RLS_ENABLED=False)
        self.assertEqual((self._fonctions(), sql.etat(connection, entree)), (3, (False, False, 4)), "réglage coupé : politiques posées, table NON protégée")
        self._migrer("zero")
        self._migrer("0001", RLS_ENABLED=True)
        self.assertEqual(sql.etat(connection, entree), (True, True, 4), "réglage actif à la migration : ENABLE + FORCE")
        self._migrer("zero")
        self.assertEqual((self._fonctions(), sql.etat(connection, entree)), (0, (False, False, 0)))
        self._migrer("0001", RLS_ENABLED=False)


@unittest.skipUnless(connection.vendor == "postgresql", "RLS : PostgreSQL seulement")
class CommandeEtControleTests(TransactionTestCase):
    """`manage.py rls` et le contrôle système empêchent la discordance réglage / base (application aveugle ou défense absente)."""

    def _fixture_teardown(self):
        pass

    def setUp(self):
        self.entree = registre.LOT_1[0]
        sql.installer_fonctions(connection)
        sql.creer_politiques(connection, self.entree)
        sql.desactiver(connection, self.entree)
        self.addCleanup(sql.desactiver, connection, self.entree)

    def _commande(self, *arguments, **reglages):
        from io import StringIO
        from django.core.management import call_command
        from django.test import override_settings
        sortie = StringIO()
        with override_settings(**reglages):
            call_command("rls", *arguments, stdout=sortie)
        return sortie.getvalue()

    def _controle(self, **reglages):
        from django.core.checks import run_checks
        from django.test import override_settings
        with override_settings(**reglages):
            return [m.id for m in run_checks(databases=["default"]) if m.id.startswith("isolation_rls")]

    def test_activation_is_refused_while_the_setting_is_off(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            self._commande("activer", RLS_ENABLED=False)
        self.assertEqual(sql.etat(connection, self.entree)[:2], (False, False))

    def test_activate_status_deactivate_cycle(self):
        self._commande("activer", RLS_ENABLED=True)
        self.assertEqual(sql.etat(connection, self.entree), (True, True, 4))
        self.assertIn("enable=True force=True politiques=4", self._commande("statut", RLS_ENABLED=True))
        self._commande("desactiver", RLS_ENABLED=True)
        self.assertEqual(sql.etat(connection, self.entree)[:2], (False, False))

    def test_status_fails_on_a_mismatch_in_both_directions(self):
        from django.core.management.base import CommandError
        sql.activer(connection, self.entree)
        with self.assertRaises(CommandError):
            self._commande("statut", RLS_ENABLED=False)
        sql.desactiver(connection, self.entree)
        with self.assertRaises(CommandError):
            self._commande("statut", RLS_ENABLED=True)

    def test_system_check_reports_the_blinding_mismatch_as_an_error_and_the_missing_defence_as_a_warning(self):
        sql.activer(connection, self.entree)
        self.assertEqual(self._controle(RLS_ENABLED=False), ["isolation_rls.E001"])
        self.assertEqual(self._controle(RLS_ENABLED=True), [])
        sql.desactiver(connection, self.entree)
        self.assertEqual(self._controle(RLS_ENABLED=True), ["isolation_rls.W001"])
        self.assertEqual(self._controle(RLS_ENABLED=False), [])
