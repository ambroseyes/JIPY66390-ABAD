"""RLS (SEC-04) : contexte transactionnel, registre, réglage coupé par défaut, absence d'effet sous SQLite. Tourne sous SQLite ET PostgreSQL."""
import re
import unittest
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.db import connection, transaction
from django.test import (
    RequestFactory,
    SimpleTestCase,
    TestCase,
    TransactionTestCase,
    override_settings,
)

from core.models import Organisation
from isolation_rls import contexte, registre
from isolation_rls.middleware import ContexteRLSMiddleware

PAQUETAGE = Path(__file__).resolve().parent.parent / "isolation_rls"
POSTGRESQL = connection.vendor == "postgresql"


class ReglageParDefautTests(SimpleTestCase):
    def test_rls_is_off_unless_explicitly_enabled(self):
        self.assertIs(settings.RLS_ENABLED, False)

    def test_the_middleware_is_installed_after_the_active_agency_is_known(self):
        ordre = settings.MIDDLEWARE
        self.assertLess(ordre.index("core.middleware.AgenceActiveMiddleware"), ordre.index("isolation_rls.middleware.ContexteRLSMiddleware"))

    def test_disabled_middleware_does_not_open_a_transaction(self):
        vu = {}

        def reponse(request):
            vu["atomique"] = connection.in_atomic_block
            from django.http import HttpResponse
            return HttpResponse("ok")
        requete = RequestFactory().get("/")
        self.assertFalse(connection.in_atomic_block)
        with override_settings(RLS_ENABLED=False):
            ContexteRLSMiddleware(reponse)(requete)
        self.assertFalse(vu["atomique"], "RLS coupé : le comportement de la requête est inchangé")


class RegistreTests(TestCase):
    def _agence_des_modeles(self):
        trouves = {}
        for modele in apps.get_models():
            champs = [f for f in modele._meta.concrete_fields if f.is_relation and f.related_model is Organisation]
            if champs:
                trouves[modele._meta.db_table] = (champs[0].null, any(f.column == "user_id" for f in modele._meta.concrete_fields))
        return trouves

    def test_every_table_with_an_agency_column_has_a_decision(self):
        decidees = {e.table for e in registre.TOUTES} | set(registre.NON_COUVERTES)
        sans_decision = sorted(set(self._agence_des_modeles()) - decidees)
        self.assertEqual(sans_decision, [], "table(s) avec une colonne d'agence sans décision RLS (registre.py)")

    def test_no_table_is_both_protected_and_excluded_and_every_name_exists(self):
        modeles = self._agence_des_modeles()
        protegees = {e.table for e in registre.TOUTES}
        self.assertEqual(protegees & set(registre.NON_COUVERTES), set())
        self.assertEqual(sorted((protegees | set(registre.NON_COUVERTES)) - set(modeles) - {"core_acceptationjuridique"}), [])

    def test_the_policy_shape_matches_the_column(self):
        modeles = self._agence_des_modeles()
        for entree in registre.TOUTES:
            nullable, a_auteur = modeles[entree.table]
            if entree.forme == registre.AGENCE:
                self.assertFalse(nullable, f"{entree.table} : colonne nullable, la forme AGENCE masquerait les fiches sans agence")
            else:
                self.assertTrue(nullable and a_auteur, f"{entree.table} : AGENCE_OU_AUTEUR exige agence nullable ET colonne user_id")

    def test_candidates_carry_their_reason_and_lot_1_is_not_a_candidate(self):
        self.assertTrue(all(e.raison_hors_lot for e in registre.CANDIDATES))
        self.assertTrue(all(not e.raison_hors_lot for e in registre.LOT_1))
        self.assertEqual({e.table for e in registre.LOT_1} & {e.table for e in registre.CANDIDATES}, set())


class GardesDuPaquetageTests(SimpleTestCase):
    def test_no_session_level_context_anywhere(self):
        """Un contexte de SESSION fuirait entre deux requêtes d'une connexion réutilisée : seul `set_config(..., true)` est admis."""
        for fichier in PAQUETAGE.rglob("*.py"):
            texte = fichier.read_text(encoding="utf-8")
            for appel in re.findall(r"set_config\([^)]*\)", texte):
                self.assertTrue(appel.rstrip(")").endswith("true"), f"{fichier.name} : {appel}")
            self.assertIsNone(re.search(r"(?i)\bSET\s+(?!LOCAL\b)(?:SESSION\s+)?(?:app\.|ROLE\b|row_security)", texte), f"{fichier.name} : SET de session")

    def test_the_package_never_grants_bypass_or_superuser(self):
        for fichier in PAQUETAGE.rglob("*.py"):
            texte = fichier.read_text(encoding="utf-8").upper()
            self.assertNotIn("BYPASSRLS", texte.replace("NOBYPASSRLS", ""), fichier.name)
            self.assertNotIn("SUPERUSER", texte, fichier.name)


@unittest.skipIf(POSTGRESQL, "comportement propre aux moteurs sans RLS")
class SansPostgreSQLTests(TestCase):
    def test_context_helpers_do_nothing(self):
        contexte.poser(1, 2, True)
        with contexte.contexte_agence(1), contexte.contexte_technique():
            pass

    def test_the_migration_and_the_command_are_clean_no_ops(self):
        from io import StringIO

        from django.core.management import call_command
        sortie = StringIO()
        call_command("rls", "statut", stdout=sortie)
        self.assertIn("rien à faire", sortie.getvalue())


@unittest.skipUnless(POSTGRESQL, "le contexte transactionnel n'existe que sous PostgreSQL")
class ContexteTransactionnelTests(TransactionTestCase):
    def _fixture_teardown(self):
        pass

    def test_context_outside_a_transaction_is_refused(self):
        with self.assertRaises(contexte.ContexteRLSError):
            contexte.poser(1, 2)

    def test_invalid_values_are_refused(self):
        with transaction.atomic():
            for mauvais in (True, -1, "1", 1.5):
                with self.assertRaises(contexte.ContexteRLSError):
                    contexte.poser(mauvais)

    def test_context_does_not_survive_the_transaction_on_the_same_connection(self):
        with transaction.atomic():
            contexte.poser(41, 42)
            self.assertEqual(contexte.lire()["organisation"], "41")
        self.assertEqual(contexte.lire(), {"organisation": "", "utilisateur": "", "technique": ""})
        with self.assertRaises(RuntimeError), transaction.atomic():
            contexte.poser(43, 44, True)
            raise RuntimeError("échec")
        self.assertEqual(contexte.lire(), {"organisation": "", "utilisateur": "", "technique": ""})

    def test_nested_contexts_restore_the_previous_one(self):
        with contexte.contexte_agence(1, 10):
            with contexte.contexte_agence(2, 20):
                self.assertEqual(contexte.lire()["organisation"], "2")
                with contexte.contexte_technique():
                    self.assertEqual(contexte.lire()["technique"], "on")
                self.assertEqual(contexte.lire()["technique"], "")
            self.assertEqual((contexte.lire()["organisation"], contexte.lire()["utilisateur"]), ("1", "10"))
        self.assertEqual(contexte.lire()["organisation"], "")

    def test_a_failing_inner_block_restores_the_outer_context(self):
        with contexte.contexte_agence(1):
            with self.assertRaises(ValueError), contexte.contexte_agence(2):
                raise ValueError("x")
            self.assertEqual(contexte.lire()["organisation"], "1")

    @override_settings(RLS_ENABLED=True)
    def test_enabled_middleware_wraps_the_request_in_a_transaction_and_leaves_no_context(self):
        from django.contrib.auth.models import AnonymousUser
        from django.http import HttpResponse
        vu = {}

        def reponse(request):
            vu["atomique"], vu["contexte"] = connection.in_atomic_block, contexte.lire()
            return HttpResponse("ok")
        requete = RequestFactory().get("/")
        requete.user = AnonymousUser()
        ContexteRLSMiddleware(reponse)(requete)
        self.assertTrue(vu["atomique"])
        self.assertEqual(vu["contexte"]["organisation"], "", "anonyme : contexte vide, donc aucune ligne protégée")
        self.assertEqual(contexte.lire(), {"organisation": "", "utilisateur": "", "technique": ""})

    @override_settings(RLS_ENABLED=True)
    def test_a_5xx_response_rolls_the_request_transaction_back(self):
        from django.contrib.auth.models import AnonymousUser
        from django.http import HttpResponse

        from core.models import Organisation
        nom = "rls-annule-5xx"

        def reponse(request):
            Organisation.objects.create(nom=nom)
            return HttpResponse("panne", status=500)
        requete = RequestFactory().get("/")
        requete.user = AnonymousUser()
        ContexteRLSMiddleware(reponse)(requete)
        self.assertFalse(Organisation.objects.filter(nom=nom).exists())
