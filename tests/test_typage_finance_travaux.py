"""D2 (suite) : la durée d'un prêt devient un nombre de mois ; les montants des devis et « autres infos » des travaux ne sont jamais négatifs.

Avant : `duree_pret` était du texte libre (« 12jr, 02mois, 5ans ») et rien ne bornait les montants de `md_travaux`.
Les migrations REFUSENT de s'appliquer si une valeur existante n'est pas convertible (rien n'est tronqué ni deviné) ; le retour arrière
réécrit la durée en texte « N mois » (l'unité d'origine, par exemple « 5ans », n'est pas conservée : 60 mois).
"""
import datetime
import decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from md_finance.lecture_duree import (DUREE_MAXIMUM_EN_MOIS, MOTIF_UNITE_NON_CONVERTIBLE, lire_duree_en_mois)
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_travaux.models import FICHE_AUTRE_INFOS, FICHE_PROPOSITION_SINISTRE, FICHE_PROPOSITION_TRAVAUX
from tests.factories import make
from tests.test_taux_et_montants import MOTIF_ABSENTE, MOTIF_HORS_BORNES, MOTIF_ILLISIBLE, BaseDeMigration

D = decimal.Decimal
# 18 caractères : la colonne ancienne `duree_pret` est un varchar(20), que PostgreSQL fait respecter (SQLite non).
VALEUR_A_NE_JAMAIS_AFFICHER = "texte-confidentiel"


class LireDureeTests(SimpleTestCase):
    def test_accepted_spellings_give_whole_months(self):
        for saisie, attendu in {"12": 12, "12mois": 12, "02mois": 2, " 5 ans ": 60, "5ans": 60, "1an": 12, "18 m": 18, "20ANS": 240}.items():
            with self.subTest(saisie=saisie):
                self.assertEqual(lire_duree_en_mois(saisie), attendu)

    def test_days_are_refused_not_rounded(self):
        for saisie in ("12jr", "30 jours", "1j"):
            with self.subTest(saisie=saisie), self.assertRaisesMessage(ValueError, MOTIF_UNITE_NON_CONVERTIBLE):
                lire_duree_en_mois(saisie)

    def test_unreadable_and_out_of_bounds_values_are_refused(self):
        for saisie, motif in {"abc": MOTIF_ILLISIBLE, "1,5ans": MOTIF_ILLISIBLE, "-3": MOTIF_ILLISIBLE, "0": MOTIF_HORS_BORNES,
                              "0mois": MOTIF_HORS_BORNES, str(DUREE_MAXIMUM_EN_MOIS + 1): MOTIF_HORS_BORNES, "51ans": MOTIF_HORS_BORNES,
                              "": MOTIF_ABSENTE, None: MOTIF_ABSENTE}.items():
            with self.subTest(saisie=saisie), self.assertRaisesMessage(ValueError, motif):
                lire_duree_en_mois(saisie)


class DureeDuPretFormulaireTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice-duree", "alice@agence-a.fr")
        cls.pret = make(FICHE_PRET_IMMOBILIER, cls.alice)

    def setUp(self):
        self.client.force_login(self.alice)
        self.client.raise_request_exception = False

    def creer(self, code, duree):
        return self.client.post(reverse("ajouter_pret_md_finance"), {
            "proprio": self.pret.proprio.pk, "code": code, "designation": f"Prêt {code}", "montant": "1000",
            "date_pret": datetime.date.today().isoformat(), "taux_interet": "2%", "duree_pret": duree})

    def test_the_historic_spellings_still_create_a_loan_stored_in_months(self):
        for code, saisie, mois in (("D1", "12mois", 12), ("D2", "5ans", 60), ("D3", "24", 24)):
            with self.subTest(saisie=saisie):
                self.assertEqual(self.creer(code, saisie).status_code, 302)
                self.assertEqual(FICHE_PRET_IMMOBILIER.objects.get(code=code).duree_pret, mois)

    def test_an_unconvertible_duration_is_refused_with_a_message_that_does_not_repeat_it(self):
        for code, saisie in (("D4", "12jr"), ("D5", "0"), ("D6", "999999"), ("D7", VALEUR_A_NE_JAMAIS_AFFICHER)):
            with self.subTest(saisie=saisie):
                reponse = self.creer(code, saisie)
                self.assertEqual(reponse.status_code, 200)
                self.assertFalse(FICHE_PRET_IMMOBILIER.objects.filter(code=code).exists())
                erreurs = reponse.context["form_pret"].errors if "form_pret" in reponse.context else reponse.context["form"].errors
                self.assertIn("duree_pret", erreurs)
                self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, str(erreurs))   # la saisie reste dans le champ, jamais dans le message

    def test_the_edit_form_shows_the_stored_number_of_months(self):
        FICHE_PRET_IMMOBILIER.objects.filter(pk=self.pret.pk).update(duree_pret=84)
        page = self.client.get(reverse("update_pret_immo", args=[self.pret.pk]))
        self.assertContains(page, 'value="84"')


class DureeDuPretBaseTests(TestCase):
    def test_the_database_refuses_a_duration_outside_one_to_six_hundred_months(self):
        alice = User.objects.create_user("alice-base", "a@a.fr")
        for mauvaise in (0, DUREE_MAXIMUM_EN_MOIS + 1):
            with self.subTest(duree=mauvaise), self.assertRaises(IntegrityError), transaction.atomic():
                make(FICHE_PRET_IMMOBILIER, alice, duree_pret=mauvaise)

    def test_the_model_validators_refuse_the_same_values(self):
        champ = FICHE_PRET_IMMOBILIER._meta.get_field("duree_pret")
        for mauvaise in (0, -1, DUREE_MAXIMUM_EN_MOIS + 1):
            with self.subTest(duree=mauvaise), self.assertRaises(ValidationError):
                champ.run_validators(mauvaise)
        champ.run_validators(1)
        champ.run_validators(DUREE_MAXIMUM_EN_MOIS)


class MontantsDesTravauxTests(TestCase):
    """Devis et « autres infos » : un montant, une TVA ou un acompte ne sont jamais négatifs ; le reste à payer garde son signe (trop-perçu)."""

    CHAMPS_DU_DEVIS = ("montant_ht", "tva", "montant_ttc")
    CHAMPS_DES_AUTRES_INFOS = ("montant_ht", "tva", "montant_ttc", "acomptes")

    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice-travaux", "alice@agence-a.fr")

    def creer(self, modele, **champs):
        return make(modele, self.alice, **champs)

    def test_valid_amounts_including_zero_are_stored_unchanged(self):
        for modele in (FICHE_PROPOSITION_TRAVAUX, FICHE_PROPOSITION_SINISTRE, FICHE_AUTRE_INFOS):
            with self.subTest(modele=modele.__name__):
                objet = self.creer(modele, montant_ht=D("100.00"), tva=D("0.00"), montant_ttc=D("100.00"))
                objet.refresh_from_db()
                self.assertEqual((objet.montant_ht, objet.tva, objet.montant_ttc), (D("100.00"), D("0.00"), D("100.00")))

    def test_the_database_refuses_a_negative_amount(self):
        cas = [(FICHE_PROPOSITION_TRAVAUX, c) for c in self.CHAMPS_DU_DEVIS] + [(FICHE_PROPOSITION_SINISTRE, c) for c in self.CHAMPS_DU_DEVIS] \
            + [(FICHE_AUTRE_INFOS, c) for c in self.CHAMPS_DES_AUTRES_INFOS]
        for modele, champ in cas:
            with self.subTest(modele=modele.__name__, champ=champ), self.assertRaises(IntegrityError), transaction.atomic():
                self.creer(modele, **{champ: D("-0.01")})

    def test_the_model_validators_refuse_a_negative_amount(self):
        for modele, champs in ((FICHE_PROPOSITION_TRAVAUX, self.CHAMPS_DU_DEVIS), (FICHE_AUTRE_INFOS, self.CHAMPS_DES_AUTRES_INFOS)):
            for nom in champs:
                with self.subTest(modele=modele.__name__, champ=nom), self.assertRaises(ValidationError):
                    modele._meta.get_field(nom).run_validators(D("-1"))

    def test_the_balance_to_pay_may_be_negative_and_the_optional_amounts_may_be_empty(self):
        objet = self.creer(FICHE_AUTRE_INFOS, reste_payer=D("-50.00"), acomptes=None, montant_ttc=None)
        objet.refresh_from_db()
        self.assertEqual((objet.reste_payer, objet.acomptes, objet.montant_ttc), (D("-50.00"), None, None))


class MigrationDureeDuPretTests(BaseDeMigration):
    app, modele, colonnes = "md_finance", "FICHE_PRET_IMMOBILIER", ("duree_pret",)
    avant = ("md_finance", "0007_agence_de_la_fiche")
    apres = ("md_finance", "0009_duree_pret_en_mois_bascule")

    @staticmethod
    def lignes(*durees):
        return [{"taux_interet": "2", "duree_pret": d} for d in durees]

    def test_existing_durations_become_the_same_number_of_months(self):
        lues = self.valeurs_apres_migration(self.lignes("12mois", "02mois", "5ans", "240", " 1 an ", "600"))
        self.assertEqual(lues, [(12,), (2,), (60,), (240,), (12,), (600,)])

    def test_the_migration_refuses_days_unreadable_out_of_bounds_and_empty_durations(self):
        mauvaises = ("12jr", VALEUR_A_NE_JAMAIS_AFFICHER, "0", "601", "")
        identifiants, message = self.migrer_et_attendre_le_refus(self.lignes("12", *mauvaises))
        for refuse in identifiants[1:]:
            self.assertIn(str(refuse), message)
        self.assertIn(f"{len(mauvaises) + 1} ligne(s) examinée(s), {len(mauvaises)} en anomalie", message)
        for motif in (MOTIF_UNITE_NON_CONVERTIBLE, MOTIF_ILLISIBLE, MOTIF_HORS_BORNES, MOTIF_ABSENTE):
            self.assertIn(motif, message)
        self.assertNotIn(VALEUR_A_NE_JAMAIS_AFFICHER, message)

    def test_a_refused_migration_changes_nothing(self):
        self.migrer_et_attendre_le_refus(self.lignes("12mois", "12jr"))
        self.assertEqual([ligne[1] for ligne in self.lire_les_colonnes_brutes()], ["12mois", "12jr"])

    def test_the_two_migrations_apply_one_after_the_other_and_the_first_alone_keeps_the_text(self):
        self.semer(self.ancien_schema(), self.lignes("5ans"))
        executor = MigrationExecutor(connection)
        executor.migrate([("md_finance", "0008_duree_pret_en_mois_copie")])
        with connection.cursor() as curseur:
            curseur.execute("SELECT duree_pret, duree_pret_mois FROM md_finance_fiche_pret_immobilier")
            self.assertEqual(curseur.fetchall(), [("5ans", 60)])

    def test_rolling_back_gives_the_durations_back_as_text_in_months(self):
        self.semer(self.ancien_schema(), self.lignes("12mois", "5ans", "240"))
        self.migrer()
        MigrationExecutor(connection).migrate([self.avant])
        self.assertEqual([ligne[1] for ligne in self.lire_les_colonnes_brutes()], ["12 mois", "60 mois", "240 mois"])

    def test_going_forward_again_after_a_rollback_gives_the_same_months(self):
        self.semer(self.ancien_schema(), self.lignes("12mois", "5ans"))
        self.migrer()
        MigrationExecutor(connection).migrate([self.avant])
        self.assertEqual([m for (m,) in [(r[1],) for r in self.lire_les_colonnes_brutes()]], ["12 mois", "60 mois"])
        apres = self.migrer()
        self.assertEqual(sorted(apres.get_model(self.app, self.modele).objects.values_list("duree_pret", flat=True)), [12, 60])


class MigrationMontantsTravauxTests(BaseDeMigration):
    app, modele = "md_travaux", "FICHE_AUTRE_INFOS"
    colonnes = ("montant_ht", "tva", "montant_ttc", "acomptes", "reste_payer")
    avant = ("md_travaux", "0008_referentiels_de_l_agence_suite")
    apres = ("md_travaux", "0009_montants_positifs_ou_nuls")
    reutiliser_les_parents = True

    CHAMPS = {"montant_ht": D("100"), "tva": D("20"), "montant_ttc": D("120"), "acomptes": D("10"), "reste_payer": D("110")}

    def test_valid_existing_amounts_are_kept_to_the_cent(self):
        lues = self.valeurs_apres_migration([self.CHAMPS, {**self.CHAMPS, "montant_ttc": None, "acomptes": None, "reste_payer": D("-5.50")}])
        self.assertEqual(lues, [(D("100"), D("20"), D("120"), D("10"), D("110")), (D("100"), D("20"), None, None, D("-5.50"))])

    def test_the_migration_refuses_a_negative_amount_and_changes_nothing(self):
        identifiants, message = self.migrer_et_attendre_le_refus([self.CHAMPS, {**self.CHAMPS, "tva": D("-1")}])
        self.assertIn(str(identifiants[1]), message)
        self.assertIn("tva", message)
