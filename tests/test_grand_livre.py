"""FIN-2 : grand livre en partie double — écritures équilibrées et immuables, périodes clôturables, correction par extourne, balance traçable.

Aucune conformité comptable réglementaire n'est affirmée (plan comptable à valider) : ce sont les INVARIANTS techniques qui sont testés.
Équilibre exact en Decimal ; jamais de débit et de crédit sur une même ligne ; jamais d'écriture hors période ouverte ; jamais de modification
ni de suppression ; une correction est une extourne liée, une seule fois ; l'isolation entre agences est vérifiée sur chaque référence.
"""
import datetime
from decimal import Decimal

from django.db import IntegrityError, transaction

from core.models import Role
from md_cptable.grand_livre import (EcritureRefuseeError, balance, cloturer_periode, detail_du_compte, extourner, ouvrir_periode,
                                    passer_ecriture)
from md_cptable.models import EcritureComptable, FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, LigneEcriture
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour, membre

D = Decimal


class Base(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.gerant = membre("gerant", self.agence, Role.GERANT)
        self.classe = make(FICHE_CLASSE_COMPTABLE, self.moi)
        self.banque = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=self.classe, code=512, designation="Banque")
        self.loyers = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=self.classe, code=706, designation="Loyers")
        self.journal = make(FICHE_JOURNAL_COMPTABLE, self.moi)
        self.periode = ouvrir_periode(self.moi, jour(1, 1), jour(12, 31))

    def ecrire(self, debit="100.00", credit=None, date=None, auteur=None, cle="", **champs):
        credit = credit if credit is not None else debit
        return passer_ecriture(auteur or self.moi, self.journal, date or jour(6, 1), "Loyer juin",
                               [(self.banque, D(debit), D("0")), (self.loyers, D("0"), D(credit))], cle_idempotence=cle, **champs)


class EquilibreTests(Base):
    def test_a_balanced_entry_is_recorded_with_its_lines(self):
        ecriture = self.ecrire("100.10")
        lignes = list(ecriture.lignes.order_by("pk"))
        self.assertEqual([(l.compte, l.debit, l.credit) for l in lignes], [(self.banque, D("100.10"), D("0.00")), (self.loyers, D("0.00"), D("100.10"))])
        self.assertEqual((ecriture.periode, ecriture.saisi_par), (self.periode, self.moi))

    def test_exact_decimal_balance_where_floats_would_drift(self):
        passer_ecriture(self.moi, self.journal, jour(6, 1), "trois parts",
                        [(self.banque, D("0.30"), D("0")), (self.loyers, D("0"), D("0.10")), (self.loyers, D("0"), D("0.20"))])
        self.assertEqual(LigneEcriture.objects.count(), 3)

    def test_an_unbalanced_entry_is_refused_and_nothing_is_written(self):
        with self.assertRaisesMessage(EcritureRefuseeError, "équilibr"):
            self.ecrire("100.00", "99.99")
        self.assertEqual((EcritureComptable.objects.count(), LigneEcriture.objects.count()), (0, 0))

    def test_invalid_lines_are_refused_with_a_reason(self):
        cas = {
            "une seule ligne": [(self.banque, D("5"), D("0"))],
            "aucune ligne": [],
            "débit et crédit sur la même ligne": [(self.banque, D("5"), D("5")), (self.loyers, D("0"), D("0"))],
            "ligne à zéro": [(self.banque, D("0"), D("0")), (self.loyers, D("0"), D("0"))],
            "montant négatif": [(self.banque, D("-5"), D("0")), (self.loyers, D("0"), D("-5"))],
            "trois décimales": [(self.banque, D("1.001"), D("0")), (self.loyers, D("0"), D("1.001"))],
            "flottant": [(self.banque, 5.0, D("0")), (self.loyers, D("0"), D("5"))],
            "NaN": [(self.banque, D("NaN"), D("0")), (self.loyers, D("0"), D("NaN"))],
        }
        for nom, lignes in cas.items():
            with self.subTest(nom), self.assertRaises(EcritureRefuseeError):
                passer_ecriture(self.moi, self.journal, jour(6, 1), "x", lignes)
        self.assertEqual(EcritureComptable.objects.count(), 0)

    def test_a_label_is_mandatory(self):
        with self.assertRaisesMessage(EcritureRefuseeError, "libellé"):
            passer_ecriture(self.moi, self.journal, jour(6, 1), "  ", [(self.banque, D("1"), D("0")), (self.loyers, D("0"), D("1"))])

    def test_the_database_itself_refuses_a_one_sided_violation(self):
        ecriture = self.ecrire()
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneEcriture.objects.bulk_create([LigneEcriture(ecriture=ecriture, compte=self.banque, debit=D("1"), credit=D("1"))])
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneEcriture.objects.bulk_create([LigneEcriture(ecriture=ecriture, compte=self.banque, debit=D("0"), credit=D("0"))])


class PeriodesEtIdempotenceTests(Base):
    def test_no_entry_outside_an_open_period(self):
        with self.assertRaisesMessage(EcritureRefuseeError, "période"):
            self.ecrire(date=jour(1, 1, 2027))

    def test_a_closed_period_refuses_new_entries_and_closing_twice(self):
        self.ecrire()
        cloturer_periode(self.gerant, self.periode.pk)
        with self.assertRaisesMessage(EcritureRefuseeError, "clôtur"):
            self.ecrire()
        with self.assertRaisesMessage(EcritureRefuseeError, "déjà clôtur"):
            cloturer_periode(self.gerant, self.periode.pk)

    def test_overlapping_or_inverted_periods_are_refused(self):
        with self.assertRaisesMessage(EcritureRefuseeError, "chevauche"):
            ouvrir_periode(self.moi, jour(6, 1), jour(6, 30))
        with self.assertRaisesMessage(EcritureRefuseeError, "inversée"):
            ouvrir_periode(self.moi, jour(2, 1, 2028), jour(1, 1, 2028))
        ouvrir_periode(self.moi, jour(1, 1, 2027), jour(12, 31, 2027))

    def test_replaying_an_idempotency_key_returns_the_same_entry_once(self):
        premiere = self.ecrire(cle="loyer-juin")
        seconde = self.ecrire(cle="loyer-juin")
        self.assertEqual((seconde.pk, EcritureComptable.objects.count()), (premiere.pk, 1))
        with self.assertRaisesMessage(EcritureRefuseeError, "clé"):
            self.ecrire("55.00", cle="loyer-juin")

    def test_entries_are_numbered_without_gaps_per_journal(self):
        numeros = [self.ecrire().numero for _ in range(3)]
        self.assertEqual(numeros, [1, 2, 3])


class ImmuabiliteEtExtourneTests(Base):
    def test_an_entry_and_its_lines_never_change_or_disappear(self):
        ecriture = self.ecrire()
        ecriture.libelle = "autre"
        for operation in (ecriture.save, ecriture.delete, EcritureComptable.objects.all().delete,
                          lambda: EcritureComptable.objects.all().update(libelle="x"),
                          LigneEcriture.objects.all().delete, lambda: LigneEcriture.objects.all().update(debit=D("1"))):
            with self.assertRaises(EcritureRefuseeError):
                operation()
        ligne = ecriture.lignes.first()
        ligne.debit = D("999")
        with self.assertRaises(EcritureRefuseeError):
            ligne.save()

    def test_a_correction_is_a_linked_reversal_and_balances_the_accounts_to_zero(self):
        ecriture = self.ecrire("250.00", date=jour(3, 1))
        extourne = extourner(self.moi, ecriture.pk, jour(3, 5), "erreur de compte")
        self.assertEqual(extourne.extourne_de, ecriture)
        inverses = {(l.compte_id, l.debit, l.credit) for l in extourne.lignes.all()}
        self.assertEqual(inverses, {(self.banque.pk, D("0.00"), D("250.00")), (self.loyers.pk, D("250.00"), D("0.00"))})
        net = balance([self.moi], jour(1, 1), jour(12, 31))
        self.assertEqual([(l.compte, l.solde) for l in net.lignes], [(self.banque, D("0.00")), (self.loyers, D("0.00"))])

    def test_an_entry_is_reversed_once_only_and_a_reversal_is_not_reversed(self):
        ecriture = self.ecrire()
        extourne = extourner(self.moi, ecriture.pk, jour(6, 2), "erreur")
        with self.assertRaisesMessage(EcritureRefuseeError, "déjà extourn"):
            extourner(self.moi, ecriture.pk, jour(6, 3), "encore")
        with self.assertRaisesMessage(EcritureRefuseeError, "extourne"):
            extourner(self.moi, extourne.pk, jour(6, 3), "retour")
        with self.assertRaisesMessage(EcritureRefuseeError, "motif"):
            extourner(self.moi, self.ecrire().pk, jour(6, 3), " ")

    def test_a_reversal_is_dated_in_an_open_period_even_if_the_original_period_is_closed(self):
        ecriture = self.ecrire()
        cloturer_periode(self.gerant, self.periode.pk)
        ouvrir_periode(self.moi, jour(1, 1, 2027), jour(12, 31, 2027))
        extourne = extourner(self.moi, ecriture.pk, jour(1, 5, 2027), "correction après clôture")
        self.assertEqual(extourne.date_ecriture, jour(1, 5, 2027))
        with self.assertRaisesMessage(EcritureRefuseeError, "clôtur"):
            extourner(self.moi, self.ecrire(date=jour(7, 1)).pk, jour(7, 2), "x")


class BalanceTests(Base):
    def test_the_trial_balance_is_balanced_and_every_figure_is_traceable_to_its_lines(self):
        a = self.ecrire("100.10", date=jour(2, 1))
        b = self.ecrire("49.90", date=jour(3, 1))
        self.ecrire("10.00", date=jour(11, 1))
        resultat = balance([self.moi], jour(1, 1), jour(6, 30))
        self.assertEqual((resultat.total_debit, resultat.total_credit), (D("150.00"), D("150.00")))
        self.assertTrue(resultat.equilibree)
        banque = next(l for l in resultat.lignes if l.compte == self.banque)
        self.assertEqual((banque.debit, banque.credit, banque.solde), (D("150.00"), D("0.00"), D("150.00")))
        lignes = detail_du_compte([self.moi], self.banque, jour(1, 1), jour(6, 30))
        self.assertEqual({l.ecriture_id for l in lignes}, {a.pk, b.pk})
        self.assertEqual(sum((l.debit for l in lignes), D("0")), banque.debit)

    def test_an_empty_period_has_a_balanced_zero_balance_and_an_inverted_one_is_refused(self):
        resultat = balance([self.moi], jour(1, 1, 2030), jour(12, 31, 2030))
        self.assertEqual((resultat.lignes, resultat.total_debit, resultat.equilibree), ((), D("0.00"), True))
        with self.assertRaises(EcritureRefuseeError):
            balance([self.moi], jour(2, 1), jour(1, 1))

    def test_another_agency_never_appears_in_the_balance(self):
        self.ecrire()
        self.assertEqual(balance([self.etranger], jour(1, 1), jour(12, 31)).lignes, ())


class IsolationEtDroitsTests(Base):
    def test_references_from_another_agency_are_refused(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.etranger)
        compte_etranger = make(FICHE_COMPTE_COMPTABLE, self.etranger, classe_comptable=classe)
        journal_etranger = make(FICHE_JOURNAL_COMPTABLE, self.etranger)
        with self.assertRaisesMessage(EcritureRefuseeError, "compte"):
            passer_ecriture(self.moi, self.journal, jour(6, 1), "x", [(self.banque, D("1"), D("0")), (compte_etranger, D("0"), D("1"))])
        with self.assertRaisesMessage(EcritureRefuseeError, "journal"):
            passer_ecriture(self.moi, journal_etranger, jour(6, 1), "x", [(self.banque, D("1"), D("0")), (self.loyers, D("0"), D("1"))])
        ecriture = self.ecrire()
        with self.assertRaisesMessage(EcritureRefuseeError, "introuvable"):
            extourner(self.etranger, ecriture.pk, jour(6, 2), "intrus")
        with self.assertRaisesMessage(EcritureRefuseeError, "introuvable"):
            cloturer_periode(self.etranger, self.periode.pk)
        self.assertEqual(EcritureComptable.objects.count(), 1)

    def test_a_reader_cannot_write_and_only_a_manager_can_close_a_period(self):
        with self.assertRaisesMessage(EcritureRefuseeError, "droit"):
            self.ecrire(auteur=self.lecteur)
        with self.assertRaisesMessage(EcritureRefuseeError, "droit"):
            ouvrir_periode(self.lecteur, jour(1, 1, 2030), jour(12, 31, 2030))
        with self.assertRaisesMessage(EcritureRefuseeError, "droit"):
            cloturer_periode(self.moi, self.periode.pk)       # collaborateur : écrit, ne clôture pas
        cloturer_periode(self.gerant, self.periode.pk)
        self.assertEqual(self.periode.__class__.objects.get(pk=self.periode.pk).statut, "cloturee")

    def test_a_user_without_agency_cannot_write(self):
        from django.contrib.auth.models import User
        sans_agence = User.objects.create_user("seul", "seul@x.fr")
        from core.models import Membre
        Membre.objects.filter(user=sans_agence).delete()
        with self.assertRaisesMessage(EcritureRefuseeError, "droit"):
            self.ecrire(auteur=sans_agence)

    def test_the_replay_scope_is_the_agency_not_the_whole_database(self):
        self.ecrire(cle="k")
        classe = make(FICHE_CLASSE_COMPTABLE, self.etranger)
        banque, produit = (make(FICHE_COMPTE_COMPTABLE, self.etranger, classe_comptable=classe) for _ in range(2))
        journal = make(FICHE_JOURNAL_COMPTABLE, self.etranger)
        ouvrir_periode(self.etranger, jour(1, 1), jour(12, 31))
        autre = passer_ecriture(self.etranger, journal, datetime.date(2026, 6, 1), "x",
                                [(banque, D("5"), D("0")), (produit, D("0"), D("5"))], cle_idempotence="k")
        self.assertEqual(EcritureComptable.objects.count(), 2)
        self.assertNotEqual(autre.pk, EcritureComptable.objects.filter(saisi_par=self.moi).first().pk)


class RevueIndependanteTests(Base):
    """Constats 1 et 2 de la revue indépendante : numérotation continue avec les extournes, rejeu comparé ligne par ligne."""

    def test_numbering_stays_continuous_across_entries_and_reversals(self):
        premiere = self.ecrire(date=jour(2, 1))
        extourne = extourner(self.moi, premiere.pk, jour(2, 2), "erreur")
        suivante = self.ecrire(date=jour(2, 3))
        self.assertEqual([premiere.numero, extourne.numero, suivante.numero], [1, 2, 3])

    def test_a_replay_with_the_same_total_but_other_accounts_is_a_conflict(self):
        autre = make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=self.classe, code=999, designation="Autre")
        passer_ecriture(self.moi, self.journal, jour(6, 1), "Loyer", [(self.banque, D("100"), D("0")), (self.loyers, D("0"), D("100"))],
                        cle_idempotence="k")
        with self.assertRaisesMessage(EcritureRefuseeError, "clé"):
            passer_ecriture(self.moi, self.journal, jour(6, 1), "Loyer", [(self.banque, D("100"), D("0")), (autre, D("0"), D("100"))],
                            cle_idempotence="k")
        with self.assertRaisesMessage(EcritureRefuseeError, "clé"):
            passer_ecriture(self.moi, self.journal, jour(6, 1), "Loyer", [(self.banque, D("40"), D("0")), (self.banque, D("60"), D("0")),
                                                                          (self.loyers, D("0"), D("100"))], cle_idempotence="k")
        self.assertEqual(EcritureComptable.objects.count(), 1)


class VerrouDAgenceTests(Base):
    """D-FIN-9 : l'ouverture d'une période prend le verrou de l'agence avant de vérifier le chevauchement."""

    def test_opening_a_period_takes_the_agency_lock_first(self):
        from unittest import mock
        with mock.patch("md_cptable.grand_livre.verrouiller_agence") as verrou:
            ouvrir_periode(self.moi, jour(1, 1).replace(year=2030), jour(12, 31).replace(year=2030))
        verrou.assert_called_once_with(self.moi)
