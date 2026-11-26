"""D2 : taux (prêt, mandat), honoraires du mandat et montant d'un ordre de service deviennent des décimaux, bornés par la BASE.

Avant : `taux_interet`, `taux_ht`, `taux_tva`, `honoraire_ht_*` en texte libre (« 12%, 1.123%, etc… »), `montant_os` en entier (sans centimes).
Maintenant : taux = décimal de 0 à 100 (3 décimales), honoraires et montant = décimal positif ou nul (2 décimales), avec contraintes en base.
Les migrations convertissent sans altérer et REFUSENT de s'appliquer s'il reste une valeur illisible, hors bornes, négative ou absente
(rien n'est effacé ni deviné ; identifiants et motifs donnés, jamais les valeurs). Une commande en lecture seule contrôle une base avant de migrer.

Hypothèses métier (à confirmer) : un taux est un pourcentage ; un honoraire et un montant d'ordre de service sont des montants en euros.
Données entièrement fictives.
"""
import decimal
import itertools
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError, RestrictedError
from django.db.utils import IntegrityError
from django.test import SimpleTestCase, TestCase, TransactionTestCase

from core.lecture_valeurs import (MOTIF_ABSENTE, MOTIF_HORS_BORNES, MOTIF_ILLISIBLE, MOTIF_NEGATIF, Colonne, analyser, lire_montant_positif_ou_nul,
                                  lire_taux, resume_des_anomalies)
from md_finance.forms import PretImmoForm
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_reg.forms import AutreInfosForm
from md_reg.models import FICHE_AUTRE_INFOS
from md_travaux.models import FICHE_ORDRE_SERVICE
from tests.factories import make, make_old

D = decimal.Decimal
VALEUR_A_NE_JAMAIS_AFFICHER = "texte-confidentiel-saisi-au-mauvais-endroit"
PREFIXE_ANCIEN = "avant-d2-"
APPLICATIONS_SEMEES = ("md_finance", "md_reg", "md_travaux", "md_locative", "md_cptable")


class NettoyageDesDonneesAnciennes:
    """Un TransactionTestCase ne nettoie pas : on supprime NOUS-MÊMES ce qu'on a créé, y compris les lignes sans propriétaire
    (types, biens…) que la suppression du compte n'emporte pas. Sans cela, elles polluent les tests suivants."""

    def memoriser_l_existant(self, anciennes_apps):
        self._existant = {m._meta.label: set(m.objects.values_list("pk", flat=True)) for m in self._sans_proprietaire(anciennes_apps)}

    @staticmethod
    def _sans_proprietaire(anciennes_apps):
        return [m for m in anciennes_apps.get_models()
                if m._meta.app_label in APPLICATIONS_SEMEES and not any(f.name == "user" for f in m._meta.concrete_fields)]

    def supprimer_ce_que_le_test_a_cree(self, anciennes_apps):
        anciennes_apps.get_model("auth", "User").objects.filter(username__startswith=PREFIXE_ANCIEN).delete()
        if getattr(self, "_existant", None) is None:
            return
        for _ in range(8):   # plusieurs passes : un parent ne se supprime qu'une fois ses enfants partis
            for modele in self._sans_proprietaire(anciennes_apps):
                nouveaux = set(modele.objects.values_list("pk", flat=True)) - self._existant.get(modele._meta.label, set())
                try:
                    modele.objects.filter(pk__in=nouveaux).delete()
                except (ProtectedError, RestrictedError):
                    continue


class LireTauxTests(SimpleTestCase):
    def test_accepted_spellings_give_the_same_decimal(self):
        for saisie, attendu in {"12%": D("12.000"), "12 %": D("12.000"), "1,123": D("1.123"), "1.123%": D("1.123"), "7,5": D("7.500"),
                                "0": D("0.000"), "100": D("100.000"), "100%": D("100.000"), "0,001": D("0.001"),
                                " 3 ": D("3.000"), "2 %": D("2.000")}.items():
            with self.subTest(saisie=saisie):
                self.assertEqual(lire_taux(saisie), attendu)

    def test_the_result_always_has_three_decimals(self):
        self.assertEqual(str(lire_taux("2")), "2.000")

    def test_empty_values_mean_no_rate(self):
        for vide in (None, "", "   ", "%"[:0]):
            with self.subTest(vide=vide):
                self.assertIsNone(lire_taux(vide))

    def test_numbers_already_decimal_are_accepted(self):
        self.assertEqual(lire_taux(D("2.5")), D("2.500"))
        self.assertEqual(lire_taux(3), D("3.000"))

    def test_unreadable_values_are_refused_with_the_reason_and_never_the_value(self):
        for illisible in ("abc", "1.2345", "12%%", "%", "12 ans", "1,2,3", "NaN", "Infinity", "1e2", "taux fixe 2%", "--1", "-1", "-0.5%"):
            with self.subTest(valeur=illisible):
                with self.assertRaises(ValueError) as contexte:
                    lire_taux(illisible)
                self.assertEqual(str(contexte.exception), MOTIF_ILLISIBLE)

    def test_a_rate_above_one_hundred_is_out_of_bounds_not_unreadable(self):
        for trop in ("100.001", "101", "250%", "1000"):
            with self.subTest(valeur=trop):
                with self.assertRaises(ValueError) as contexte:
                    lire_taux(trop)
                self.assertEqual(str(contexte.exception), MOTIF_HORS_BORNES)


class LireMontantPositifOuNulTests(SimpleTestCase):
    def test_accepted_spellings_give_the_same_decimal(self):
        for saisie, attendu in {"150": D("150.00"), "150,5": D("150.50"), "150.50 €": D("150.50"), "1 250 €": D("1250.00"),
                                "1 250,5 EUR": D("1250.50"), "0": D("0.00"), "12 euros": D("12.00"), "9999999999.99": D("9999999999.99")}.items():
            with self.subTest(saisie=saisie):
                self.assertEqual(lire_montant_positif_ou_nul(saisie), attendu)

    def test_zero_is_a_valid_fee(self):
        self.assertEqual(lire_montant_positif_ou_nul("0 €"), D("0.00"))

    def test_empty_values_mean_no_fee(self):
        for vide in (None, "", "  ", " "):
            with self.subTest(vide=vide):
                self.assertIsNone(lire_montant_positif_ou_nul(vide))

    def test_a_negative_amount_has_its_own_reason(self):
        for negatif in ("-5", "- 5 €", D("-1"), -3):
            with self.subTest(valeur=negatif):
                with self.assertRaises(ValueError) as contexte:
                    lire_montant_positif_ou_nul(negatif)
                self.assertEqual(str(contexte.exception), MOTIF_NEGATIF)

    def test_unreadable_values_are_refused_without_the_value(self):
        for illisible in ("abc", "1.234", "1" + "0" * 12, "10 %", "NaN", "1e3", "5 dollars"):
            with self.subTest(valeur=illisible):
                with self.assertRaises(ValueError) as contexte:
                    lire_montant_positif_ou_nul(illisible)
                self.assertEqual(str(contexte.exception), MOTIF_ILLISIBLE)


class AnalyserTests(SimpleTestCase):
    COLONNES = (Colonne("taux", lire_taux, obligatoire=True), Colonne("honoraire", lire_montant_positif_ou_nul))

    def test_a_clean_table_returns_the_converted_values(self):
        resultat = analyser([(1, "12%", "150 €"), (2, "0", None), (3, "2,5", "")], self.COLONNES)
        self.assertEqual(resultat.anomalies, [])
        self.assertEqual(resultat.total, 3)
        self.assertEqual(resultat.convertis, {1: {"taux": D("12.000"), "honoraire": D("150.00")},
                                              2: {"taux": D("0.000"), "honoraire": None},
                                              3: {"taux": D("2.500"), "honoraire": None}})

    def test_an_absent_required_value_is_an_anomaly_but_an_absent_optional_one_is_not(self):
        resultat = analyser([(1, None, None), (2, "", "5")], self.COLONNES)
        self.assertEqual([(a.identifiant, a.colonne, a.motif) for a in resultat.anomalies],
                         [(1, "taux", MOTIF_ABSENTE), (2, "taux", MOTIF_ABSENTE)])

    def test_each_anomaly_names_its_row_column_and_reason(self):
        resultat = analyser([(1, "abc", "5"), (2, "101", "-1"), (3, "3", "x")], self.COLONNES)
        self.assertEqual([(a.identifiant, a.colonne, a.motif) for a in resultat.anomalies],
                         [(1, "taux", MOTIF_ILLISIBLE), (2, "taux", MOTIF_HORS_BORNES), (2, "honoraire", MOTIF_NEGATIF),
                          (3, "honoraire", MOTIF_ILLISIBLE)])
        self.assertEqual(resultat.convertis, {})

    def test_a_row_is_converted_only_if_every_column_is_readable(self):
        resultat = analyser([(1, "3", "x"), (2, "4", "5")], self.COLONNES)
        self.assertEqual(list(resultat.convertis), [2])

    def test_the_analysis_and_the_summary_never_keep_the_original_text(self):
        resultat = analyser([(1, VALEUR_A_NE_JAMAIS_AFFICHER, None)], self.COLONNES)
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, repr(resultat))
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, resume_des_anomalies(resultat))

    def test_the_summary_counts_by_column_and_reason_and_lists_identifiers(self):
        texte = resume_des_anomalies(analyser([(7, "abc", None), (9, "zzz", None), (11, "101", None)], self.COLONNES))
        self.assertIn("3 ligne(s) examinée(s), 3 en anomalie", texte)
        self.assertIn(f"taux : {MOTIF_ILLISIBLE} : 2 (identifiants : 7, 9)", texte)
        self.assertIn(f"taux : {MOTIF_HORS_BORNES} : 1 (identifiants : 11)", texte)

    def test_an_empty_table_is_clean(self):
        resultat = analyser([], self.COLONNES)
        self.assertEqual((resultat.total, resultat.anomalies, resultat.convertis), (0, [], {}))


class ContraintesDeLaBaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def assert_refuse_par_la_base(self, modele, **valeurs):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make(modele, self.alice, **valeurs)

    def test_a_loan_rate_between_zero_and_one_hundred_is_accepted(self):
        for taux in (D("0"), D("0.001"), D("2.5"), D("100")):
            with self.subTest(taux=taux):
                self.assertEqual(make(FICHE_PRET_IMMOBILIER, self.alice, taux_interet=taux).taux_interet, taux)

    def test_a_loan_rate_outside_the_bounds_is_refused_by_the_database(self):
        for taux in (D("-0.001"), D("100.001"), D("500")):
            with self.subTest(taux=taux):
                self.assert_refuse_par_la_base(FICHE_PRET_IMMOBILIER, taux_interet=taux)

    def test_a_mandate_rate_or_fee_may_be_absent_but_not_out_of_bounds(self):
        info = make(FICHE_AUTRE_INFOS, self.alice, taux_ht=None, taux_tva=None, honoraire_ht_rech_locat=None, honoraire_ht_etat_lieu=None)
        self.assertIsNone(info.taux_ht)
        self.assert_refuse_par_la_base(FICHE_AUTRE_INFOS, taux_ht=D("101"))
        self.assert_refuse_par_la_base(FICHE_AUTRE_INFOS, taux_tva=D("-1"))
        self.assert_refuse_par_la_base(FICHE_AUTRE_INFOS, honoraire_ht_rech_locat=D("-0.01"))
        self.assert_refuse_par_la_base(FICHE_AUTRE_INFOS, honoraire_ht_etat_lieu=D("-5"))

    def test_a_zero_fee_is_accepted(self):
        info = make(FICHE_AUTRE_INFOS, self.alice, honoraire_ht_etat_lieu=D("0"), honoraire_ht_rech_locat=D("0"))
        self.assertEqual(info.honoraire_ht_etat_lieu, D("0.00"))

    def test_an_order_amount_keeps_its_cents_and_refuses_a_negative_value(self):
        self.assertEqual(make(FICHE_ORDRE_SERVICE, self.alice, montant_os=D("1500.55")).montant_os, D("1500.55"))
        self.assertEqual(make(FICHE_ORDRE_SERVICE, self.alice, montant_os=D("0")).montant_os, D("0.00"))
        self.assert_refuse_par_la_base(FICHE_ORDRE_SERVICE, montant_os=D("-1"))

    def test_the_stored_values_are_decimals_with_the_declared_scale(self):
        pret = FICHE_PRET_IMMOBILIER.objects.get(pk=make(FICHE_PRET_IMMOBILIER, self.alice, taux_interet=D("2.5")).pk)
        self.assertIsInstance(pret.taux_interet, decimal.Decimal)
        self.assertEqual(str(pret.taux_interet), "2.500")
        ordre = FICHE_ORDRE_SERVICE.objects.get(pk=make(FICHE_ORDRE_SERVICE, self.alice, montant_os=D("7")).pk)
        self.assertEqual(str(ordre.montant_os), "7.00")


class FormulairesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")

    def erreurs_du_pret(self, taux):
        formulaire = PretImmoForm(data={"taux_interet": taux}, user=self.alice)
        formulaire.is_valid()
        return formulaire.errors.get("taux_interet"), formulaire.cleaned_data.get("taux_interet")

    def test_the_loan_form_reads_the_rate_with_the_shared_rule(self):
        for saisie, attendu in {"2%": D("2.000"), "1,5": D("1.500"), " 3 % ": D("3.000"), "0": D("0.000")}.items():
            with self.subTest(saisie=saisie):
                erreurs, valeur = self.erreurs_du_pret(saisie)
                self.assertIsNone(erreurs)
                self.assertEqual(valeur, attendu)

    def test_the_loan_form_refuses_an_unreadable_or_out_of_bounds_or_empty_rate(self):
        for saisie in ("abc", "101", "-1", "1.2345", ""):
            with self.subTest(saisie=saisie):
                self.assertTrue(self.erreurs_du_pret(saisie)[0])

    def test_the_loan_form_error_never_repeats_the_input(self):
        erreurs, _ = self.erreurs_du_pret(VALEUR_A_NE_JAMAIS_AFFICHER)
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, " ".join(erreurs))

    def formulaire_du_mandat(self, **valeurs):
        formulaire = AutreInfosForm(data=valeurs)
        formulaire.is_valid()
        return formulaire

    def test_the_mandate_form_reads_rates_and_fees_and_keeps_them_optional(self):
        formulaire = self.formulaire_du_mandat(taux_ht="8", taux_tva="20 %", honoraire_ht_rech_locat="150 €", honoraire_ht_etat_lieu="")
        for champ in ("taux_ht", "taux_tva", "honoraire_ht_rech_locat", "honoraire_ht_etat_lieu"):
            self.assertNotIn(champ, formulaire.errors)
        self.assertEqual((formulaire.cleaned_data["taux_ht"], formulaire.cleaned_data["taux_tva"]), (D("8.000"), D("20.000")))
        self.assertEqual(formulaire.cleaned_data["honoraire_ht_rech_locat"], D("150.00"))
        self.assertIsNone(formulaire.cleaned_data["honoraire_ht_etat_lieu"])

    def test_the_mandate_form_refuses_bad_values_without_repeating_them(self):
        formulaire = self.formulaire_du_mandat(taux_ht="120", taux_tva="abc", honoraire_ht_rech_locat="-5",
                                               honoraire_ht_etat_lieu=VALEUR_A_NE_JAMAIS_AFFICHER)
        for champ in ("taux_ht", "taux_tva", "honoraire_ht_rech_locat", "honoraire_ht_etat_lieu"):
            self.assertIn(champ, formulaire.errors)
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, str(formulaire.errors))


class BaseDeMigration(NettoyageDesDonneesAnciennes, TransactionTestCase):
    """Sur des données réelles de l'ancien schéma : conversion sans altération, refus net, retour arrière."""

    app = modele = avant = apres = None
    colonnes = ()
    reutiliser_les_parents = False

    def _fixture_teardown(self):
        # Un TransactionTestCase vide toutes les tables, y compris le journal d'audit (ajout seul sous PostgreSQL) : ce test nettoie lui-même.
        pass

    def tearDown(self):
        executor = MigrationExecutor(connection)
        migre = self.apres in executor.loader.applied_migrations
        self.supprimer_ce_que_le_test_a_cree(executor.loader.project_state(executor.loader.graph.leaf_nodes() if migre else [self.avant]).apps)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def ancien_schema(self):
        executor = MigrationExecutor(connection)
        executor.migrate([self.avant])
        anciennes = executor.loader.project_state([self.avant]).apps
        self.memoriser_l_existant(anciennes)
        return anciennes

    def semer(self, anciennes_apps, lignes):
        """Une ligne par jeu de valeurs ; un compte distinct par ligne (les parents ont des noms uniques par compte)."""
        modele = anciennes_apps.get_model(self.app, self.modele)
        utilisateurs = anciennes_apps.get_model("auth", "User")
        compteur = itertools.count(1)
        identifiants = []
        for valeurs in lignes:
            if self.reutiliser_les_parents and identifiants:
                # Des parents à unicité GLOBALE (D4) ne peuvent pas être fabriqués deux fois : on réutilise ceux de la première ligne.
                premiere = modele.objects.get(pk=identifiants[0])
                champs = {f.attname: getattr(premiere, f.attname) for f in modele._meta.concrete_fields if not f.primary_key}
                identifiants.append(modele.objects.create(**{**champs, **valeurs}).pk)
                continue
            utilisateur = utilisateurs.objects.create(username=f"{PREFIXE_ANCIEN}{self.app}-{next(compteur)}", password="!")  # noqa: S106 - marqueur Django
            identifiants.append(make_old(anciennes_apps, modele, utilisateur, **valeurs).pk)
        return identifiants

    def migrer(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        return executor.loader.project_state(executor.loader.graph.leaf_nodes()).apps

    def modele_courant(self, apps_):
        return apps_.get_model(self.app, self.modele)

    def lire_les_colonnes_brutes(self):
        table = connection.ops.quote_name(self.modele_courant(MigrationExecutor(connection).loader.project_state([self.avant]).apps)._meta.db_table)
        with connection.cursor() as curseur:
            curseur.execute(f"SELECT id, {', '.join(self.colonnes)} FROM {table} ORDER BY id")   # noqa: S608 - noms issus du modèle
            return curseur.fetchall()

    def migrer_et_attendre_le_refus(self, lignes):
        identifiants = self.semer(self.ancien_schema(), lignes)
        with self.assertRaises(RuntimeError) as contexte:
            self.migrer()
        executor = MigrationExecutor(connection)
        self.assertNotIn(self.apres, executor.loader.applied_migrations)
        return identifiants, str(contexte.exception)

    def valeurs_apres_migration(self, lignes):
        identifiants = self.semer(self.ancien_schema(), lignes)
        nouveaux = self.modele_courant(self.migrer()).objects.in_bulk(identifiants)
        return [tuple(getattr(nouveaux[i], c) for c in self.colonnes) for i in identifiants]

    def valeurs_apres_retour_arriere(self, lignes):
        self.semer(self.ancien_schema(), lignes)
        self.migrer()
        MigrationExecutor(connection).migrate([self.avant])
        return [tuple(None if v is None else D(str(v)) for v in ligne[1:]) for ligne in self.lire_les_colonnes_brutes()]


class PretMigrationTests(BaseDeMigration):
    app, modele, colonnes = "md_finance", "FICHE_PRET_IMMOBILIER", ("taux_interet",)
    avant = ("md_finance", "0005_montants_decimaux_bornes")
    apres = ("md_finance", "0006_taux_decimal")

    def test_existing_rates_become_the_same_decimals(self):
        lues = self.valeurs_apres_migration([{"taux_interet": t} for t in ("12%", "1,123", "2.5 %", "0", "100", " 3 ", "1.123%")])
        self.assertEqual(lues, [(D(v),) for v in ("12", "1.123", "2.5", "0", "100", "3", "1.123")])

    def test_the_migration_refuses_unreadable_out_of_bounds_negative_and_empty_rates(self):
        identifiants, message = self.migrer_et_attendre_le_refus([{"taux_interet": "2%"}, {"taux_interet": VALEUR_A_NE_JAMAIS_AFFICHER},
                                            {"taux_interet": "101"}, {"taux_interet": "-1"}, {"taux_interet": ""}])
        for identifiant_refuse in identifiants[1:]:
            self.assertIn(str(identifiant_refuse), message)
        self.assertIn("5 ligne(s) examinée(s), 4 en anomalie", message)
        self.assertIn(MOTIF_ILLISIBLE, message)
        self.assertIn(MOTIF_HORS_BORNES, message)
        self.assertIn(MOTIF_ABSENTE, message)
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, message)

    def test_a_refused_migration_changes_nothing(self):
        self.migrer_et_attendre_le_refus([{"taux_interet": "2%"}, {"taux_interet": "abc"}])
        self.assertEqual([ligne[1] for ligne in self.lire_les_colonnes_brutes()], ["2%", "abc"])

    def test_rolling_back_gives_the_same_values_as_text(self):
        self.assertEqual(self.valeurs_apres_retour_arriere([{"taux_interet": "12%"}, {"taux_interet": "2,5"}]), [(D("12"),), (D("2.5"),)])


class MandatMigrationTests(BaseDeMigration):
    app, modele = "md_reg", "FICHE_AUTRE_INFOS"
    colonnes = ("taux_ht", "taux_tva", "honoraire_ht_rech_locat", "honoraire_ht_etat_lieu")
    avant = ("md_reg", "0004_numero_unique_par_compte")
    apres = ("md_reg", "0005_taux_honoraires_decimaux")

    def test_existing_rates_and_fees_become_decimals_and_blanks_become_null(self):
        lues = self.valeurs_apres_migration([
            {"taux_ht": "8", "taux_tva": "20 %", "honoraire_ht_rech_locat": "150 €", "honoraire_ht_etat_lieu": "0"},
            {"taux_ht": None, "taux_tva": "", "honoraire_ht_rech_locat": "", "honoraire_ht_etat_lieu": None},
            {"taux_ht": "7,5", "taux_tva": "5.5%", "honoraire_ht_rech_locat": "1 250,5", "honoraire_ht_etat_lieu": "75.00 EUR"}])
        self.assertEqual(lues, [(D("8"), D("20"), D("150"), D("0")), (None, None, None, None), (D("7.5"), D("5.5"), D("1250.50"), D("75"))])

    def test_the_migration_refuses_a_bad_value_in_any_of_the_four_columns(self):
        for colonne, mauvaise in (("taux_ht", "120"), ("taux_tva", "abc"), ("honoraire_ht_rech_locat", "-5"),
                                  ("honoraire_ht_etat_lieu", VALEUR_A_NE_JAMAIS_AFFICHER)):
            with self.subTest(colonne=colonne):
                identifiants, message = self.migrer_et_attendre_le_refus([{colonne: mauvaise}])
                self.assertIn(str(identifiants[0]), message)
                self.assertIn(colonne, message)
                self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, message)
                self.tearDown()

    def test_rolling_back_gives_the_same_values_as_text(self):
        retour = self.valeurs_apres_retour_arriere([{"taux_ht": "8", "taux_tva": "20", "honoraire_ht_rech_locat": "150", "honoraire_ht_etat_lieu": None}])
        self.assertEqual(retour, [(D("8"), D("20"), D("150"), None)])


class OrdreServiceMigrationTests(BaseDeMigration):
    app, modele, colonnes = "md_travaux", "FICHE_ORDRE_SERVICE", ("montant_os",)
    avant = ("md_travaux", "0005_fautes_de_frappe_et_incident_independant")
    apres = ("md_travaux", "0006_montant_os_decimal")
    reutiliser_les_parents = True

    def test_existing_integer_amounts_become_the_same_decimals(self):
        self.assertEqual(self.valeurs_apres_migration([{"montant_os": 1500}, {"montant_os": 0, "email_destinataire": "os2@x.fr"},
                                         {"montant_os": 2147483647, "email_destinataire": "os3@x.fr"}]),
                         [(D("1500.00"),), (D("0.00"),), (D("2147483647.00"),)])

    def test_the_migration_refuses_a_negative_amount_and_changes_nothing(self):
        identifiants, message = self.migrer_et_attendre_le_refus([{"montant_os": 100}, {"montant_os": -5, "email_destinataire": "os2@x.fr"}])
        self.assertIn(str(identifiants[1]), message)
        self.assertIn(MOTIF_NEGATIF, message)
        self.assertEqual([ligne[1] for ligne in self.lire_les_colonnes_brutes()], [100, -5])

    def test_rolling_back_gives_the_same_values(self):
        self.assertEqual(self.valeurs_apres_retour_arriere([{"montant_os": 1500}]), [(D("1500"),)])


class CommandeDeControleTests(NettoyageDesDonneesAnciennes, TransactionTestCase):
    """`controler_valeurs_financieres` : lecture seule, identifiants et motifs, jamais les valeurs."""

    anciens = [("md_finance", "0005_montants_decimaux_bornes"), ("md_reg", "0004_numero_unique_par_compte"),
               ("md_travaux", "0005_fautes_de_frappe_et_incident_independant")]
    apres = [("md_finance", "0006_taux_decimal"), ("md_reg", "0005_taux_honoraires_decimaux"), ("md_travaux", "0006_montant_os_decimal")]

    def _fixture_teardown(self):
        pass

    def tearDown(self):
        executor = MigrationExecutor(connection)
        migre = all(n in executor.loader.applied_migrations for n in self.apres)
        self.supprimer_ce_que_le_test_a_cree(executor.loader.project_state(executor.loader.graph.leaf_nodes() if migre else self.anciens).apps)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def ancien_schema(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.anciens)
        anciennes = executor.loader.project_state(self.anciens).apps
        self.memoriser_l_existant(anciennes)
        return anciennes

    def semer(self, anciennes_apps, app, modele, **valeurs):
        utilisateur = anciennes_apps.get_model("auth", "User").objects.create(username=f"{PREFIXE_ANCIEN}cmd-{app}", password="!")  # noqa: S106 - marqueur Django
        return make_old(anciennes_apps, anciennes_apps.get_model(app, modele), utilisateur, **valeurs).pk

    def test_it_reports_each_table_column_and_reason_with_identifiers_but_never_values(self):
        anciennes = self.ancien_schema()
        pret = self.semer(anciennes, "md_finance", "FICHE_PRET_IMMOBILIER", taux_interet=VALEUR_A_NE_JAMAIS_AFFICHER)
        mandat = self.semer(anciennes, "md_reg", "FICHE_AUTRE_INFOS", honoraire_ht_rech_locat="-5")
        ordre = self.semer(anciennes, "md_travaux", "FICHE_ORDRE_SERVICE", montant_os=-9)
        sortie = StringIO()
        with self.assertRaises(CommandError):
            call_command("controler_valeurs_financieres", stdout=sortie)
        texte = sortie.getvalue()
        for attendu in ("taux_interet", "honoraire_ht_rech_locat", "montant_os", MOTIF_ILLISIBLE, MOTIF_NEGATIF, str(pret), str(mandat), str(ordre)):
            self.assertIn(attendu, texte)
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, texte)

    def test_it_says_all_is_well_on_clean_data_and_writes_nothing(self):
        anciennes = self.ancien_schema()
        self.semer(anciennes, "md_finance", "FICHE_PRET_IMMOBILIER", taux_interet="2%")
        sortie = StringIO()
        call_command("controler_valeurs_financieres", stdout=sortie)
        self.assertIn("aucune anomalie", sortie.getvalue().lower())
        with connection.cursor() as curseur:
            curseur.execute("SELECT taux_interet FROM md_finance_fiche_pret_immobilier")
            self.assertEqual(curseur.fetchall(), [("2%",)])


class CommandeEnPanneTests(TestCase):
    """Si la base est illisible, la commande échoue proprement : message clair, rien de modifié, aucun détail interne affiché."""

    DETAIL_INTERNE = "detail-interne-de-la-base"
    CIBLE = "core.management.commands.controler_valeurs_financieres.connection"
    JOURNAL = "core.management.commands.controler_valeurs_financieres"

    def lancer_en_panne(self):
        sortie = StringIO()
        with mock.patch(self.CIBLE) as connexion:
            connexion.ops.quote_name.side_effect = lambda nom: nom
            connexion.cursor.side_effect = DatabaseError(self.DETAIL_INTERNE)
            call_command("controler_valeurs_financieres", stdout=sortie)
        return sortie.getvalue()

    def test_a_database_error_becomes_a_clear_command_error_naming_the_table(self):
        with self.assertRaises(CommandError) as contexte:
            self.lancer_en_panne()
        message = str(contexte.exception)
        self.assertIn("rien n'a été modifié", message)
        self.assertIn("Prêts immobiliers", message)

    def test_the_internal_detail_is_in_neither_the_message_nor_the_output(self):
        sortie = StringIO()
        with mock.patch(self.CIBLE) as connexion, self.assertRaises(CommandError) as contexte:
            connexion.ops.quote_name.side_effect = lambda nom: nom
            connexion.cursor.side_effect = DatabaseError(self.DETAIL_INTERNE)
            call_command("controler_valeurs_financieres", stdout=sortie)
        self.assertNotIn(self.DETAIL_INTERNE, str(contexte.exception))
        self.assertNotIn(self.DETAIL_INTERNE, sortie.getvalue())

    def test_the_failure_is_logged_with_its_type_but_not_its_detail(self):
        with self.assertLogs(self.JOURNAL, level="ERROR") as journal, self.assertRaises(CommandError):
            self.lancer_en_panne()
        texte = "\n".join(journal.output)
        self.assertIn("DatabaseError", texte)
        self.assertNotIn(self.DETAIL_INTERNE, texte)

    def test_it_stops_at_the_first_unreadable_table_and_never_reports_all_is_well(self):
        sortie = StringIO()
        with mock.patch(self.CIBLE) as connexion, self.assertRaises(CommandError):
            connexion.ops.quote_name.side_effect = lambda nom: nom
            connexion.cursor.side_effect = DatabaseError(self.DETAIL_INTERNE)
            call_command("controler_valeurs_financieres", stdout=sortie)
        self.assertNotIn("aucune anomalie", sortie.getvalue().lower())
