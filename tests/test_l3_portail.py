"""L3, INV-16 : portails locataire et propriétaire (accès externes distincts de l'annuaire de prestataires `md_extranet`).

Étant donné un même lot avec un locataire et un propriétaire / Quand chacun ouvre son lien / Alors chacun ne voit que ses données ; un lien expiré, révoqué
ou d'une autre agence ne donne rien, même entre la liste et le téléchargement.
"""
import datetime
import shutil
import tempfile
from decimal import Decimal

from django.contrib.messages import get_messages
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from core.machine import PermissionRefusee
from md_GED.models import FICHE_DOCUMENT
from md_locative import entree, portail
from md_locative.models import AccesExterne, DroitAcces, EcheanceLoyer
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour

SECRET = b"contenu-prive-du-bail"


class BasePortail(BaseGraphe):
    def setUp(self):
        super().setUp()
        cache.clear()
        racine = tempfile.mkdtemp(prefix="lockimmo-portail-")
        self.addCleanup(shutil.rmtree, racine, True)
        reglage = override_settings(PRIVATE_MEDIA_ROOT=racine)
        reglage.enable()
        self.addCleanup(reglage.disable)
        self.loc = self.locataire(name="Marie Locataire", email="marie@locataire.test", telephone="0611223344")
        self.proprio = self.proprietaire(name="Paul Proprio", email="paul@proprio.test")
        self.bail_a = self.bail(designation="Bail Lilas", locataire=self.loc, proprietaire=self.proprio, date_debut=jour(1, 1, 2026),
                                date_fin=jour(12, 31, 2026), loyer_mensuel=Decimal("900.00"), charges_mensuelles=Decimal("50.00"))
        for numero in range(1, 13):
            make(EcheanceLoyer, self.moi, bail=self.bail_a, numero=numero, date_echeance=jour(numero, 1), montant=Decimal("950.00"),
                 montant_regle=Decimal("950.00") if numero <= 3 else Decimal("0"))
        self.document = make(FICHE_DOCUMENT, self.moi, name="Quittance", bail=self.bail_a)
        self.document.fichier.save("q.pdf", ContentFile(SECRET))
        self.autre_document = make(FICHE_DOCUMENT, self.moi, name="Interne", bail=self.bail_a)
        self.autre_document.fichier.save("i.pdf", ContentFile(b"autre"))

    def emettre(self, role="locataire", user=None, **extra):
        partie = self.loc.pk if role == "locataire" else self.proprio.pk
        email = "marie@locataire.test" if role == "locataire" else "paul@proprio.test"
        return portail.emettre(user or self.moi, role=role, partie_pk=partie, bail_pks=[self.bail_a.pk], email=email,
                               pieces=extra.pop("pieces", [self.document.pk]), **extra)

    def page(self, jeton):
        return self.client.get(reverse("portail_accueil", args=[jeton]))


class DeuxRolesTests(BasePortail):
    def test_two_external_roles_on_the_same_lot_see_only_their_own_data(self):
        locataire = self.emettre("locataire").jeton
        proprietaire = self.emettre("proprietaire").jeton
        page_locataire = self.page(locataire)
        self.assertContains(page_locataire, "Reste à payer sur la période")
        self.assertContains(page_locataire, "Bail Lilas")
        for interdit in ("paul@proprio.test", "Paul Proprio", "Encaissé sur la période"):
            self.assertNotContains(page_locataire, interdit)
        page_proprietaire = self.page(proprietaire)
        self.assertContains(page_proprietaire, "Encaissé sur la période")
        self.assertContains(page_proprietaire, "Marie Locataire")
        for interdit in ("marie@locataire.test", "0611223344", "Reste à payer"):
            self.assertNotContains(page_proprietaire, interdit)

    def test_the_figures_are_exact(self):
        page = self.page(self.emettre("proprietaire").jeton)
        self.assertContains(page, "2850,00 €")                # 3 x 950 encaissés
        self.assertContains(page, "11400,00 €")               # 12 x 950 attendus

    def test_the_period_limits_the_schedule(self):
        jeton = self.emettre("locataire", periode=(jour(2, 1), jour(3, 31))).jeton
        page = self.page(jeton)
        self.assertContains(page, "01/02/2026")
        self.assertContains(page, "01/03/2026")
        self.assertNotContains(page, "01/01/2026")
        self.assertNotContains(page, "01/04/2026")

    def test_only_granted_documents_are_listed_and_downloadable(self):
        jeton = self.emettre("locataire").jeton
        self.assertContains(self.page(jeton), "Quittance")
        self.assertNotContains(self.page(jeton), "Interne")
        ok = self.client.get(reverse("portail_document", args=[jeton, self.document.pk]))
        self.assertEqual((ok.status_code, b"".join(ok.streaming_content)), (200, SECRET))
        refuse = self.client.get(reverse("portail_document", args=[jeton, self.autre_document.pk]))
        self.assertEqual(refuse.status_code, 403)
        self.assertNotIn(b"autre", refuse.content)


class RefusTests(BasePortail):
    def test_an_expired_link_is_refused_without_any_data(self):
        jeton = self.emettre().jeton
        AccesExterne.objects.update(expire_le=timezone.now() - datetime.timedelta(seconds=1))
        reponse = self.page(jeton)
        self.assertEqual(reponse.status_code, 403)
        for donnee in ("Bail Lilas", "marie@locataire.test", "Quittance"):
            self.assertNotContains(reponse, donnee, status_code=403)
        self.assertEqual(self.client.get(reverse("portail_document", args=[jeton, self.document.pk])).status_code, 403)

    def test_an_unknown_or_malformed_token_is_refused(self):
        for jeton in ("inconnu", "x" * 300):
            self.assertEqual(self.page(jeton).status_code, 403)

    def test_access_revoked_between_the_list_and_the_download_gives_nothing(self):
        jeton = self.emettre().jeton
        self.assertContains(self.page(jeton), "Quittance")             # la liste est affichée
        acces = AccesExterne.objects.get()
        portail.revoquer(self.moi, acces.pk)                           # l'agence révoque
        reponse = self.client.get(reverse("portail_document", args=[jeton, self.document.pk]))
        self.assertEqual(reponse.status_code, 403)
        self.assertNotIn(SECRET, reponse.content)
        self.assertEqual(self.page(jeton).status_code, 403)

    def test_a_foreign_agency_cannot_open_an_access_on_this_lease(self):
        with self.assertRaises(portail.AccesRefuse):
            portail.emettre(self.etranger, role="locataire", partie_pk=self.loc.pk, bail_pks=[self.bail_a.pk], email="x@x.test")
        self.assertEqual(AccesExterne.objects.count(), 0)

    def test_a_foreign_agency_cannot_revoke_or_renew(self):
        self.emettre()
        acces = AccesExterne.objects.get()
        for action in (portail.revoquer, portail.renouveler_lien):
            with self.assertRaises(portail.AccesRefuse):
                action(self.etranger, acces.pk)
        acces.refresh_from_db()
        self.assertIsNone(acces.revoque_le)

    def test_a_document_of_another_agency_cannot_be_granted(self):
        etranger_doc = make(FICHE_DOCUMENT, self.etranger, name="Secret B")
        with self.assertRaises(portail.AccesRefuse):
            self.emettre(pieces=[etranger_doc.pk])

    def test_a_person_not_linked_to_the_lease_cannot_get_it(self):
        intrus = self.locataire(name="Intrus")
        with self.assertRaises(portail.AccesRefuse):
            portail.emettre(self.moi, role="locataire", partie_pk=intrus.pk, bail_pks=[self.bail_a.pk], email="i@x.test")

    def test_a_reader_cannot_open_or_revoke(self):
        with self.assertRaises(PermissionRefusee):
            self.emettre(user=self.lecteur)
        self.emettre()
        with self.assertRaises(PermissionRefusee):
            portail.revoquer(self.lecteur, AccesExterne.objects.get().pk)

    def test_renewing_the_link_invalidates_the_old_one(self):
        ancien = self.emettre().jeton
        nouveau = portail.renouveler_lien(self.moi, AccesExterne.objects.get().pk)
        self.assertEqual(self.page(ancien).status_code, 403)
        self.assertEqual(self.page(nouveau).status_code, 200)

    def test_a_revoked_access_cannot_be_renewed(self):
        self.emettre()
        acces = AccesExterne.objects.get()
        portail.revoquer(self.moi, acces.pk)
        with self.assertRaises(portail.AccesRefuse):
            portail.renouveler_lien(self.moi, acces.pk)

    def test_the_token_is_never_stored_and_the_page_is_not_cached(self):
        emission = self.emettre()
        self.assertNotEqual(AccesExterne.objects.get().jeton_hash, emission.jeton)
        reponse = self.page(emission.jeton)
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(reponse["Referrer-Policy"], "no-referrer")

    def test_validity_bounds(self):
        for validite in (datetime.timedelta(0), datetime.timedelta(days=400)):
            with self.assertRaises(portail.AccesRefuse):
                self.emettre(validite=validite)


class AgenceTests(BasePortail):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.moi)

    def test_the_agency_screen_creates_lists_and_revokes(self):
        url = reverse("acces_du_bail", args=[self.bail_a.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        reponse = self.client.post(url, {"cle": "k1", "role": "locataire", "email": "marie@locataire.test", "validite_jours": 30, "pieces": [self.document.pk]})
        self.assertContains(reponse, "/portail/")
        self.assertEqual(AccesExterne.objects.count(), 1)
        self.client.post(url, {"cle": "k1", "role": "locataire", "email": "marie@locataire.test", "validite_jours": 30})
        self.assertEqual(AccesExterne.objects.count(), 1)             # double envoi : un seul accès
        acces = AccesExterne.objects.get()
        self.client.post(reverse("revoquer_acces", args=[acces.pk]), {"action": "revoquer"})
        acces.refresh_from_db()
        self.assertIsNotNone(acces.revoque_le)
        self.assertContains(self.client.get(url), "Révoqué")

    def test_another_agency_gets_404_on_the_screen_and_the_revocation(self):
        self.emettre()
        self.client.force_login(self.etranger)
        self.assertEqual(self.client.get(reverse("acces_du_bail", args=[self.bail_a.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("revoquer_acces", args=[AccesExterne.objects.get().pk]), {}).status_code, 404)
        self.assertIsNone(AccesExterne.objects.get().revoque_le)

    def test_a_reader_is_refused_by_the_write_guard(self):
        self.client.force_login(self.lecteur)
        reponse = self.client.post(reverse("acces_du_bail", args=[self.bail_a.pk]), {"role": "locataire", "email": "a@b.test", "validite_jours": 30})
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(AccesExterne.objects.count(), 0)


class EntreeEtAccesTests(BasePortail):
    def test_the_entry_creates_exactly_one_external_access_even_when_resumed(self):
        sauvegarde = dict(entree._branchements)
        entree.brancher(entree.ACCES_EXTERNE, portail.brancher_entree)
        entree.brancher(entree.ETAT_DES_LIEUX, lambda e, u: None)
        self.addCleanup(lambda: (entree._branchements.clear(), entree._branchements.update(sauvegarde)))
        donnees = {"designation": "Bail Entrée", "nature": "habitation", "colocataires": [], "proprietaire": self.proprio.pk, "adresse_du_bien": "x",
                   "date_debut": "2026-01-01", "date_fin": "2026-12-31", "loyer_mensuel": "900.00", "charges_mensuelles": "50.00", "depot_garantie": "0"}
        resume = entree.ouvrir(self.moi, cle="e1", locataire_pk=self.loc.pk, donnees=donnees)
        self.assertTrue(resume.terminee)
        entree.ouvrir(self.moi, cle="e1", locataire_pk=self.loc.pk, donnees=donnees)
        entree.avancer(self.moi, resume.entree.pk)
        self.assertEqual(AccesExterne.objects.filter(cle=f"entree-{resume.entree.pk}").count(), 1)
        self.assertEqual(DroitAcces.objects.filter(bail=resume.entree.bail).count(), 1)

    def test_without_an_email_the_step_waits_instead_of_inviting_nobody(self):
        sansmail = self.locataire(name="Sans Mail", email="")
        entree.brancher(entree.ACCES_EXTERNE, portail.brancher_entree)
        self.addCleanup(entree.debrancher, entree.ACCES_EXTERNE)
        donnees = {"designation": "Bail SM", "nature": "habitation", "colocataires": [], "proprietaire": None, "adresse_du_bien": "x",
                   "date_debut": "2026-01-01", "date_fin": "2026-12-31", "loyer_mensuel": "900.00", "charges_mensuelles": "0", "depot_garantie": "0"}
        resume = entree.ouvrir(self.moi, cle="e2", locataire_pk=sansmail.pk, donnees=donnees)
        self.assertEqual(resume.entree.etapes.get(etape="acces_externe").etat, "attente")
        self.assertEqual(AccesExterne.objects.count(), 0)


class RelationVivanteTests(BasePortail):
    """D-R-01 : l'accès est refiltré sur la relation vivante à chaque lecture, et révoqué à la sortie du bail."""

    def _sortir(self, bail=None):
        from md_locative import cycle_bail
        cycle_bail.effectuer(self.moi, (bail or self.bail_a).pk, cycle_bail.SORTIE, date_effet=jour(6, 30), motif="Congé donné")

    def test_a_tenant_removed_from_the_lease_sees_nothing_anymore(self):
        colocataire = self.locataire(name="Coloc", email="coloc@locataire.test")
        self.bail_a.colocataires.add(colocataire)
        jeton = portail.emettre(self.moi, role="locataire", partie_pk=colocataire.pk, bail_pks=[self.bail_a.pk], email="coloc@locataire.test",
                                pieces=[self.document.pk]).jeton
        self.assertEqual(len(portail.contenu(portail.resoudre(jeton), jour(6, 1))), 1)
        self.bail_a.colocataires.remove(colocataire)
        acces = portail.resoudre(jeton)
        self.assertEqual(portail.contenu(acces, jour(6, 1)), [])
        self.assertEqual(list(portail.documents_visibles(acces)), [])
        self.assertIsNone(portail.document_autorise(jeton, self.document.pk))

    def test_an_owner_replaced_on_the_lease_sees_nothing_anymore(self):
        jeton = self.emettre("proprietaire").jeton
        self.bail_a.proprietaire = self.proprietaire(name="Nouveau Proprio", email="n@proprio.test")
        self.bail_a.save()
        acces = portail.resoudre(jeton)
        self.assertEqual(portail.contenu(acces, jour(6, 1)), [])
        self.assertIsNone(portail.document_autorise(jeton, self.document.pk))

    def test_an_exited_lease_is_not_readable_even_if_the_access_was_not_revoked(self):
        jeton = self.emettre().jeton
        self._sortir()
        AccesExterne.objects.update(revoque_le=None)
        acces = portail.resoudre(jeton)
        self.assertEqual(portail.contenu(acces, jour(7, 1)), [])
        self.assertIsNone(portail.document_autorise(jeton, self.document.pk))

    def test_exit_revokes_the_external_access_in_the_same_transition_and_keeps_the_history(self):
        from md_locative.models import HistoriqueBail
        jeton = self.emettre().jeton
        self._sortir()
        self.assertIsNotNone(AccesExterne.objects.get().revoque_le)
        self.assertIsNone(portail.resoudre(jeton))
        self.assertEqual(HistoriqueBail.objects.filter(bail=self.bail_a).count(), 1)

    def test_archiving_revokes_too_and_revocation_is_idempotent(self):
        from md_locative import cycle_bail
        self.emettre()
        self._sortir()
        premiere = AccesExterne.objects.get().revoque_le
        cycle_bail.effectuer(self.moi, self.bail_a.pk, cycle_bail.ARCHIVAGE, date_effet=jour(7, 1))
        self.assertEqual(AccesExterne.objects.get().revoque_le, premiere)

    def test_exit_keeps_an_access_that_still_covers_another_living_lease(self):
        autre = self.bail(designation="Bail Autre", locataire=self.loc, proprietaire=self.proprio, date_debut=jour(1, 1, 2026),
                          date_fin=jour(12, 31, 2026), loyer_mensuel=Decimal("500.00"))
        jeton = portail.emettre(self.moi, role="locataire", partie_pk=self.loc.pk, bail_pks=[self.bail_a.pk, autre.pk], email="m@l.test").jeton
        self._sortir()
        acces = portail.resoudre(jeton)
        self.assertIsNotNone(acces)
        self.assertEqual([lot["bail"].pk for lot in portail.contenu(acces, jour(7, 1))], [autre.pk])

    def test_renewing_the_link_caps_the_validity(self):
        self.emettre()
        pk = AccesExterne.objects.get().pk
        with self.assertRaises(portail.AccesRefuse):
            portail.renouveler_lien(self.moi, pk, validite=datetime.timedelta(days=400))
        with self.assertRaises(portail.AccesRefuse):
            portail.renouveler_lien(self.moi, pk, validite=datetime.timedelta(0))


class LienRenouveleEtDebitTests(BasePortail):
    """D-R-05 : lien renouvelé hors `messages`, horodatage d'usage espacé, limitation de débit du portail."""

    def test_the_renewed_link_is_shown_in_the_protected_response_and_never_in_messages(self):
        self.emettre()
        pk = AccesExterne.objects.get().pk
        self.client.force_login(self.moi)
        reponse = self.client.post(reverse("revoquer_acces", args=[pk]), {"action": "renouveler"})
        self.assertEqual(reponse.status_code, 200)
        nouveau = portail.resoudre(reponse.context["lien"].rstrip("/").rsplit("/", 1)[1])
        self.assertIsNotNone(nouveau)
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(reponse["Referrer-Policy"], "no-referrer")
        self.assertNotIn("/portail/", " ".join(str(m) for m in get_messages(reponse.wsgi_request)))
        suite = self.client.get(reverse("acces_du_bail", args=[self.bail_a.pk]))
        self.assertNotIn(reponse.context["lien"], suite.content.decode())

    def test_the_last_use_is_written_at_most_once_a_minute(self):
        jeton = self.emettre().jeton
        portail.resoudre(jeton)
        premiere = AccesExterne.objects.get().derniere_utilisation_le
        portail.resoudre(jeton)
        self.assertEqual(AccesExterne.objects.get().derniere_utilisation_le, premiere)
        AccesExterne.objects.update(derniere_utilisation_le=timezone.now() - datetime.timedelta(minutes=2))
        ancienne = AccesExterne.objects.get().derniere_utilisation_le
        portail.resoudre(jeton)
        self.assertGreater(AccesExterne.objects.get().derniere_utilisation_le, ancienne)

    def test_the_public_portal_route_is_rate_limited_per_client(self):
        from identites.limitation import LIMITE_PORTAIL
        for _ in range(LIMITE_PORTAIL):
            self.assertEqual(self.page("inconnu").status_code, 403)
        self.assertEqual(self.page("inconnu").status_code, 429)


@override_settings(ROOT_URLCONF="tests.urls_prefixe_alt")
class LienPortailSansUrlEnDurTests(BasePortail):
    """D-R-08b : le lien affiché est `reverse("portail_accueil")`, pas un chemin écrit en dur."""

    def test_the_issued_link_follows_the_routing_prefix(self):
        self.client.force_login(self.moi)
        url = reverse("acces_du_bail", args=[self.bail_a.pk])
        reponse = self.client.post(url, {"cle": "k-lien", "role": "locataire", "email": "marie@locataire.test", "validite_jours": 30})
        jeton = reponse.context["lien"].rstrip("/").rsplit("/", 1)[1]
        self.assertEqual(reponse.context["lien"], "http://testserver" + reverse("portail_accueil", args=[jeton]))
        self.assertIn("/AUTRE-PREFIXE/", reponse.context["lien"])

    def test_the_renewed_link_follows_the_routing_prefix(self):
        self.emettre()
        pk = AccesExterne.objects.get().pk
        self.client.force_login(self.moi)
        reponse = self.client.post(reverse("revoquer_acces", args=[pk]), {"action": "renouveler"})
        jeton = reponse.context["lien"].rstrip("/").rsplit("/", 1)[1]
        self.assertEqual(reponse.context["lien"], "http://testserver" + reverse("portail_accueil", args=[jeton]))
