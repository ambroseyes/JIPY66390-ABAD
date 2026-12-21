"""P1 — unicité de l'e-mail au niveau base : ÉVALUATION seulement. La migration n'est PAS appliquée (voir docs/livraison/dettes/P1-auth.md).

Ces tests prouvent que l'index proposé (unique sur lower(email), hors e-mails vides) a le bon comportement sur la base de test, et que l'état actuel
n'en possède pas encore : ils ne créent rien de durable (tout est annulé en fin de test)."""
from django.contrib.auth.models import User
from django.db import IntegrityError, connection, transaction
from django.test import TestCase

INDEX = "p1_auth_user_email_lower_unique"
CREER = f"CREATE UNIQUE INDEX {INDEX} ON auth_user (lower(email)) WHERE email <> ''"
SUPPRIMER = f"DROP INDEX {INDEX}"


def _index_existants():
    with connection.cursor() as curseur:
        return list(connection.introspection.get_constraints(curseur, "auth_user"))


class IndexProposeTests(TestCase):
    def test_the_database_has_no_unique_email_constraint_today(self):
        self.assertNotIn(INDEX, _index_existants())
        User.objects.create_user("a1", "dup@exemple.test", "x")
        User.objects.create_user("a2", "DUP@exemple.test", "x")           # la base laisse passer le doublon : seul le formulaire protège

    def test_the_proposed_index_refuses_case_variants_but_accepts_many_empty_emails(self):
        with connection.cursor() as curseur:
            curseur.execute(CREER)
        User.objects.create_user("f1", "", "x")
        User.objects.create_user("f2", "", "x")                              # comptes fédérés sans e-mail certifié
        User.objects.create_user("b1", "bob@exemple.test", "x")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("b2", "BOB@exemple.test", "x")
        self.assertEqual(User.objects.filter(email="").count(), 2)

    def test_the_proposed_index_cannot_be_created_over_existing_duplicates_so_nothing_is_merged_silently(self):
        User.objects.create_user("c1", "dup@exemple.test", "x")
        User.objects.create_user("c2", "Dup@exemple.test", "x")
        with self.assertRaises(IntegrityError), transaction.atomic(), connection.cursor() as curseur:
            curseur.execute(CREER)

    def test_the_proposed_index_is_reversible(self):
        with connection.cursor() as curseur:
            curseur.execute(CREER)
            self.assertIn(INDEX, _index_existants())
            curseur.execute(SUPPRIMER)
        self.assertNotIn(INDEX, _index_existants())
