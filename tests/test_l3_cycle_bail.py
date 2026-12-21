"""L3, INV-06 : cycle de vie explicite du bail.

Étant donné un bail en vigueur / Quand une transition est demandée / Alors seule une transition permise, autorisée et conforme aux gardes est
écrite, avec une ligne immuable d'historique ; les autres sont refusées sans rien écrire.
"""
import datetime
from decimal import Decimal

from django.urls import reverse

from core.immuable import ImmuabiliteError
from core.machine import EtatSourceInvalide, GardeRefusee, PermissionRefusee
from core.models import EvenementMetier, Role
from md_locative import cycle_bail as cycle
from md_locative.models import HistoriqueBail
from tests.support_graphe import BaseGraphe, jour, membre


class BaseCycle(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.gerant = membre("gerant", self.agence, Role.GERANT)
        self.bail_a = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026), date_fin=jour(12, 31, 2026),
                                loyer_mensuel=Decimal("900.00"), charges_mensuelles=Decimal("50.00"), depot_garantie=Decimal("900.00"))

    def faire(self, nom, user=None, **donnees):
        return cycle.effectuer(user or self.moi, self.bail_a.pk, nom, **donnees)

    def recharger(self):
        self.bail_a.refresh_from_db()
        return self.bail_a

    def sortir(self):
        self.faire(cycle.SORTIE, date_effet=jour(6, 30), motif="Congé donné")


class TransitionsTests(BaseCycle):
    def test_an_amendment_changes_the_lease_and_keeps_before_and_after(self):
        self.faire(cycle.AVENANT, date_effet=jour(3, 1), motif="Travaux", loyer_mensuel=Decimal("950.00"))
        bail = self.recharger()
        ligne = bail.historique.get()
        self.assertEqual((bail.loyer_mensuel, bail.etat_cycle), (Decimal("950.00"), "en_vigueur"))
        self.assertEqual((ligne.avant["loyer_mensuel"], ligne.apres["loyer_mensuel"]), ("900.00", "950.00"))
        self.assertTrue(EvenementMetier.objects.filter(type="bail.avenant_enregistre.v1", objet_id=str(bail.pk)).exists())

    def test_an_amendment_must_change_something_and_state_a_reason(self):
        with self.assertRaises(GardeRefusee):
            self.faire(cycle.AVENANT, date_effet=jour(3, 1), motif="Rien", loyer_mensuel=Decimal("900.00"))
        with self.assertRaises(GardeRefusee):
            self.faire(cycle.AVENANT, date_effet=jour(3, 1), motif="  ", loyer_mensuel=Decimal("950.00"))
        self.assertEqual(HistoriqueBail.objects.count(), 0)
        self.assertEqual(self.recharger().loyer_mensuel, Decimal("900.00"))

    def test_a_renewal_extends_the_end_date_only_forward(self):
        self.faire(cycle.RENOUVELLEMENT, date_effet=jour(12, 1), motif="Reconduit", date_fin=jour(12, 31, 2027))
        self.assertEqual(self.recharger().date_fin, jour(12, 31, 2027))
        with self.assertRaises(GardeRefusee):
            self.faire(cycle.RENOUVELLEMENT, date_effet=jour(12, 2), motif="Recul", date_fin=jour(6, 30, 2027))
        self.assertEqual(self.recharger().historique.count(), 1)

    def test_an_open_ended_lease_cannot_be_renewed(self):
        bail = self.bail(designation="Sans fin", date_debut=jour(1, 1, 2026), date_fin=None)
        with self.assertRaises(GardeRefusee):
            cycle.effectuer(self.moi, bail.pk, cycle.RENOUVELLEMENT, date_effet=jour(5, 1), motif="x", date_fin=jour(5, 1, 2030))

    def test_exit_then_deposit_then_archive_in_order(self):
        self.sortir()
        bail = self.recharger()
        self.assertEqual((bail.etat_cycle, bail.date_sortie, bail.date_fin), ("sorti", jour(6, 30), jour(6, 30)))
        self.faire(cycle.RESTITUTION_DEPOT, self.gerant, date_effet=jour(7, 20), montant_restitue=Decimal("800.00"), motif="Peinture")
        ligne = self.recharger().historique.get(transition=cycle.RESTITUTION_DEPOT)
        self.assertEqual((ligne.montant_restitue, ligne.montant_retenu), (Decimal("800.00"), Decimal("100.00")))
        self.faire(cycle.ARCHIVAGE, date_effet=jour(8, 1))
        self.assertEqual(self.recharger().etat_cycle, "archive")
        self.assertEqual(list(self.bail_a.historique.values_list("transition", flat=True)), ["sortie", "restitution_depot", "archivage"])

    def test_the_deposit_cannot_exceed_what_was_paid_and_a_retention_needs_a_reason(self):
        self.sortir()
        with self.assertRaises(GardeRefusee):
            self.faire(cycle.RESTITUTION_DEPOT, self.gerant, date_effet=jour(7, 1), montant_restitue=Decimal("900.01"))
        with self.assertRaises(GardeRefusee):
            self.faire(cycle.RESTITUTION_DEPOT, self.gerant, date_effet=jour(7, 1), montant_restitue=Decimal("500.00"))
        self.faire(cycle.RESTITUTION_DEPOT, self.gerant, date_effet=jour(7, 1), montant_restitue=Decimal("900.00"))
        self.assertEqual(self.recharger().etat_cycle, "depot_restitue")

    def test_a_zero_deposit_lease_can_be_archived_after_exit(self):
        bail = self.bail(designation="Sans dépôt", date_debut=jour(1, 1, 2026), depot_garantie=Decimal("0"))
        cycle.effectuer(self.moi, bail.pk, cycle.SORTIE, date_effet=jour(5, 1), motif="Fin")
        cycle.effectuer(self.moi, bail.pk, cycle.ARCHIVAGE, date_effet=jour(5, 2))
        bail.refresh_from_db()
        self.assertEqual(bail.etat_cycle, "archive")

    def test_impossible_transitions_are_refused_and_write_nothing(self):
        impossibles = [(cycle.RESTITUTION_DEPOT, {"montant_restitue": Decimal("0")}), (cycle.ARCHIVAGE, {})]
        for nom, donnees in impossibles:
            with self.subTest(nom=nom), self.assertRaises(EtatSourceInvalide):
                self.faire(nom, self.gerant, date_effet=jour(3, 1), **donnees)
        self.sortir()
        for nom in (cycle.AVENANT, cycle.RENOUVELLEMENT, cycle.SORTIE):
            with self.subTest(apres_sortie=nom), self.assertRaises(EtatSourceInvalide):
                self.faire(nom, date_effet=jour(7, 1), motif="x", loyer_mensuel=Decimal("1.00"), date_fin=jour(1, 1, 2030))
        with self.assertRaises(GardeRefusee):                 # sorti avec un dépôt : pas d'archivage direct
            self.faire(cycle.ARCHIVAGE, date_effet=jour(7, 1))
        self.faire(cycle.RESTITUTION_DEPOT, self.gerant, date_effet=jour(7, 1), montant_restitue=Decimal("900.00"))
        self.faire(cycle.ARCHIVAGE, date_effet=jour(7, 2))
        for nom in (cycle.AVENANT, cycle.SORTIE, cycle.RESTITUTION_DEPOT, cycle.ARCHIVAGE):
            with self.subTest(archive=nom), self.assertRaises(EtatSourceInvalide):
                self.faire(nom, self.gerant, date_effet=jour(8, 1), motif="x", loyer_mensuel=Decimal("1.00"), montant_restitue=Decimal("0"))
        self.assertEqual(self.recharger().historique.count(), 3)

    def test_the_history_is_immutable(self):
        self.sortir()
        ligne = self.bail_a.historique.get()
        ligne.motif = "Réécrit"
        with self.assertRaises(ImmuabiliteError):
            ligne.save()
        with self.assertRaises(ImmuabiliteError):
            ligne.delete()


class AutorisationTests(BaseCycle):
    def test_a_reader_cannot_act(self):
        with self.assertRaises(PermissionRefusee):
            self.faire(cycle.SORTIE, self.lecteur, date_effet=jour(6, 1), motif="x")
        self.assertEqual(self.recharger().etat_cycle, "en_vigueur")

    def test_a_collaborator_cannot_decide_the_deposit_but_the_manager_can(self):
        self.sortir()
        with self.assertRaises(PermissionRefusee):
            self.faire(cycle.RESTITUTION_DEPOT, self.moi, date_effet=jour(7, 1), montant_restitue=Decimal("900.00"))
        self.faire(cycle.RESTITUTION_DEPOT, self.gerant, date_effet=jour(7, 1), montant_restitue=Decimal("900.00"))

    def test_another_agency_does_not_find_the_lease(self):
        with self.assertRaises(cycle.BailIntrouvable):
            self.faire(cycle.SORTIE, self.etranger, date_effet=jour(6, 1), motif="x")
        self.assertEqual(HistoriqueBail.objects.count(), 0)


class IdempotenceTests(BaseCycle):
    def test_the_same_key_is_replayed_without_a_second_line(self):
        premier = self.faire(cycle.SORTIE, date_effet=jour(6, 30), motif="Congé", cle="k1")
        second = self.faire(cycle.SORTIE, date_effet=jour(6, 30), motif="Congé", cle="k1")
        self.assertFalse(premier.rejoue)
        self.assertTrue(second.rejoue)
        self.assertEqual(second.historique.pk, premier.historique.pk)
        self.assertEqual(HistoriqueBail.objects.count(), 1)
        self.assertEqual(EvenementMetier.objects.filter(type="bail.sortie_enregistree.v1").count(), 1)


class VuesTests(BaseCycle):
    def url(self, operation):
        return reverse("operation_bail", args=[self.bail_a.pk, operation])

    def test_the_form_posts_and_redirects_to_the_detail(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(self.url("sortie")).status_code, 200)
        reponse = self.client.post(self.url("sortie"), {"cle": "abc", "date_effet": "2026-06-30", "motif": "Congé"})
        self.assertRedirects(reponse, reverse("detail_bail", args=[self.bail_a.pk]))
        self.assertEqual(self.recharger().etat_cycle, "sorti")
        reponse = self.client.get(reverse("detail_bail", args=[self.bail_a.pk]))
        self.assertContains(reponse, "Locataire sorti")
        self.assertContains(reponse, "Historique du bail")

    def test_a_double_submit_writes_once(self):
        self.client.force_login(self.moi)
        donnees = {"cle": "abc", "date_effet": "2026-06-30", "motif": "Congé"}
        self.client.post(self.url("sortie"), donnees)
        self.client.post(self.url("sortie"), donnees)
        self.assertEqual(HistoriqueBail.objects.count(), 1)

    def test_an_invalid_form_shows_errors_and_writes_nothing(self):
        self.client.force_login(self.moi)
        reponse = self.client.post(self.url("sortie"), {"date_effet": "", "motif": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "obligatoire")
        self.assertEqual(HistoriqueBail.objects.count(), 0)

    def test_a_rule_refusal_is_shown_in_the_form(self):
        self.client.force_login(self.moi)
        reponse = self.client.post(self.url("avenant"), {"date_effet": "2026-03-01", "motif": "x", "loyer_mensuel": "900.00"})
        self.assertContains(reponse, "au moins le loyer")

    def test_a_reader_gets_403_and_another_agency_404(self):
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(self.url("sortie"), {"date_effet": "2026-06-30", "motif": "x"}).status_code, 403)
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(self.url("sortie")).status_code, 404)
        self.assertEqual(self.recharger().etat_cycle, "en_vigueur")

    def test_an_unknown_operation_is_404(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(self.url("detruire")).status_code, 404)

    def test_a_closed_lease_is_not_editable_by_hand(self):
        self.sortir()
        self.client.force_login(self.moi)
        reponse = self.client.get(reverse("modifier_bail", args=[self.bail_a.pk]))
        self.assertRedirects(reponse, reverse("detail_bail", args=[self.bail_a.pk]))

    def test_get_never_writes(self):
        self.client.force_login(self.moi)
        for operation in ("avenant", "sortie", "archivage"):
            self.client.get(self.url(operation))
        self.assertEqual(HistoriqueBail.objects.count(), 0)
