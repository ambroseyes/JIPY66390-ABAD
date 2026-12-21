"""L1 pilote, INV-14 : interrogation en français à intentions BORNÉES — chaque réponse est calculée par les services métier, jamais devinée.

Quatre intentions reconnues (loyers impayés, solde d'un bail, pourquoi ce solde, relances à relire) ; tout le reste reçoit un refus honnête qui liste
ce qui est compris (mode guidé : aucun fournisseur de langage libre n'est configuré). Lecture seule, périmètre d'agence.
"""
import datetime
from decimal import Decimal

from django.urls import reverse

from md_locative import relance_assistee
from md_locative.models import EcheanceLoyer
from md_locative.questions import INTENTIONS, repondre
from md_locative.reglements import enregistrer_reglement
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

AUJOURDHUI = datetime.date(2026, 12, 15)


class BaseQuestions(BaseGraphe):
    def setUp(self):
        super().setUp()
        relance_assistee.enregistrer_si_absente()
        self.bail_a = self.bail(designation="Bail Lilas")
        self.echeance = make(EcheanceLoyer, self.moi, bail=self.bail_a, numero=1, montant=Decimal("1250.00"), montant_regle=Decimal("0.00"),
                             date_echeance=jour(11, 1))
        enregistrer_reglement(self.echeance.pk, Decimal("800.00"), jour(11, 5), "banque-001", self.moi, AUJOURDHUI)

    def demander(self, texte, user=None):
        return repondre(user or self.moi, texte, AUJOURDHUI)


class IntentionsTests(BaseQuestions):
    def test_unpaid_rents_are_listed_with_the_total_calculated(self):
        r = self.demander("Quels sont les loyers impayés ?")
        self.assertEqual(r.intention, "impayes")
        self.assertIn("450,00", r.texte)
        self.assertEqual(r.lignes[0].url, reverse("solde_loyer", args=[self.echeance.pk]))

    def test_the_balance_of_a_named_lease_is_read_from_the_journal(self):
        r = self.demander("Quel est le solde du bail Lilas ?")
        self.assertEqual(r.intention, "solde_bail")
        self.assertIn("450,00", r.texte)

    def test_why_this_balance_points_to_the_calculated_explanation(self):
        r = self.demander("Pourquoi le solde du bail « Bail Lilas » a changé ?")
        self.assertEqual(r.intention, "pourquoi_solde")
        self.assertEqual(r.lignes[0].url, reverse("solde_loyer", args=[self.echeance.pk]))

    def test_a_precise_due_date_number_is_honoured(self):
        autre = make(EcheanceLoyer, self.moi, bail=self.bail_a, numero=2, montant=Decimal("1250.00"), montant_regle=Decimal("0.00"), date_echeance=jour(12, 1))
        r = self.demander("pourquoi ce solde du bail Lilas échéance n°2")
        self.assertEqual(r.lignes[0].url, reverse("solde_loyer", args=[autre.pk]))

    def test_reminders_to_review_are_counted_without_sending_anything(self):
        relance_assistee.preparer(self.moi, self.echeance.pk, 1, AUJOURDHUI)
        r = self.demander("relances à valider")
        self.assertEqual(r.intention, "relances")
        self.assertIn("1 ", r.texte)

    def test_an_unknown_lease_is_said_so_and_never_guessed(self):
        r = self.demander("solde du bail Inexistant")
        self.assertFalse(r.comprise)
        self.assertIn("aucun bail", r.texte.lower())

    def test_an_unsupported_question_gets_an_honest_refusal_listing_what_is_understood(self):
        r = self.demander("Quelle est la météo de demain ?")
        self.assertFalse(r.comprise)
        for intention in INTENTIONS:
            self.assertIn(intention.exemple, r.texte)

    def test_an_empty_or_huge_question_is_refused(self):
        self.assertFalse(self.demander("   ").comprise)
        self.assertFalse(self.demander("x" * 5000).comprise)

    def test_another_agency_sees_neither_the_lease_nor_the_amounts(self):
        r = self.demander("solde du bail Lilas", user=self.etranger)
        self.assertFalse(r.comprise)
        self.assertNotIn("450", r.texte)
        self.assertEqual(self.demander("loyers impayés", user=self.etranger).lignes, ())

    def test_the_question_is_not_an_order(self):
        self.demander("envoie la relance du bail Lilas")
        from md_locative.models import RelanceLoyer
        self.assertEqual(RelanceLoyer.objects.count(), 0)


class VueTests(BaseQuestions):
    def test_the_page_answers_and_offers_guided_questions(self):
        self.client.force_login(self.moi)
        contenu = self.client.get(reverse("questions_loyers"), {"q": "loyers impayés"}).content.decode()
        self.assertIn("450,00", contenu)
        self.assertIn("Questions possibles", contenu)

    def test_the_page_without_question_shows_only_the_guide(self):
        self.client.force_login(self.moi)
        reponse = self.client.get(reverse("questions_loyers"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("450,00", reponse.content.decode())

    def test_another_agency_gets_no_amount(self):
        self.client.force_login(self.etranger)
        self.assertNotIn("450,00", self.client.get(reverse("questions_loyers"), {"q": "loyers impayés"}).content.decode())

    def test_anonymous_is_sent_to_the_login_and_post_is_refused(self):
        self.assertEqual(self.client.get(reverse("questions_loyers")).status_code, 302)
        self.client.force_login(self.moi)
        self.assertEqual(self.client.post(reverse("questions_loyers")).status_code, 405)
