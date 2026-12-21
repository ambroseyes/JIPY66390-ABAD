"""Quotas de la GED : nombre de documents et stockage (Mo) vérifiés au dépôt ; un refus est lisible, rien n'est stocké, les documents existants restent lisibles."""
from decimal import Decimal

from django.urls import reverse

from abonnements.compteurs import compteur_de
from abonnements.models import Abonnement, Plan, QuotaPlan
from core.services import organisation_de
from md_GED.models import FICHE_DOCUMENT
from tests.test_ged import GedBase


class QuotasDepotTests(GedBase):
    def abonner(self, **limites):
        self.client.force_login(self.alice)
        organisation = organisation_de(self.alice)
        plan = Plan.objects.create(code="p", nom="P", prix_mensuel=Decimal("1.00"))
        for ressource, limite in limites.items():
            QuotaPlan.objects.create(plan=plan, ressource=ressource, limite=limite)
        Abonnement.objects.create(organisation=organisation, plan=plan, statut=Abonnement.ACTIF, debut="2026-12-01")
        return organisation

    def test_storage_counter_rounds_up_to_megabytes(self):
        self.client.force_login(self.alice)
        organisation = organisation_de(self.alice)
        self.assertEqual(compteur_de("stockage_mo")(organisation), 0)
        self.stored_document(self.alice)
        self.assertEqual(compteur_de("stockage_mo")(organisation), 1)

    def test_document_quota_refuses_an_extra_upload_with_a_readable_message(self):
        self.abonner(documents=1)
        self.stored_document(self.alice, "Premier")
        r = self.upload("Second")
        self.assertContains(r, "quota")
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 1)

    def test_storage_quota_refuses_an_upload(self):
        self.abonner(stockage_mo=0)
        r = self.upload()
        self.assertContains(r, "quota")
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)

    def test_over_quota_documents_stay_listed_and_downloadable(self):
        self.abonner(documents=0)
        doc = self.stored_document(self.alice)
        self.assertEqual(self.client.get(reverse("list_docGD")).status_code, 200)
        self.assertEqual(self.client.get(reverse("telecharger_docGD", args=[doc.pk])).status_code, 200)

    def test_without_a_plan_nothing_is_limited(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.upload().status_code, 302)
