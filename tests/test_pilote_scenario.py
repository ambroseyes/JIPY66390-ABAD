"""L1 pilote : scénario de preuve du mandat, de bout en bout.

Échéance fictive de 1 250 € ; 800 € reçus -> solde 450 € ; même mouvement réimporté -> rien ne change ; second mouvement distinct de 450 € -> échéance soldée et
relance préparée bloquée ; un utilisateur d'une autre agence ne voit ni solde, ni pièce, ni export. Depuis les priorités : détail justifié en 2 actions.
"""
import datetime
import re
from decimal import Decimal
from unittest import mock

from django.urls import reverse

from md_locative import relance_assistee
from md_locative.models import EcheanceLoyer, MouvementLoyer, RelanceLoyer
from md_locative.reglements import enregistrer_reglement
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

AUJOURDHUI = datetime.date(2026, 12, 15)


class ScenarioPilote(BaseGraphe):
    def setUp(self):
        super().setUp()
        relance_assistee.enregistrer_si_absente()
        self.echeance = make(EcheanceLoyer, self.moi, bail=self.bail(), numero=1, montant=Decimal("1250.00"), montant_regle=Decimal("0.00"),
                             date_echeance=jour(11, 1))
        horloge = mock.patch("django.utils.timezone.localdate", return_value=AUJOURDHUI)
        horloge.start()
        self.addCleanup(horloge.stop)

    def regler(self, montant, cle):
        return enregistrer_reglement(self.echeance.pk, Decimal(montant), jour(12, 5), cle, self.moi, AUJOURDHUI)

    def reste(self):
        self.echeance.refresh_from_db()
        return self.echeance.reste_a_payer

    def test_the_whole_proof_scenario(self):
        self.regler("800.00", "banque-001")
        self.assertEqual(self.reste(), Decimal("450.00"))
        relance, _ = relance_assistee.preparer(self.moi, self.echeance.pk, 1, AUJOURDHUI)
        rejoue = self.regler("800.00", "banque-001")
        self.assertTrue(rejoue.rejoue)
        self.assertEqual((self.reste(), MouvementLoyer.objects.count()), (Decimal("450.00"), 1))
        self.regler("450.00", "banque-002")
        self.assertEqual(self.reste(), Decimal("0.00"))
        self.assertEqual(self.echeance.statut(AUJOURDHUI), EcheanceLoyer.STATUT_REGLE)
        with self.assertRaises(relance_assistee.RelanceAssisteeRefusee):
            relance_assistee.confirmer(self.moi, relance.pk, AUJOURDHUI)
        relance.refresh_from_db()
        self.assertIsNotNone(relance.invalidee_le)
        self.assertIsNone(relance.validee_le)

    def test_another_agency_sees_no_balance_no_piece_and_no_export(self):
        self.regler("800.00", "banque-001")
        self.client.force_login(self.etranger)
        parametres = {"debut": "2026-01-01", "fin": "2026-12-31"}
        pages = [reverse("solde_loyer", args=[self.echeance.pk]), reverse("graphe_bien", args=[self.bien.pk])]
        for url in pages:
            self.assertEqual(self.client.get(url).status_code, 404, url)
        for nom in ("releve_reglements_csv", "releve_reglements_xlsx"):
            reponse = self.client.get(reverse(nom), parametres)
            contenu = b"".join(reponse.streaming_content) if reponse.streaming else reponse.content
            self.assertNotIn(b"banque-001", contenu)
            self.assertNotIn(b"800", contenu)
        for nom in ("releve_reglements", "rapprochement_reglements", "tresorerie_previsionnelle", "liste_relances"):
            html = self.client.get(reverse(nom), parametres).content.decode()
            self.assertNotIn("800,00", html, nom)
            self.assertNotIn("450,00", html, nom)

    def test_the_justified_detail_is_two_actions_from_the_priorities(self):
        self.regler("800.00", "banque-001")
        self.client.force_login(self.moi)
        accueil = self.client.get(reverse("index_annones")).content.decode()      # action 0 : la page des priorités
        self.assertIn(reverse("liste_relances"), accueil)
        relances = self.client.get(reverse("liste_relances")).content.decode()     # action 1 : « Préparer les relances »
        lien = re.search(r'href="([^"]*/solde/)"', relances).group(1)
        detail = self.client.get(lien)                                             # action 2 : « Pourquoi ce solde ? »
        self.assertContains(detail, "banque-001")
        self.assertContains(detail, "450,00")
        self.assertEqual(lien, reverse("solde_loyer", args=[self.echeance.pk]))
        self.assertEqual(RelanceLoyer.objects.count(), 0)
