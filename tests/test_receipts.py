"""P6.4 : quittances de loyer. Un PDF par mois ENTIÈREMENT réglé ; jamais pour un règlement partiel.

Hypothèses de départ (aucun entretien client, aucune validation juridique) : seule une échéance soldée donne une
quittance ; le détail loyer / charges est celui du moment de la génération de l'échéance ; chaque quittance porte la
mention que son contenu n'a pas été validé juridiquement ; le numéro est « référence du bail / numéro d'échéance ».
"""
import datetime
import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_locative.loyers import generer_echeances
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat
from md_locative.quittances import (LARGEUR_UTILE, MENTION_JURIDIQUE, QuittanceImpossibleError, contenu_quittance,
                                    euros, nettoyer, pdf_quittance, decouper)

TODAY = datetime.date.today()
D = datetime.date
ISSUE_DATE = D(2026, 2, 3)
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def lease(owner, who, reference="BAIL-A", owner_record=None, address="12 rue de l'Exemple, 75000 Paris", **extra):
    return FICHE_CONTRAT_BAIL_locat.objects.create(
        user=owner, designation=reference, locataire=who, proprietaire=owner_record, date_debut=D(2026, 1, 15),
        date_fin=D(2026, 6, 30), loyer_mensuel=Decimal("600.00"), charges_mensuelles=Decimal("50.00"),
        adresse_du_bien=address, **extra)


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")        # gérante (agence A)
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")              # collaborateur (agence A)
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")              # lecture seule (agence A)
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")        # gérante (agence C)
        agency = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agency, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agency, role=Role.LECTURE_SEULE)
        self.camille = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Camille Martin")
        self.dina = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Dina Roux")
        self.sci = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="SCI Les Tilleuls", email="sci@exemple.test")
        self.bail = lease(self.alice, self.camille, owner_record=self.sci)
        generer_echeances(self.bail, aujourd_hui=D(2026, 3, 1))
        self.paid = self.bail.echeances_loyer.get(numero=1)                      # 15 janvier 2026, 650 €
        self.settle(self.paid, D(2026, 1, 16))

    def settle(self, echeance, date):
        EcheanceLoyer.objects.filter(pk=echeance.pk).update(montant_regle=echeance.montant, date_dernier_reglement=date)
        echeance.refresh_from_db()

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def url(self, echeance=None):
        return reverse("telecharger_quittance", args=[(echeance or self.paid).pk])


class AmountFormatTests(TestCase):
    def test_euros_use_french_formatting(self):
        cases = {Decimal("650"): "650,00 €", Decimal("1250.5"): "1 250,50 €", Decimal("0"): "0,00 €",
                 Decimal("1234567.891"): "1 234 567,89 €", Decimal("0.5"): "0,50 €"}
        for amount, expected in cases.items():
            with self.subTest(amount=amount):
                self.assertEqual(euros(amount), expected)


class TextSafetyTests(TestCase):
    def test_characters_outside_the_pdf_font_are_replaced_not_fatal(self):
        self.assertEqual(nettoyer("Łukasz"), "?ukasz")
        self.assertEqual(nettoyer("Ёлка"), "????")
        self.assertEqual(nettoyer("😀"), "?")
        self.assertEqual(nettoyer("Élodie Müller € 50"), "Élodie Müller € 50")

    def test_control_characters_are_removed_and_text_is_one_line(self):
        self.assertEqual(nettoyer("A\r\nB\tC\x00D"), "A B C D")

    def test_long_text_is_wrapped_within_the_usable_width(self):
        lines = decouper("mot " * 80, "Helvetica", 10, LARGEUR_UTILE)
        self.assertGreater(len(lines), 1)
        from reportlab.pdfbase.pdfmetrics import stringWidth
        for line in lines:
            self.assertLessEqual(stringWidth(line, "Helvetica", 10), LARGEUR_UTILE + 0.01)

    def test_a_single_endless_word_is_still_cut(self):
        lines = decouper("x" * 400, "Helvetica", 10, LARGEUR_UTILE)
        from reportlab.pdfbase.pdfmetrics import stringWidth
        self.assertTrue(all(stringWidth(line, "Helvetica", 10) <= LARGEUR_UTILE + 0.01 for line in lines))
        self.assertEqual("".join(lines), "x" * 400)


class ContentTests(Base):
    def lines(self, echeance=None, today=ISSUE_DATE):
        return contenu_quittance(echeance or self.paid, today)

    def text(self, **kwargs):
        return "\n".join(self.lines(**kwargs).lignes)

    def test_the_receipt_names_everyone_and_every_amount(self):
        text = self.text()
        for expected in ("QUITTANCE DE LOYER", "BAIL-A/1", "SCI Les Tilleuls", "Camille Martin",
                         "12 rue de l'Exemple, 75000 Paris", "janvier 2026", "15/01/2026", "16/01/2026",
                         "600,00 €", "50,00 €", "650,00 €", "03/02/2026"):
            with self.subTest(expected=expected):
                self.assertIn(expected, text)

    def test_co_tenants_are_named_after_the_main_tenant(self):
        self.bail.colocataires.add(self.dina)
        self.assertIn("Dina Roux", self.text())

    def test_the_legal_caveat_is_always_printed(self):
        self.assertIn(MENTION_JURIDIQUE, self.text())

    def test_every_month_name_is_correct_in_french(self):
        bail = lease(self.alice, self.camille, reference="B-ANNEE")
        for month in range(1, 13):
            echeance = EcheanceLoyer.objects.create(user=self.alice, bail=bail, numero=month, date_echeance=D(2026, month, 5),
                                                    montant=Decimal("650"), montant_regle=Decimal("650"),
                                                    date_dernier_reglement=D(2026, month, 6))
            with self.subTest(month=month):
                self.assertIn(f"{MOIS[month - 1]} 2026", self.text(echeance=echeance))

    def test_a_missing_owner_or_address_gets_a_visible_placeholder(self):
        bail = lease(self.alice, self.camille, reference="B-VIDE", address="")
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        echeance = bail.echeances_loyer.get(numero=1)
        self.settle(echeance, D(2026, 1, 16))
        text = self.text(echeance=echeance)
        self.assertIn("non renseigné", text)

    def test_the_breakdown_is_the_one_of_the_generation_not_the_current_lease(self):
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=self.bail.pk).update(loyer_mensuel=Decimal("900"))
        self.assertIn("600,00 €", self.text())
        self.assertNotIn("900,00 €", self.text())

    def test_a_legacy_rent_without_breakdown_prints_the_total_only_and_says_so(self):
        EcheanceLoyer.objects.filter(pk=self.paid.pk).update(loyer=None, charges=None)
        self.paid.refresh_from_db()
        text = self.text()
        self.assertIn("650,00 €", text)
        self.assertNotIn("600,00 €", text)
        self.assertIn("détail loyer / charges non conservé", text)

    def test_an_unpaid_or_partly_paid_month_has_no_receipt(self):
        unpaid = self.bail.echeances_loyer.get(numero=2)
        partial = self.bail.echeances_loyer.get(numero=3)
        EcheanceLoyer.objects.filter(pk=partial.pk).update(montant_regle=Decimal("100"), date_dernier_reglement=D(2026, 3, 1))
        partial.refresh_from_db()
        for echeance in (unpaid, partial):
            with self.subTest(numero=echeance.numero), self.assertRaises(QuittanceImpossibleError):
                contenu_quittance(echeance, D(2026, 3, 2))

    def test_hostile_text_is_printed_as_text_and_never_interpreted(self):
        hostile = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="<b>X</b> & (parenthèse) \\ %s {0}")
        bail = lease(self.alice, hostile, reference="B-HOSTILE")
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        echeance = bail.echeances_loyer.get(numero=1)
        self.settle(echeance, D(2026, 1, 16))
        self.assertIn("<b>X</b> & (parenthèse) \\ %s {0}", self.text(echeance=echeance))
        self.assertTrue(pdf_quittance(contenu_quittance(echeance, D(2026, 2, 3))).startswith(b"%PDF-"))


class PdfTests(Base):
    def test_the_pdf_is_well_formed_compressed_or_not(self):
        contenu = contenu_quittance(self.paid, D(2026, 2, 3))
        for compresse in (True, False):
            with self.subTest(compresse=compresse):
                pdf = pdf_quittance(contenu, comprime=compresse)
                self.assertTrue(pdf.startswith(b"%PDF-"))
                self.assertIn(b"%%EOF", pdf[-32:])

    def test_the_uncompressed_pdf_really_contains_the_text(self):
        pdf = pdf_quittance(contenu_quittance(self.paid, D(2026, 2, 3)), comprime=False)
        for expected in (b"QUITTANCE DE LOYER", b"BAIL-A/1", b"Camille Martin", b"650,00"):
            with self.subTest(expected=expected):
                self.assertIn(expected, pdf)

    def test_the_creation_date_of_the_pdf_is_the_real_one_not_a_fixed_placeholder(self):
        """Un rendu « invariant » écrirait le 1er janvier 2000 : trompeur sur un document financier."""
        pdf = pdf_quittance(contenu_quittance(self.paid, D(2026, 2, 3)), comprime=False)
        match = re.search(rb"/CreationDate \(D:(\d{4})", pdf)
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), datetime.date.today().year)

    def test_a_very_long_content_still_makes_one_valid_document(self):
        for index in range(60):
            FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name=f"Colocataire numéro {index} " + "Longnom" * 12)
        self.bail.colocataires.set(FICHE_LOCATAIRE_locat.objects.exclude(pk=self.camille.pk))
        pdf = pdf_quittance(contenu_quittance(self.paid, D(2026, 2, 3)))
        self.assertTrue(pdf.startswith(b"%PDF-"))


class DownloadTests(Base):
    def test_a_settled_month_downloads_as_a_pdf_attachment(self):
        response = self.as_user(self.alice).get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(response["Content-Disposition"], 'attachment; filename="quittance-bail-a-2026-01.pdf"')
        self.assertTrue(response.content.startswith(b"%PDF-"))

    def test_the_document_is_never_cached(self):
        cache = self.as_user(self.alice).get(self.url())["Cache-Control"]
        for directive in ("no-store", "private"):
            self.assertIn(directive, cache)

    def test_every_role_of_the_agency_can_download_and_another_agency_gets_a_404(self):
        for user in (self.alice, self.bob, self.lea):
            with self.subTest(user=user.username):
                self.assertEqual(self.as_user(user).get(self.url()).status_code, 200)
        self.assertEqual(self.as_user(self.carol).get(self.url()).status_code, 404)
        self.assertEqual(self.as_user(self.alice).get(reverse("telecharger_quittance", args=[10 ** 9])).status_code, 404)

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_only_get_is_accepted(self):
        self.assertEqual(self.as_user(self.alice).post(self.url()).status_code, 405)

    def test_an_unpaid_or_partly_paid_month_redirects_with_an_explanation(self):
        for numero, paid in ((2, Decimal("0")), (3, Decimal("100"))):
            echeance = self.bail.echeances_loyer.get(numero=numero)
            EcheanceLoyer.objects.filter(pk=echeance.pk).update(montant_regle=paid)
            with self.subTest(numero=numero):
                response = self.as_user(self.alice).get(self.url(echeance), follow=True)
                self.assertEqual(response.redirect_chain[-1][0], reverse("liste_loyers", args=[self.bail.pk]))
                self.assertContains(response, "entièrement réglé")

    def test_cancelling_the_payment_withdraws_the_right_to_a_receipt(self):
        self.as_user(self.alice).post(reverse("supprimer_reglement", args=[self.paid.pk]))
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_the_file_name_is_safe_whatever_the_reference(self):
        bail = lease(self.alice, self.camille, reference='Bail "é" /../x\r\nX-Evil: 1')
        generer_echeances(bail, aujourd_hui=D(2026, 3, 1))
        echeance = bail.echeances_loyer.get(numero=1)
        self.settle(echeance, D(2026, 1, 16))
        response = self.as_user(self.alice).get(self.url(echeance))
        self.assertEqual(response.status_code, 200)
        disposition = response["Content-Disposition"]
        self.assertRegex(disposition, r'^attachment; filename="[a-z0-9._-]+"$')
        self.assertNotIn("X-Evil", response.headers)

    def test_the_download_is_audited_without_personal_data(self):
        self.as_user(self.bob).get(self.url())
        event = AuditEvent.objects.get(action=Action.TELECHARGEMENT_DOCUMENT)
        self.assertEqual((event.objet_type, event.objet_id, event.acteur_id),
                         ("md_locative.echeanceloyer", str(self.paid.pk), self.bob.pk))
        self.assertEqual(event.details["type"], "quittance")
        self.assertNotIn("Camille", str(event.details))

    def test_a_refused_request_leaves_no_audit_event(self):
        self.as_user(self.carol).get(self.url())
        self.as_user(self.alice).get(self.url(self.bail.echeances_loyer.get(numero=2)))
        self.assertFalse(AuditEvent.objects.filter(action=Action.TELECHARGEMENT_DOCUMENT).exists())

    def test_the_schedule_page_offers_the_receipt_for_settled_months_only(self):
        page = self.as_user(self.alice).get(reverse("liste_loyers", args=[self.bail.pk]))
        self.assertContains(page, self.url())
        for echeance in self.bail.echeances_loyer.exclude(pk=self.paid.pk):
            self.assertNotContains(page, self.url(echeance))


class BreakdownStorageTests(Base):
    def test_generation_stores_rent_and_charges_separately(self):
        echeance = self.bail.echeances_loyer.get(numero=2)
        self.assertEqual((echeance.loyer, echeance.charges, echeance.montant),
                         (Decimal("600.00"), Decimal("50.00"), Decimal("650.00")))

    def test_the_database_refuses_a_total_that_is_not_rent_plus_charges(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EcheanceLoyer.objects.create(user=self.alice, bail=self.bail, numero=99, date_echeance=D(2027, 1, 1),
                                         montant=Decimal("700"), loyer=Decimal("600"), charges=Decimal("50"))

    def test_amounts_whose_binary_sum_is_inexact_are_still_accepted(self):
        EcheanceLoyer.objects.create(user=self.alice, bail=self.bail, numero=97, date_echeance=D(2027, 3, 1),
                                     montant=Decimal("650.30"), loyer=Decimal("600.10"), charges=Decimal("50.20"))
        EcheanceLoyer.objects.create(user=self.alice, bail=self.bail, numero=96, date_echeance=D(2027, 4, 1),
                                     montant=Decimal("0.30"), loyer=Decimal("0.10"), charges=Decimal("0.20"))

    def test_a_row_without_breakdown_is_accepted_for_old_data(self):
        EcheanceLoyer.objects.create(user=self.alice, bail=self.bail, numero=98, date_echeance=D(2027, 2, 1),
                                     montant=Decimal("700"))
