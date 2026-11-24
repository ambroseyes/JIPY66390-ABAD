"""scripts/demo_roles.py : le rôle d'exécution est créé et reçoit exactement les droits du fichier SQL de référence."""
import importlib.util
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import psycopg

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("demo_roles", ROOT / "scripts" / "demo_roles.py")
demo_roles = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo_roles)

ENV = {"DJANGO_DATABASE_URL_OWNER": "postgresql://owner:pw@db:5432/abad", "POSTGRES_RUNTIME_USER": "abad_app",
       "POSTGRES_RUNTIME_PASSWORD": "pw-exec", "POSTGRES_DB": "abad"}


def rendered(statement, role="abad_app", database="abad"):
    return demo_roles.render(statement, role, database).as_string(None)


class ReferenceSqlTests(unittest.TestCase):
    def setUp(self):
        self.statements = demo_roles.reference_statements((ROOT / "scripts" / "postgresql_roles.sql").read_text(encoding="utf-8"))

    def test_the_reference_file_yields_its_grants_and_the_audit_revoke(self):
        joined = " ".join(self.statements)
        self.assertIn("GRANT CONNECT ON DATABASE", joined)
        self.assertIn("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES", joined)
        self.assertRegex(joined, r"REVOKE UPDATE, DELETE, TRUNCATE ON audit_auditevent")

    def test_no_comment_and_no_empty_statement_survive(self):
        for statement in self.statements:
            self.assertTrue(statement)
            self.assertNotIn("--", statement)

    def test_the_audit_revoke_comes_after_the_broad_grant(self):
        """Dans l'ordre inverse, le GRANT général rendrait à l'application le droit d'effacer la piste d'audit."""
        grant = next(i for i, s in enumerate(self.statements) if "ON ALL TABLES" in s)
        revoke = next(i for i, s in enumerate(self.statements) if "REVOKE" in s and "audit_auditevent" in s)
        self.assertLess(grant, revoke)

    def test_variables_become_quoted_identifiers(self):
        text = rendered(self.statements[0])
        self.assertIn('"abad_app"', text)
        self.assertIn('"abad"', text)
        self.assertNotIn(':"', text)

    def test_a_role_name_cannot_break_out_of_its_quotes(self):
        text = rendered('GRANT CONNECT ON DATABASE :"db" TO :"app_role"', role='x"; DROP ROLE y; --')
        self.assertIn('"x""; DROP ROLE y; --"', text)


class EnvironmentTests(unittest.TestCase):
    def test_each_required_variable_is_checked_and_named_in_the_message(self):
        for name in ENV:
            with self.subTest(variable=name):
                env = {k: v for k, v in ENV.items() if k != name}
                with self.assertRaises(SystemExit) as raised:
                    demo_roles.main(env)
                self.assertIn(name, str(raised.exception))

    def test_a_blank_value_counts_as_missing(self):
        with self.assertRaises(SystemExit):
            demo_roles.main({**ENV, "POSTGRES_RUNTIME_PASSWORD": "   "})


class FailureTests(unittest.TestCase):
    def test_a_connection_failure_exits_1_without_echoing_the_url_or_the_password(self):
        err = io.StringIO()
        with mock.patch.object(psycopg, "connect", side_effect=psycopg.OperationalError("could not connect to postgresql://owner:pw@db:5432/abad")), \
                redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = demo_roles.main(ENV)
        self.assertEqual(code, 1)
        for leak in ("owner", "pw", "postgresql://", "pw-exec"):
            self.assertNotIn(leak, err.getvalue())
        self.assertIn("OperationalError", err.getvalue())

    def test_an_unreadable_reference_file_exits_1(self):
        err = io.StringIO()
        connection = mock.MagicMock()
        with mock.patch.object(psycopg, "connect", return_value=connection), \
                mock.patch.object(Path, "read_text", side_effect=PermissionError("denied")), \
                mock.patch.object(demo_roles, "ensure_role"), redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = demo_roles.main(ENV)
        self.assertEqual(code, 1)
        self.assertNotIn("denied", err.getvalue())


class EnsureRoleTests(unittest.TestCase):
    def run_ensure(self, exists):
        connection = mock.MagicMock()
        connection.execute.return_value.fetchone.return_value = (1,) if exists else None
        demo_roles.ensure_role(connection, "abad_app", "pw-exec")
        return connection.execute.call_args_list[-1].args[0].as_string(None)

    def test_a_missing_role_is_created(self):
        self.assertTrue(self.run_ensure(False).startswith("CREATE ROLE"))

    def test_an_existing_role_only_gets_its_password_updated(self):
        self.assertTrue(self.run_ensure(True).startswith("ALTER ROLE"))

    def test_the_password_is_a_literal_and_the_role_name_an_identifier(self):
        text = self.run_ensure(False)
        self.assertIn("'pw-exec'", text)
        self.assertIn('"abad_app"', text)


if __name__ == "__main__":
    unittest.main()
