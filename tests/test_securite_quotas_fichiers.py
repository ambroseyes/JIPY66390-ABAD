"""SEC-12 : les quotas d'agence (documents, stockage) s'appliquent à TOUS les chemins d'envoi, pas seulement à la GED."""
import io
from decimal import Decimal

from django.urls import reverse
from PIL import Image

from abonnements.compteurs import compteur_de
from abonnements.models import Abonnement, Plan, QuotaPlan
from md_etat_lieu import service as edl_service
from md_etat_lieu.models import FICHE_ELEMENT
from md_GED.models import FICHE_DOCUMENT
from md_locative import ocr
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour
from tests.test_conformite_pieces import Base as BaseConformite, fichier
from md_conformite.models import EcheanceConformite


def png():
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, "PNG")
    return tampon.getvalue()


def abonner(organisation, **limites):
    plan = Plan.objects.create(code="p", nom="P", prix_mensuel=Decimal("1.00"))
    for ressource, limite in limites.items():
        QuotaPlan.objects.create(plan=plan, ressource=ressource, limite=limite)
    Abonnement.objects.create(organisation=organisation, plan=plan, statut=Abonnement.ACTIF, debut="2026-12-01")


class PiecesDeConformiteTests(BaseConformite):
    def test_the_document_quota_applies_to_compliance_attachments(self):
        abonner(self.alice.membre.organisation, documents=1)
        self.piece(nom="Première")
        self.client.force_login(self.alice)
        reponse = self.deposer(nom="Seconde", fichier=fichier("b.pdf", b"%PDF-1.4 autre"))
        self.assertContains(reponse, "quota")
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 1)


class DepotsEtPhotosTests(BaseGraphe):
    def test_the_storage_quota_applies_to_bail_deposits_and_edl_photos_and_counts_them(self):
        make(FICHE_ELEMENT, self.moi, designation="Cuisine", ordre=1)
        bail = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026))
        edl, _ = edl_service.preparer(self.moi, bail.pk, "entree", jour(1, 2, 2026))
        abonner(self.agence, stockage_mo=0)
        with self.assertRaises(ocr.DepotRefuse):
            ocr.deposer(self.moi, bail.pk, "bail.pdf", b"%PDF-1.4 x")
        with self.assertRaises(edl_service.EtatDesLieuxRefuse):
            edl_service.ajouter_photo(self.moi, edl.pieces.get().pk, "a.png", png())

    def test_the_storage_counter_includes_deposits_and_photos(self):
        make(FICHE_ELEMENT, self.moi, designation="Cuisine", ordre=1)
        bail = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026))
        edl, _ = edl_service.preparer(self.moi, bail.pk, "entree", jour(1, 2, 2026))
        self.assertEqual(compteur_de("stockage_mo")(self.agence), 0)
        edl_service.ajouter_photo(self.moi, edl.pieces.get().pk, "a.png", png())
        self.assertEqual(compteur_de("stockage_mo")(self.agence), 1)
