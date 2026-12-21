"""D-SAAS-2 (décision du 2026-12-02) : l'essai par défaut dure 45 jours pour TOUTES les agences, et une fois les 45 jours écoulés sans abonnement actif,
l'accès aux écrans métier est FERMÉ (402), jamais réduit à la lecture. Les données ne sont jamais modifiées ni supprimées : une réactivation par l'exploitant rend tout.

Une agence sans abonnement n'est plus « servie sans limite » : elle bénéficie d'un essai implicite de 45 jours, compté depuis la date la plus récente entre sa création
et le début de la politique (`ABONNEMENTS_ESSAI_DEPUIS`), pour qu'aucune agence existante ne soit fermée le jour du déploiement.
"""
import datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from abonnements.models import Abonnement, Plan
from abonnements.services import BLOQUE, COMPLET, ESSAI_JOURS_PAR_DEFAUT, LECTURE, niveau_d_acces
from core.models import Membre, Organisation, Role

DEPART = datetime.date(2026, 12, 2)


def jour(n):
    return DEPART + datetime.timedelta(days=n)


class ConstantesTests(TestCase):
    def test_the_default_trial_is_45_days_everywhere(self):
        self.assertEqual(ESSAI_JOURS_PAR_DEFAUT, 45)
        self.assertEqual(Plan._meta.get_field("essai_jours").default, 45)


@override_settings(ABONNEMENTS_ESSAI_DEPUIS=DEPART)
class NiveauSansAbonnementTests(TestCase):
    def niveau(self, cree_le, aujourd_hui):
        return niveau_d_acces(None, aujourd_hui, cree_le=cree_le)

    def test_a_recent_agency_has_full_access_for_45_days_then_is_blocked(self):
        self.assertEqual(self.niveau(jour(0), jour(45)), COMPLET)
        self.assertEqual(self.niveau(jour(0), jour(46)), BLOQUE)

    def test_an_old_agency_is_counted_from_the_start_of_the_policy_not_from_its_creation(self):
        ancienne = jour(-400)
        self.assertEqual(self.niveau(ancienne, jour(1)), COMPLET)
        self.assertEqual(self.niveau(ancienne, jour(45)), COMPLET)
        self.assertEqual(self.niveau(ancienne, jour(46)), BLOQUE)

    def test_an_agency_created_after_the_policy_start_is_counted_from_its_creation(self):
        self.assertEqual(self.niveau(jour(10), jour(55)), COMPLET)
        self.assertEqual(self.niveau(jour(10), jour(56)), BLOQUE)

    def test_without_a_known_creation_date_nothing_is_closed(self):
        self.assertEqual(niveau_d_acces(None, jour(999)), COMPLET)


class NiveauAvecAbonnementTests(TestCase):
    def abonnement(self, statut, essai_fin=None):
        return Abonnement(statut=statut, essai_fin=essai_fin)

    def test_a_trial_in_progress_is_full_and_an_expired_trial_is_blocked_not_read_only(self):
        essai = self.abonnement(Abonnement.ESSAI, jour(45))
        self.assertEqual(niveau_d_acces(essai, jour(45)), COMPLET)
        self.assertEqual(niveau_d_acces(essai, jour(46)), BLOQUE)

    def test_the_other_statuses_keep_their_rules(self):
        self.assertEqual(niveau_d_acces(self.abonnement(Abonnement.ACTIF), jour(999)), COMPLET)
        self.assertEqual(niveau_d_acces(self.abonnement(Abonnement.SUSPENDU), jour(0)), LECTURE)
        self.assertEqual(niveau_d_acces(self.abonnement(Abonnement.RESILIE), jour(0)), LECTURE)


@override_settings(ABONNEMENTS_ESSAI_DEPUIS=DEPART)
class EcransFermesApresLEssaiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("gerante", "g@x.fr", "x")
        self.agence = Organisation.objects.get(membres__user=self.user)
        Membre.objects.filter(user=self.user).update(role=Role.GERANT)
        self.client.force_login(self.user)

    def aller(self, aujourd_hui):
        from unittest import mock
        with mock.patch("abonnements.middleware.timezone.localdate", return_value=aujourd_hui):
            return self.client.get(reverse("grand_livre"))

    def test_the_screens_answer_during_the_trial_and_close_after_45_days_with_a_clear_message(self):
        Organisation.objects.filter(pk=self.agence.pk).update(cree_le=datetime.datetime.combine(DEPART, datetime.time(9), tzinfo=datetime.UTC))
        self.assertEqual(self.aller(jour(45)).status_code, 200)
        reponse = self.aller(jour(46))
        self.assertContains(reponse, "45 jours", status_code=402)

    def test_nothing_is_deleted_when_the_access_closes_and_a_subscription_reopens_it(self):
        Organisation.objects.filter(pk=self.agence.pk).update(cree_le=datetime.datetime.combine(DEPART, datetime.time(9), tzinfo=datetime.UTC))
        self.assertEqual(self.aller(jour(60)).status_code, 402)
        self.assertTrue(Organisation.objects.filter(pk=self.agence.pk).exists())
        plan = Plan.objects.create(code="p", nom="P", prix_mensuel=Decimal("10"))
        Abonnement.objects.create(organisation=self.agence, plan=plan, statut=Abonnement.ACTIF, debut=jour(60))
        self.assertEqual(self.aller(jour(61)).status_code, 200)


class GraceApresImpayeTests(TestCase):
    """Proposition adoptée (D-SAAS-1) : 15 jours de grâce après un impayé, puis lecture seule. Jamais fermé, jamais supprimé."""

    def impaye(self):
        return Abonnement(statut=Abonnement.IMPAYE)

    def test_the_grace_period_is_15_days_then_read_only(self):
        from abonnements.services import DELAI_GRACE_IMPAYE_JOURS
        self.assertEqual(DELAI_GRACE_IMPAYE_JOURS, 15)
        self.assertEqual(niveau_d_acces(self.impaye(), jour(15), impaye_depuis=jour(0)), COMPLET)
        self.assertEqual(niveau_d_acces(self.impaye(), jour(16), impaye_depuis=jour(0)), LECTURE)

    def test_without_a_known_start_nothing_is_restricted(self):
        self.assertEqual(niveau_d_acces(self.impaye(), jour(999)), COMPLET)

    def test_a_payment_during_or_after_the_grace_period_reactivates(self):
        from abonnements.paiement import NotificationPaiement, confirmer_paiement
        agence = Organisation.objects.create(nom="G")
        plan = Plan.objects.create(code="g", nom="G", prix_mensuel=Decimal("10"))
        abonnement = Abonnement.objects.create(organisation=agence, plan=plan, statut=Abonnement.IMPAYE, debut=jour(-60))
        confirmer_paiement(NotificationPaiement("pay_g", abonnement.pk, Decimal("10"), "EUR"), "signe")
        abonnement.refresh_from_db()
        self.assertEqual(niveau_d_acces(abonnement, jour(200), impaye_depuis=jour(-30)), COMPLET)
