"""Lot L7 : courbe des encaissements par mois, calculée UNIQUEMENT à partir du journal réel des règlements (règlements − annulations), jamais
d'une estimation. Aucun delta, objectif ni tendance. Absente quand le journal est vide ou que le compte ne peut pas lire."""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from annonces.encaissements import MOIS_AFFICHES, encaissements_par_mois
from core.models import Membre, Role
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, MouvementLoyer

AUJOURDHUI = date(2026, 12, 6)


class EncaissementsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("enc", "enc@example.com", "x")
        Membre.objects.filter(user=self.user).update(role=Role.GERANT)
        bail = FICHE_CONTRAT_BAIL_locat.objects.create(user=self.user, designation="B", date_debut=date(2026, 1, 1), loyer_mensuel=Decimal("100"))
        self.echeance = EcheanceLoyer.objects.create(user=self.user, bail=bail, numero=1, date_echeance=date(2026, 11, 1), montant=Decimal("100"))

    def mouvement(self, sens, montant, jour, user=None, cle=""):
        return MouvementLoyer.objects.create(user=user or self.user, echeance=self.echeance, sens=sens, montant=Decimal(montant), date_valeur=jour,
                                             saisi_par=self.user, cle_idempotence=cle)

    def test_nothing_is_returned_without_any_movement(self):
        self.assertEqual(encaissements_par_mois(self.user, AUJOURDHUI), ())

    def test_payments_minus_cancellations_are_summed_per_month_over_a_fixed_window_oldest_first(self):
        self.mouvement(MouvementLoyer.REGLEMENT, "100.00", date(2026, 11, 5), cle="a")
        self.mouvement(MouvementLoyer.REGLEMENT, "50.00", date(2026, 11, 20), cle="b")
        self.mouvement(MouvementLoyer.ANNULATION, "30.00", date(2026, 11, 25), cle="c")
        self.mouvement(MouvementLoyer.REGLEMENT, "70.00", date(2026, 9, 2), cle="d")
        lignes = encaissements_par_mois(self.user, AUJOURDHUI)
        self.assertEqual(len(lignes), MOIS_AFFICHES)
        self.assertEqual([ligne.mois for ligne in lignes][-1], date(2026, 12, 1))
        self.assertEqual([ligne.mois for ligne in lignes][0], date(2026, 7, 1))
        par_mois = {ligne.mois: ligne.montant for ligne in lignes}
        self.assertEqual(par_mois[date(2026, 11, 1)], Decimal("120.00"))
        self.assertEqual(par_mois[date(2026, 9, 1)], Decimal("70.00"))
        self.assertEqual(par_mois[date(2026, 10, 1)], Decimal("0.00"))      # un mois sans mouvement vaut zéro, pas un trou inventé

    def test_the_bar_width_is_proportional_to_the_largest_month_and_never_negative(self):
        self.mouvement(MouvementLoyer.REGLEMENT, "200.00", date(2026, 11, 5), cle="a")
        self.mouvement(MouvementLoyer.REGLEMENT, "100.00", date(2026, 10, 5), cle="b")
        self.mouvement(MouvementLoyer.ANNULATION, "10.00", date(2026, 8, 5), cle="c")
        largeurs = {ligne.mois: ligne.largeur for ligne in encaissements_par_mois(self.user, AUJOURDHUI)}
        self.assertEqual((largeurs[date(2026, 11, 1)], largeurs[date(2026, 10, 1)], largeurs[date(2026, 8, 1)]), (100, 50, 0))

    def test_movements_outside_the_window_and_of_another_agency_are_ignored(self):
        autre = User.objects.create_user("autre-enc", "autre-enc@example.com", "x")
        Membre.objects.filter(user=autre).update(role=Role.GERANT)
        self.mouvement(MouvementLoyer.REGLEMENT, "999.00", date(2026, 1, 5), cle="vieux")
        self.mouvement(MouvementLoyer.REGLEMENT, "888.00", date(2026, 11, 5), user=autre, cle="autre")
        self.assertEqual(encaissements_par_mois(self.user, AUJOURDHUI), ())

    def test_a_user_who_cannot_read_gets_nothing(self):
        Membre.objects.filter(user=self.user).delete()
        self.assertEqual(encaissements_par_mois(self.user, AUJOURDHUI), ())

    def test_the_dashboard_shows_an_accessible_table_with_bars_and_no_trend_claim(self):
        self.mouvement(MouvementLoyer.REGLEMENT, "100.00", date.today(), cle="a")
        self.client.force_login(self.user)
        html = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn('id="titre-encaissements"', html)
        bloc = html[html.index('id="titre-encaissements"'):]
        bloc = bloc[:bloc.index("</section>")]
        self.assertIn("<table", bloc)
        self.assertIn("<caption", bloc)
        self.assertIn("100,00", bloc.replace(".", ","))
        for mot in ("tendance", "objectif", "%", "hausse", "baisse"):
            self.assertNotIn(mot, bloc.lower().replace("width: ", "").replace("--largeur", ""))

    def test_the_dashboard_has_no_chart_when_nothing_was_collected(self):
        self.client.force_login(self.user)
        self.assertNotIn("titre-encaissements", self.client.get(reverse("index_annones")).content.decode())
