"""D1 : débit et crédit d'une opération diverse deviennent des décimaux, et la BASE refuse les montants incohérents.

Avant : deux colonnes de texte ; seul le formulaire contrôlait (B2-C), la base acceptait « abc », deux montants ou aucun.
Maintenant : `DecimalField(12, 2)` + contrainte « un seul des deux, strictement positif ». La migration convertit sans altérer, et
REFUSE de s'appliquer s'il reste une valeur illisible (rien n'est effacé, rien n'est deviné ; le message donne les identifiants,
jamais les valeurs). Une commande en lecture seule permet de contrôler une base avant de migrer. Données entièrement fictives.
"""
import datetime
import decimal
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase

from md_cptable.controle_montants import MOTIF_AUCUN, MOTIF_DEUX, MOTIF_ILLISIBLE, MOTIF_NUL, analyser, lire_montant_strictement_positif
from md_cptable.models import OPERATION_DIVERSE
from tests.factories import make, make_old

D = decimal.Decimal
AVANT = [("md_cptable", "0007_protection_ecritures")]
NOM_ANCIEN = "avant-od@agence.fr"
TEXTE_A_NE_JAMAIS_AFFICHER = "montant-illisible-confidentiel"


class LireMontantTests(SimpleTestCase):
    def test_accepted_spellings_give_the_same_decimal(self):
        for saisie, attendu in {"1250.50": D("1250.50"), "1250,50": D("1250.50"), "1 250,5": D("1250.50"),
                                "1 250.50": D("1250.50"), "1 250": D("1250.00"), "150": D("150.00"),
                                "0.01": D("0.01"), "9999999999.99": D("9999999999.99")}.items():
            with self.subTest(saisie=saisie):
                self.assertEqual(lire_montant_strictement_positif(saisie), attendu)

    def test_the_result_always_has_two_decimals(self):
        self.assertEqual(str(lire_montant_strictement_positif("150")), "150.00")
        self.assertEqual(str(lire_montant_strictement_positif("7,5")), "7.50")

    def test_empty_values_mean_no_amount(self):
        for vide in (None, "", "   ", " "):
            with self.subTest(vide=vide):
                self.assertIsNone(lire_montant_strictement_positif(vide))

    def test_numbers_already_decimal_are_accepted(self):
        self.assertEqual(lire_montant_strictement_positif(D("12.5")), D("12.50"))
        self.assertEqual(lire_montant_strictement_positif(12), D("12.00"))

    def test_unreadable_values_are_refused_with_the_reason_and_never_the_value(self):
        for illisible in ("abc", "-5", "1.234", "Infinity", "NaN", "1e3", "1" + "0" * 12, "1,234.50", "12 €", "--1"):
            with self.subTest(valeur=illisible):
                with self.assertRaises(ValueError) as contexte:
                    lire_montant_strictement_positif(illisible)
                self.assertEqual(str(contexte.exception), MOTIF_ILLISIBLE)

    def test_zero_is_refused_as_null_not_as_unreadable(self):
        for zero in ("0", "0,00", "0.0"):
            with self.subTest(zero=zero):
                with self.assertRaises(ValueError) as contexte:
                    lire_montant_strictement_positif(zero)
                self.assertEqual(str(contexte.exception), MOTIF_NUL)


class AnalyserTests(SimpleTestCase):
    def test_a_clean_table_has_no_anomaly_and_returns_the_converted_values(self):
        resultat = analyser([(1, "150", None), (2, None, "75,5"), (3, "", "10")])
        self.assertEqual(resultat.anomalies, [])
        self.assertEqual(resultat.total, 3)
        self.assertEqual(resultat.convertis, {1: (D("150.00"), None), 2: (None, D("75.50")), 3: (None, D("10.00"))})

    def test_each_anomaly_is_reported_with_its_identifier_and_reason(self):
        resultat = analyser([(1, "abc", None), (2, "5", "6"), (3, None, None), (4, "0", None), (5, "", ""), (6, "10", None)])
        self.assertEqual({a.identifiant: a.motif for a in resultat.anomalies},
                         {1: MOTIF_ILLISIBLE, 2: MOTIF_DEUX, 3: MOTIF_AUCUN, 4: MOTIF_NUL, 5: MOTIF_AUCUN})
        self.assertEqual(list(resultat.convertis), [6])

    def test_two_unreadable_amounts_on_one_row_count_once(self):
        resultat = analyser([(1, "x", "y")])
        self.assertEqual([a.identifiant for a in resultat.anomalies], [1])

    def test_an_unreadable_amount_next_to_a_valid_one_is_unreadable_not_two_amounts(self):
        resultat = analyser([(1, "abc", "10")])
        self.assertEqual(resultat.anomalies[0].motif, MOTIF_ILLISIBLE)

    def test_the_analysis_never_keeps_the_original_text(self):
        resultat = analyser([(1, TEXTE_A_NE_JAMAIS_AFFICHER, None)])
        self.assertNotIn(TEXTE_A_NE_JAMAIS_AFFICHER, repr(resultat))

    def test_an_empty_table_is_clean(self):
        resultat = analyser([])
        self.assertEqual((resultat.total, resultat.anomalies, resultat.convertis), (0, [], {}))


class ContrainteDeLaBaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        cls.modele = make(OPERATION_DIVERSE, cls.alice)

    def creer_une_operation(self, debit=None, credit=None):
        return make(OPERATION_DIVERSE, self.alice, debit=debit, credit=credit)

    def assert_refuse_par_la_base(self, debit, credit):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.creer_une_operation(debit, credit)

    def test_a_debit_alone_or_a_credit_alone_is_accepted(self):
        self.assertEqual(self.creer_une_operation(D("150.00")).debit, D("150.00"))
        self.assertEqual(self.creer_une_operation(None, D("75.50")).credit, D("75.50"))

    def test_both_amounts_are_refused_by_the_database(self):
        self.assert_refuse_par_la_base(D("10"), D("10"))

    def test_no_amount_is_refused_by_the_database(self):
        self.assert_refuse_par_la_base(None, None)

    def test_a_zero_or_negative_amount_is_refused_by_the_database(self):
        for valeur in (D("0"), D("-5")):
            with self.subTest(valeur=valeur):
                self.assert_refuse_par_la_base(valeur, None)
                self.assert_refuse_par_la_base(None, valeur)

    def test_the_smallest_and_largest_amounts_are_accepted(self):
        self.assertEqual(self.creer_une_operation(D("0.01")).debit, D("0.01"))
        self.assertEqual(self.creer_une_operation(D("9999999999.99")).debit, D("9999999999.99"))

    def test_an_update_to_an_inconsistent_state_is_refused_too(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            OPERATION_DIVERSE.objects.filter(pk=self.modele.pk).update(credit=D("5"))

    def test_the_stored_value_is_a_decimal_with_two_decimals(self):
        enregistre = OPERATION_DIVERSE.objects.get(pk=self.creer_une_operation(D("1250.5")).pk)
        self.assertIsInstance(enregistre.debit, decimal.Decimal)
        self.assertEqual(str(enregistre.debit), "1250.50")


class MigrationTests(TransactionTestCase):
    """Sur des données réelles de l'ancien schéma : conversion sans altération, refus net en cas de valeur illisible, retour arrière."""

    def _fixture_teardown(self):
        # Le nettoyage d'un TransactionTestCase vide toutes les tables, y compris le journal d'audit (ajout seul sous PostgreSQL).
        pass

    def tearDown(self):
        # Supprimer d'abord les lignes du test DANS LE SCHÉMA où se trouve la base : des valeurs illisibles laissées par un test
        # empêcheraient la migration vers l'avant (c'est précisément son rôle).
        executor = MigrationExecutor(connection)
        migre = ("md_cptable", "0008_montants_decimaux") in executor.loader.applied_migrations
        etat = executor.loader.project_state(executor.loader.graph.leaf_nodes() if migre else AVANT)
        etat.apps.get_model("auth", "User").objects.filter(username=NOM_ANCIEN).delete()   # emporte les opérations en cascade
        executor.migrate(executor.loader.graph.leaf_nodes())

    def ancien_schema(self):
        executor = MigrationExecutor(connection)
        executor.migrate(AVANT)
        return executor.loader.project_state(AVANT).apps

    def semer(self, anciennes_apps, lignes):
        utilisateur = anciennes_apps.get_model("auth", "User").objects.create(username=NOM_ANCIEN, password="!")  # noqa: S106 - marqueur Django
        modele = anciennes_apps.get_model("md_cptable", "OPERATION_DIVERSE")
        premiere = make_old(anciennes_apps, modele, utilisateur, debit=lignes[0][0], credit=lignes[0][1],
                            date_op=datetime.date(2026, 1, 1))
        autres = [modele.objects.create(user=utilisateur, compte_cptable=premiere.compte_cptable, proprio=premiere.proprio,
                                        libelle=f"OD {rang}", debit=debit, credit=credit, date_op=datetime.date(2026, 1, 1)).pk
                  for rang, (debit, credit) in enumerate(lignes[1:], start=2)]
        return [premiere.pk, *autres]

    def migrer(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        return executor.loader.project_state(executor.loader.graph.leaf_nodes()).apps

    def type_de_colonne(self, colonne):
        with connection.cursor() as curseur:
            description = connection.introspection.get_table_description(curseur, OPERATION_DIVERSE._meta.db_table)
        return next(c for c in description if c.name == colonne)

    def test_existing_values_become_the_same_decimals_with_the_same_identifiers(self):
        lignes = [("1250.50", None), ("150", None), (None, "75.5"), ("1 250,5", ""), ("", "10"), ("0.01", None)]
        identifiants = self.semer(self.ancien_schema(), lignes)
        nouvelles = self.migrer()
        lues = {o.pk: (o.debit, o.credit) for o in nouvelles.get_model("md_cptable", "OPERATION_DIVERSE").objects.all()}
        self.assertEqual(list(lues), identifiants)
        self.assertEqual([lues[i] for i in identifiants],
                         [(D("1250.50"), None), (D("150.00"), None), (None, D("75.50")), (D("1250.50"), None),
                          (None, D("10.00")), (D("0.01"), None)])

    def test_the_migration_refuses_an_unreadable_value_and_changes_nothing(self):
        identifiants = self.semer(self.ancien_schema(), [("150", None), (TEXTE_A_NE_JAMAIS_AFFICHER, None)])
        with self.assertRaises(RuntimeError) as contexte:
            self.migrer()
        message = str(contexte.exception)
        self.assertIn(str(identifiants[1]), message)
        self.assertIn("illisible", message)
        self.assertNotIn(TEXTE_A_NE_JAMAIS_AFFICHER, message)
        executor = MigrationExecutor(connection)
        self.assertIn(("md_cptable", "0007_protection_ecritures"), executor.loader.applied_migrations)
        self.assertNotIn(("md_cptable", "0008_montants_decimaux"), executor.loader.applied_migrations)
        brut = OPERATION_DIVERSE.objects.model._meta.db_table
        with connection.cursor() as curseur:
            curseur.execute(f"SELECT debit FROM {brut} ORDER BY id")   # noqa: S608 - nom de table issu du modèle, pas d'une saisie
            self.assertEqual([ligne[0] for ligne in curseur.fetchall()], ["150", TEXTE_A_NE_JAMAIS_AFFICHER])

    def test_the_migration_refuses_two_amounts_and_no_amount(self):
        identifiants = self.semer(self.ancien_schema(), [("5", "6"), (None, None), ("7", None)])
        with self.assertRaises(RuntimeError) as contexte:
            self.migrer()
        message = str(contexte.exception)
        self.assertIn(str(identifiants[0]), message)
        self.assertIn(str(identifiants[1]), message)
        self.assertNotIn(str(identifiants[2]) + ":", message)

    def test_the_check_command_reports_counts_and_identifiers_but_never_values(self):
        identifiants = self.semer(self.ancien_schema(), [("150", None), (TEXTE_A_NE_JAMAIS_AFFICHER, None), ("5", "6")])
        sortie = StringIO()
        with self.assertRaises(CommandError) as contexte:
            call_command("controler_montants_operations", stdout=sortie)
        texte = sortie.getvalue() + str(contexte.exception)
        self.assertIn("3 opération", texte)
        self.assertIn(str(identifiants[1]), texte)
        self.assertIn(str(identifiants[2]), texte)
        self.assertNotIn(TEXTE_A_NE_JAMAIS_AFFICHER, texte)
        self.assertEqual(OPERATION_DIVERSE.objects.model._meta.db_table, "md_cptable_operation_diverse")

    def test_the_check_command_says_all_is_well_on_clean_data_and_writes_nothing(self):
        self.semer(self.ancien_schema(), [("150", None), (None, "75.50")])
        sortie = StringIO()
        call_command("controler_montants_operations", stdout=sortie)
        self.assertIn("aucune anomalie", sortie.getvalue().lower())
        with connection.cursor() as curseur:
            curseur.execute("SELECT debit, credit FROM md_cptable_operation_diverse ORDER BY id")
            self.assertEqual(curseur.fetchall(), [("150", None), (None, "75.50")])

    def test_rolling_back_gives_the_same_values_as_text(self):
        self.semer(self.ancien_schema(), [("1250.50", None), (None, "75.5")])
        self.migrer()
        executor = MigrationExecutor(connection)
        executor.migrate(AVANT)
        with connection.cursor() as curseur:
            curseur.execute("SELECT debit, credit FROM md_cptable_operation_diverse ORDER BY id")
            lignes = curseur.fetchall()
        valeurs = [tuple(None if v is None else D(str(v)) for v in ligne) for ligne in lignes]
        self.assertEqual(valeurs, [(D("1250.50"), None), (None, D("75.50"))])

    def test_the_constraint_disappears_with_the_rollback(self):
        self.ancien_schema()
        self.migrer()
        MigrationExecutor(connection).migrate(AVANT)
        nouvelles = MigrationExecutor(connection).loader.project_state(AVANT).apps
        utilisateur = nouvelles.get_model("auth", "User").objects.create(username=NOM_ANCIEN, password="!")  # noqa: S106 - marqueur Django
        modele = nouvelles.get_model("md_cptable", "OPERATION_DIVERSE")
        make_old(nouvelles, modele, utilisateur, debit="1", credit="2", date_op=datetime.date(2026, 1, 1))   # deux montants : permis avant D1
        self.assertEqual(modele.objects.count(), 1)


class CommandeEnPanneTests(TestCase):
    """Si la base est illisible, la commande échoue proprement : message clair, rien de modifié, aucun détail interne affiché."""

    DETAIL_INTERNE = "detail-interne-de-la-base"
    CIBLE = "md_cptable.management.commands.controler_montants_operations.connection"

    def lancer_en_panne(self):
        with mock.patch(self.CIBLE) as connexion:
            connexion.ops.quote_name.side_effect = lambda nom: nom
            connexion.cursor.side_effect = DatabaseError(self.DETAIL_INTERNE)
            return call_command("controler_montants_operations", stdout=StringIO())

    def test_a_database_error_becomes_a_clear_command_error_without_the_internal_detail(self):
        with self.assertRaises(CommandError) as contexte:
            self.lancer_en_panne()
        self.assertIn("rien n'a été modifié", str(contexte.exception))
        self.assertNotIn(self.DETAIL_INTERNE, str(contexte.exception))

    def test_the_failure_is_logged_with_its_type_but_not_its_detail(self):
        with self.assertLogs("md_cptable.management.commands.controler_montants_operations", level="ERROR") as journal:
            with self.assertRaises(CommandError):
                self.lancer_en_panne()
        texte = "\n".join(journal.output)
        self.assertIn("DatabaseError", texte)
        self.assertNotIn(self.DETAIL_INTERNE, texte)
