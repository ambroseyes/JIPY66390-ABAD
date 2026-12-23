"""FIN-1 : journal des règlements de loyer — chaque euro encaissé ou annulé est une ligne immuable, rejouable sans doublon, rapprochée du cumul.

Règles testées : montant décimal exact (jamais d'arrondi silencieux) ; jamais de trop-perçu ; une même clé d'idempotence ne crée qu'un mouvement ;
un règlement ne se modifie ni ne se supprime, il s'annule par un mouvement inverse (une seule fois) ; le cumul de l'échéance reste égal au net du
journal ; le rapprochement distingue le solde ANTÉRIEUR au journal (non inventé) d'un vrai écart ; le relevé explique chaque chiffre par ses lignes.
"""
import datetime
import threading
import uuid
from decimal import Decimal

from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase

from core.models import Organisation
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, MouvementLoyer
from md_locative.reglements import (ReglementRefuseError, annuler_cumul, annuler_reglement, enregistrer_reglement, rapprocher, releve)
from tests.support_nettoyage import supprimer_brut
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour, membre

AUJOURDHUI = datetime.date(2026, 12, 15)


class Base(BaseGraphe):
    def echeance(self, montant="500.00", regle="0.00", numero=None, bail=None, **champs):
        bail = bail or self.bail()
        numero = numero or bail.echeances_loyer.count() + 1
        return make(EcheanceLoyer, self.moi, bail=bail, numero=numero, montant=Decimal(montant), montant_regle=Decimal(regle),
                    date_echeance=jour(numero, 1), **champs)

    def regler(self, echeance, montant, cle, date=None, auteur=None):
        return enregistrer_reglement(echeance.pk, montant, date or jour(12, 10), cle, auteur or self.moi, AUJOURDHUI)

    def rafraichi(self, echeance):
        echeance.refresh_from_db()
        return echeance


class EnregistrementTests(Base):
    def test_a_payment_creates_one_immutable_line_and_updates_the_running_total_exactly(self):
        echeance = self.echeance("300.20")
        resultat = self.regler(echeance, Decimal("100.10"), "k1")
        self.assertFalse(resultat.rejoue)
        self.assertEqual((resultat.mouvement.sens, resultat.mouvement.montant), (MouvementLoyer.REGLEMENT, Decimal("100.10")))
        self.regler(echeance, Decimal("0.10"), "k2")
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("100.20"))

    def test_the_last_payment_date_is_the_latest_value_date(self):
        echeance = self.echeance()
        self.regler(echeance, Decimal("10"), "k1", jour(12, 10))
        self.regler(echeance, Decimal("10"), "k2", jour(12, 3))
        self.assertEqual(self.rafraichi(echeance).date_dernier_reglement, jour(12, 10))

    def test_replaying_the_same_key_returns_the_same_line_and_pays_nothing_twice(self):
        echeance = self.echeance()
        premier = self.regler(echeance, Decimal("100.00"), "double-clic")
        second = self.regler(echeance, Decimal("100.00"), "double-clic")
        self.assertTrue(second.rejoue)
        self.assertEqual(second.mouvement.pk, premier.mouvement.pk)
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("100.00"))
        self.assertEqual(MouvementLoyer.objects.count(), 1)

    def test_the_same_key_with_another_amount_is_a_conflict_not_a_silent_replay(self):
        echeance = self.echeance()
        self.regler(echeance, Decimal("100.00"), "k")
        with self.assertRaisesMessage(ReglementRefuseError, "clé"):
            self.regler(echeance, Decimal("90.00"), "k")
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("100.00"))

    def test_a_key_is_scoped_to_its_installment(self):
        premiere, seconde = self.echeance(), self.echeance()
        self.regler(premiere, Decimal("10"), "k")
        self.assertFalse(self.regler(seconde, Decimal("10"), "k").rejoue)

    def test_invalid_amounts_are_refused_with_a_reason_and_change_nothing(self):
        echeance = self.echeance()
        cas = {"zéro": Decimal("0"), "négatif": Decimal("-5.00"), "trop de décimales": Decimal("10.005"),
               "flottant": 10.5, "texte": "dix", "vide": None, "infini": Decimal("Infinity"), "NaN": Decimal("NaN")}
        for nom, montant in cas.items():
            with self.subTest(montant=nom), self.assertRaises(ReglementRefuseError):
                self.regler(echeance, montant, f"k-{nom}")
        self.assertEqual((self.rafraichi(echeance).montant_regle, MouvementLoyer.objects.count()), (Decimal("0.00"), 0))

    def test_an_overpayment_is_refused_but_paying_the_exact_remainder_is_accepted(self):
        echeance = self.echeance("500.00", "200.00")
        with self.assertRaisesMessage(ReglementRefuseError, "reste à payer"):
            self.regler(echeance, Decimal("300.01"), "trop")
        self.regler(echeance, Decimal("300.00"), "juste")
        self.assertEqual(self.rafraichi(echeance).reste_a_payer, Decimal("0.00"))

    def test_a_future_value_date_a_missing_key_and_an_unknown_installment_are_refused(self):
        echeance = self.echeance()
        with self.assertRaisesMessage(ReglementRefuseError, "futur"):
            self.regler(echeance, Decimal("1"), "k", jour(12, 16))
        with self.assertRaisesMessage(ReglementRefuseError, "clé"):
            self.regler(echeance, Decimal("1"), "")
        with self.assertRaisesMessage(ReglementRefuseError, "introuvable"):
            enregistrer_reglement(0, Decimal("1"), jour(12, 1), "k", self.moi, AUJOURDHUI)

    def test_the_line_remembers_who_and_when_and_never_changes_afterwards(self):
        mouvement = self.regler(self.echeance(), Decimal("10"), "k").mouvement
        self.assertEqual((mouvement.saisi_par, mouvement.user), (self.moi, self.moi))
        self.assertIsNotNone(mouvement.cree_le)
        mouvement.montant = Decimal("999.00")
        with self.assertRaises(ReglementRefuseError):
            mouvement.save()
        with self.assertRaises(ReglementRefuseError):
            mouvement.delete()
        with self.assertRaises(ReglementRefuseError):
            MouvementLoyer.objects.all().delete()
        with self.assertRaises(ReglementRefuseError):
            MouvementLoyer.objects.all().update(montant=Decimal("1"))

    def test_the_database_itself_refuses_a_non_positive_amount_and_a_duplicate_key(self):
        echeance = self.echeance()
        base = dict(user=self.moi, echeance=echeance, sens=MouvementLoyer.REGLEMENT, date_valeur=jour(12, 1), saisi_par=self.moi)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MouvementLoyer.objects.bulk_create([MouvementLoyer(montant=Decimal("0"), cle_idempotence="a", **base)])
        MouvementLoyer.objects.bulk_create([MouvementLoyer(montant=Decimal("1"), cle_idempotence="b", **base)])
        with self.assertRaises(IntegrityError), transaction.atomic():
            MouvementLoyer.objects.bulk_create([MouvementLoyer(montant=Decimal("2"), cle_idempotence="b", **base)])

    def test_two_rapid_payments_never_exceed_the_amount_due_together(self):
        echeance = self.echeance("100.00")
        self.regler(echeance, Decimal("60.00"), "a")
        with self.assertRaisesMessage(ReglementRefuseError, "reste à payer"):
            self.regler(echeance, Decimal("60.00"), "b")
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("60.00"))


class AnnulationTests(Base):
    def test_cancelling_adds_an_opposite_line_and_restores_the_balance(self):
        echeance = self.echeance("500.00")
        regle = self.regler(echeance, Decimal("200.00"), "k1", jour(12, 3)).mouvement
        self.regler(echeance, Decimal("50.00"), "k2", jour(12, 9))
        annulation = annuler_reglement(regle.pk, "erreur de saisie", self.moi)
        self.assertEqual((annulation.sens, annulation.montant, annulation.annule), (MouvementLoyer.ANNULATION, Decimal("200.00"), regle))
        rafraichie = self.rafraichi(echeance)
        self.assertEqual(rafraichie.montant_regle, Decimal("50.00"))
        self.assertEqual(rafraichie.date_dernier_reglement, jour(12, 9))
        self.assertEqual(MouvementLoyer.objects.count(), 3)

    def test_a_payment_can_be_cancelled_once_only_and_a_cancellation_cannot_be_cancelled(self):
        echeance = self.echeance()
        regle = self.regler(echeance, Decimal("10"), "k").mouvement
        annulation = annuler_reglement(regle.pk, "erreur", self.moi)
        with self.assertRaisesMessage(ReglementRefuseError, "déjà annulé"):
            annuler_reglement(regle.pk, "encore", self.moi)
        with self.assertRaisesMessage(ReglementRefuseError, "annulation"):
            annuler_reglement(annulation.pk, "retour", self.moi)
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("0.00"))

    def test_a_reason_is_mandatory_and_an_unknown_line_is_refused(self):
        regle = self.regler(self.echeance(), Decimal("10"), "k").mouvement
        with self.assertRaisesMessage(ReglementRefuseError, "motif"):
            annuler_reglement(regle.pk, "  ", self.moi)
        with self.assertRaisesMessage(ReglementRefuseError, "introuvable"):
            annuler_reglement(0, "x", self.moi)

    def test_after_a_cancellation_the_installment_can_be_paid_again(self):
        echeance = self.echeance("100.00")
        regle = self.regler(echeance, Decimal("100.00"), "k1").mouvement
        annuler_reglement(regle.pk, "mauvais compte", self.moi)
        self.regler(echeance, Decimal("100.00"), "k2")
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("100.00"))

    def test_cancelling_the_whole_total_cancels_every_active_line_and_the_pre_journal_balance(self):
        echeance = self.echeance("500.00", "120.00")           # 120 € réglés AVANT l'existence du journal
        self.regler(echeance, Decimal("80.00"), "k1")
        lignes = annuler_cumul(echeance.pk, self.moi)
        rafraichie = self.rafraichi(echeance)
        self.assertEqual((rafraichie.montant_regle, rafraichie.date_dernier_reglement), (Decimal("0.00"), None))
        self.assertEqual(sorted(ligne.montant for ligne in lignes), [Decimal("80.00"), Decimal("120.00")])
        self.assertEqual(rapprocher(self.moi), ())
        with self.assertRaisesMessage(ReglementRefuseError, "Aucun règlement"):
            annuler_cumul(echeance.pk, self.moi)


class RapprochementTests(Base):
    def test_a_consistent_installment_has_no_gap(self):
        echeance = self.echeance("500.00")
        self.regler(echeance, Decimal("100.00"), "k")
        self.assertEqual(rapprocher(self.moi), ())

    def test_a_balance_older_than_the_journal_is_reported_as_such_and_never_invented(self):
        echeance = self.echeance("500.00", "200.00")
        (ecart,) = rapprocher(self.moi)
        self.assertEqual((ecart.echeance, ecart.cumul, ecart.journal, ecart.nature), (echeance, Decimal("200.00"), Decimal("0"), "anterieur"))
        self.assertEqual(MouvementLoyer.objects.count(), 0)

    def test_a_total_that_disagrees_with_existing_lines_is_a_real_gap(self):
        echeance = self.echeance("500.00")
        self.regler(echeance, Decimal("100.00"), "k")
        EcheanceLoyer.objects.filter(pk=echeance.pk).update(montant_regle=Decimal("150.00"))
        (ecart,) = rapprocher(self.moi)
        self.assertEqual((ecart.nature, ecart.cumul, ecart.journal), ("ecart", Decimal("150.00"), Decimal("100.00")))

    def test_only_the_perimeter_is_examined(self):
        make(EcheanceLoyer, self.etranger, bail=self.bail(owner=self.etranger), numero=1, montant=Decimal("9"), montant_regle=Decimal("9"),
             date_echeance=jour(1, 1))
        self.assertEqual(rapprocher(self.moi), ())
        self.assertEqual(len(rapprocher(self.etranger)), 1)


class ReleveTests(Base):
    def test_every_figure_is_explained_by_its_lines(self):
        echeance = self.echeance("1000.00")
        a = self.regler(echeance, Decimal("300.10"), "a", jour(12, 2)).mouvement
        b = self.regler(echeance, Decimal("200.00"), "b", jour(12, 5)).mouvement
        annuler_reglement(b.pk, "erreur", self.moi)
        self.regler(echeance, Decimal("0.20"), "c", jour(11, 30))     # hors période
        resultat = releve(self.moi, jour(12, 1), jour(12, 31))
        self.assertEqual((resultat.encaisse, resultat.annule, resultat.net),
                         (Decimal("500.10"), Decimal("200.00"), Decimal("300.10")))
        self.assertEqual({ligne.pk for ligne in resultat.lignes}, {a.pk, b.pk, MouvementLoyer.objects.get(annule=b).pk})
        self.assertEqual(resultat.net, sum((l.montant if l.sens == MouvementLoyer.REGLEMENT else -l.montant for l in resultat.lignes), Decimal("0")))

    def test_an_empty_period_is_zero_and_an_inverted_period_is_refused(self):
        resultat = releve(self.moi, jour(1, 1), jour(1, 31))
        self.assertEqual((resultat.encaisse, resultat.annule, resultat.net, resultat.lignes), (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), ()))
        with self.assertRaises(ReglementRefuseError):
            releve(self.moi, jour(2, 1), jour(1, 1))

    def test_another_agency_never_appears(self):
        bail = self.bail(owner=self.etranger)
        echeance = make(EcheanceLoyer, self.etranger, bail=bail, numero=1, montant=Decimal("100"), date_echeance=jour(1, 1))
        enregistrer_reglement(echeance.pk, Decimal("100"), jour(12, 2), "k", self.etranger, AUJOURDHUI)
        self.assertEqual(releve(self.moi, jour(12, 1), jour(12, 31)).lignes, ())


class VuesTests(Base):
    def test_the_payment_screen_records_a_line_and_a_double_submission_pays_once(self):
        from django.urls import reverse
        echeance = self.echeance("500.00")
        self.client.force_login(self.moi)
        page = self.client.get(reverse("enregistrer_reglement", args=[echeance.pk]))
        cle = page.context["cle_idempotence"]
        donnees = {"montant": "100.00", "date_reglement": "2026-12-01", "cle_idempotence": cle}
        for _ in range(2):
            self.client.post(reverse("enregistrer_reglement", args=[echeance.pk]), donnees)
        self.assertEqual((self.rafraichi(echeance).montant_regle, MouvementLoyer.objects.count()), (Decimal("100.00"), 1))

    def test_a_reader_and_another_agency_cannot_record_a_payment(self):
        from django.urls import reverse
        echeance = self.echeance("500.00")
        for user, attendu in ((self.lecteur, {302, 403}), (self.etranger, {404})):
            self.client.force_login(user)
            reponse = self.client.post(reverse("enregistrer_reglement", args=[echeance.pk]),
                                       {"montant": "10.00", "cle_idempotence": "x"})
            self.assertIn(reponse.status_code, attendu, user.username)
        self.assertEqual(MouvementLoyer.objects.count(), 0)

    def test_the_cancel_screen_goes_through_the_journal(self):
        from django.urls import reverse
        echeance = self.echeance("500.00")
        self.regler(echeance, Decimal("100.00"), "k")
        gerant = self.etranger
        gerant.membre.organisation, gerant.membre.role = self.agence, "gerant"
        gerant.membre.save()
        self.client.force_login(gerant)
        self.client.post(reverse("supprimer_reglement", args=[echeance.pk]))
        self.assertEqual((self.rafraichi(echeance).montant_regle, MouvementLoyer.objects.count()), (Decimal("0.00"), 2))


class ConcurrenceTests(TransactionTestCase):
    """Le verrou de ligne n'existe pas sous SQLite (une seule écriture à la fois) : ce test ne prouve la concurrence que sur PostgreSQL (CI).

    Les données doivent être VALIDÉES (TransactionTestCase) : dans la transaction d'un TestCase, les connexions des fils ne les verraient pas
    et les deux règlements seraient refusés pour une tout autre raison que le verrou."""

    def _fixture_teardown(self):
        # Le nettoyage habituel vide aussi le journal d'audit, que PostgreSQL protège (table en ajout seul) : il échouerait.
        pass

    agence = None

    def tearDown(self):
        if self.agence is not None:
            # Clés étrangères PROTECT et journal de règlements immuable : suppression brute, dans l'ordre ; l'audit n'est jamais supprimé.
            supprimer_brut(MouvementLoyer.objects.filter(organisation=self.agence), EcheanceLoyer.objects.filter(organisation=self.agence),
                           FICHE_CONTRAT_BAIL_locat.objects.filter(organisation=self.agence))
            Organisation.objects.filter(pk=self.agence.pk).delete()   # emporte en cascade les membres

    def test_parallel_payments_with_distinct_keys_never_overpay(self):
        if connection.vendor != "postgresql":
            self.skipTest("verrou de ligne : PostgreSQL uniquement (exécuté en CI)")
        self.agence = Organisation.objects.create(nom=f"Agence concurrence {uuid.uuid4().hex[:8]}")
        gerante = membre(f"conc-{uuid.uuid4().hex[:8]}", self.agence)
        bail = make(FICHE_CONTRAT_BAIL_locat, gerante, adresse_du_bien="12 rue des Lilas")
        echeance = make(EcheanceLoyer, gerante, bail=bail, numero=1, montant=Decimal("100.00"), montant_regle=Decimal("0.00"),
                        date_echeance=jour(1, 1))
        erreurs, autres = [], []

        def travail(cle):
            try:
                enregistrer_reglement(echeance.pk, Decimal("60.00"), jour(12, 10), cle, gerante, AUJOURDHUI)
            except ReglementRefuseError as erreur:
                erreurs.append(erreur)
            except Exception as erreur:  # noqa: BLE001 - toute autre panne d'un fil doit faire échouer le test, pas disparaître
                autres.append(erreur)
            finally:
                connection.close()

        fils = [threading.Thread(target=travail, args=(f"k{i}",)) for i in range(2)]
        [fil.start() for fil in fils]
        [fil.join() for fil in fils]
        echeance.refresh_from_db()
        self.assertEqual(autres, [], "un fil a échoué pour une autre raison qu'un refus métier")
        self.assertEqual((len(erreurs), echeance.montant_regle), (1, Decimal("60.00")))


class PanneDeBaseTests(Base):
    """Une panne de base pendant l'écriture : message clair, erreur journalisée, aucun règlement à moitié enregistré, aucun détail technique affiché."""

    def test_a_database_failure_while_recording_keeps_the_form_logs_and_changes_nothing(self):
        from unittest import mock

        from django.db import DatabaseError
        from django.urls import reverse
        echeance = self.echeance("500.00")
        self.client.force_login(self.moi)
        with mock.patch("md_locative.views.enregistrer_reglement_du_journal", side_effect=DatabaseError("panne-secrete")), \
                self.assertLogs("md_locative.views", level="ERROR"):
            reponse = self.client.post(reverse("enregistrer_reglement", args=[echeance.pk]),
                                       {"montant": "10.00", "cle_idempotence": "k"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "pas pu être enregistré")
        self.assertNotContains(reponse, "panne-secrete")
        self.assertEqual((self.rafraichi(echeance).montant_regle, MouvementLoyer.objects.count()), (Decimal("0.00"), 0))

    def test_a_database_failure_while_cancelling_redirects_with_a_message_and_logs(self):
        from unittest import mock

        from django.db import DatabaseError
        from django.urls import reverse
        echeance = self.echeance("500.00")
        self.regler(echeance, Decimal("100.00"), "k")
        gerant = self.etranger
        gerant.membre.organisation, gerant.membre.role = self.agence, "gerant"
        gerant.membre.save()
        self.client.force_login(gerant)
        with mock.patch("md_locative.views.annuler_cumul", side_effect=DatabaseError("panne-secrete")), \
                self.assertLogs("md_locative.views", level="ERROR"):
            reponse = self.client.post(reverse("supprimer_reglement", args=[echeance.pk]), follow=True)
        self.assertContains(reponse, "pas pu être annulé")
        self.assertNotContains(reponse, "panne-secrete")
        self.assertEqual(self.rafraichi(echeance).montant_regle, Decimal("100.00"))


class PerimetreDesServicesTests(Base):
    """Revue indépendante (constat 7) : les services eux-mêmes refusent une échéance ou un mouvement d'une autre agence, sans compter sur la vue."""

    def test_another_agency_cannot_record_or_cancel_on_my_installment(self):
        echeance = self.echeance("500.00")
        mouvement = self.regler(echeance, Decimal("100.00"), "k").mouvement
        with self.assertRaisesMessage(ReglementRefuseError, "introuvable"):
            enregistrer_reglement(echeance.pk, Decimal("10"), jour(12, 1), "intrus", self.etranger, AUJOURDHUI)
        with self.assertRaisesMessage(ReglementRefuseError, "introuvable"):
            annuler_reglement(mouvement.pk, "intrus", self.etranger)
        with self.assertRaisesMessage(ReglementRefuseError, "introuvable"):
            annuler_cumul(echeance.pk, self.etranger)
        self.assertEqual((self.rafraichi(echeance).montant_regle, MouvementLoyer.objects.count()), (Decimal("100.00"), 1))


class ReplayDansLaVueTests(Base):
    """Revue indépendante (constat 3) : un rejeu avec un autre montant n'affiche jamais un faux succès ; le service décide."""

    def poster(self, echeance, montant, cle):
        from django.urls import reverse
        return self.client.post(reverse("enregistrer_reglement", args=[echeance.pk]),
                                {"montant": montant, "date_reglement": "2026-12-01", "cle_idempotence": cle}, follow=True)

    def test_a_replayed_key_with_another_amount_is_an_error_not_a_success(self):
        echeance = self.echeance("500.00")
        self.client.force_login(self.moi)
        self.assertContains(self.poster(echeance, "100.00", "cle-1"), "Règlement enregistré")
        reponse = self.poster(echeance, "90.00", "cle-1")
        self.assertNotContains(reponse, "déjà enregistré")
        self.assertContains(reponse, "clé")
        self.assertEqual((self.rafraichi(echeance).montant_regle, MouvementLoyer.objects.count()), (Decimal("100.00"), 1))

    def test_replaying_the_payment_that_settled_the_installment_is_still_a_clean_replay(self):
        echeance = self.echeance("100.00")
        self.client.force_login(self.moi)
        self.poster(echeance, "100.00", "cle-2")
        self.assertContains(self.poster(echeance, "100.00", "cle-2"), "déjà enregistré")
        self.assertEqual(MouvementLoyer.objects.count(), 1)

    def test_an_oversized_client_key_is_replaced_not_stored(self):
        echeance = self.echeance("500.00")
        self.client.force_login(self.moi)
        self.poster(echeance, "10.00", "x" * 300)
        self.assertTrue(all(len(m.cle_idempotence) <= 100 for m in MouvementLoyer.objects.all()))
