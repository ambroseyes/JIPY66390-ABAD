"""FIN-02 / FIN-03 : les migrations de contraintes ≥ 0 refusent, AVANT toute modification, des données négatives existantes — avec un message clair.

Le contrôle ne corrige rien (décision métier) et n'affiche aucune valeur personnelle : seulement la table et le nombre de lignes.
Requête de vérification à lancer avant déploiement : voir `XXL-Lockimmo_Security/18_FINANCIAL_SECURITY.md`.
"""
import decimal

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from tests.factories import make_old
from tests.support_nettoyage import supprimer_brut

D = decimal.Decimal
MARQUEUR = "migration-negatifs"


class RefusAvantContrainteTests(TransactionTestCase):
    def _fixture_teardown(self):
        pass      # le nettoyage habituel vide le journal d'audit, protégé en ajout seul sous PostgreSQL

    def _vers(self, cible):
        executor = MigrationExecutor(connection)
        executor.migrate(cible)
        return executor.loader.project_state(cible).apps

    def _feuilles(self):
        return MigrationExecutor(connection).loader.graph.leaf_nodes()

    def tearDown(self):
        ancien = self._vers([("md_locative", "0018_index_echeances_impayees"), ("accounts", "0007_siret_texte")])
        for etiquette, champs in (("md_locative.FICHE_CONTRAT_BAIL_locat", ("charges_mensuelles", "depot_garantie")), ("accounts.Module", ("prix",))):
            modele = ancien.get_model(*etiquette.split("."))
            for champ in champs:
                supprimer_brut(modele.objects.filter(**{f"{champ}__lt": 0}))      # lignes de ce test uniquement
        self._vers(self._feuilles())
        User.objects.filter(username=MARQUEUR).delete()

    def _refus(self):
        with self.assertRaises(Exception) as contexte:
            self._vers(self._feuilles())
        return str(contexte.exception)

    def test_negative_module_prices_stop_the_migration_with_a_clear_message_and_change_nothing(self):
        ancien = self._vers([("accounts", "0007_siret_texte")])
        module = ancien.get_model("accounts", "Module")
        module.objects.create(name_module=f"{MARQUEUR}-1", slug=f"{MARQUEUR}-1", prix=D("-5.00"))
        message = self._refus()
        for attendu in ("accounts_module", "1 ligne", "Aucune donnée n'a été modifiée"):
            self.assertIn(attendu, message)
        self.assertNotIn("-5", message)       # aucune valeur
        self.assertEqual(self._vers([("accounts", "0007_siret_texte")]).get_model("accounts", "Module").objects.get(slug=f"{MARQUEUR}-1").prix, D("-5.00"))

    def test_negative_charges_or_deposits_stop_the_migration_with_a_clear_message(self):
        ancien = self._vers([("md_locative", "0018_index_echeances_impayees")])
        utilisateur = User.objects.create(username=MARQUEUR, password="!")  # noqa: S106 - marqueur Django, pas un secret
        bail = ancien.get_model("md_locative", "FICHE_CONTRAT_BAIL_locat")
        make_old(ancien, bail, utilisateur, designation=f"{MARQUEUR}-a", charges_mensuelles=D("-1.00"))
        make_old(ancien, bail, utilisateur, designation=f"{MARQUEUR}-b", depot_garantie=D("-2.00"))
        message = self._refus()
        for attendu in ("md_locative_fiche_contrat_bail_locat", "2 ligne", "Aucune donnée n'a été modifiée"):
            self.assertIn(attendu, message)
        self.assertNotIn("-1.00", message)
        self.assertNotIn("-2.00", message)

    def test_clean_data_migrates_without_error(self):
        self._vers([("accounts", "0007_siret_texte"), ("md_locative", "0018_index_echeances_impayees")])
        self._vers(self._feuilles())
