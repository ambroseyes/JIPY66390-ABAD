"""L3, INV-11 : état des lieux opérationnel (pièces, constats, photos privées, réserves contradictoires, validation, comparaison, export).

Étant donné un bail avec un état des lieux d'entrée / Quand une personne constate, photographie, réserve puis valide / Alors rien n'est constaté automatiquement,
le constat validé ne change plus, les réserves restent visibles et rien n'est lisible d'une autre agence.
"""
import io
import shutil
import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from core.machine import GardeRefusee, PermissionRefusee
from md_etat_lieu import service
from md_etat_lieu.models import EtatDesLieux, FICHE_ELEMENT, PhotoEtatDesLieux, ReserveEtatDesLieux
from md_locative import entree
from tests.factories import make
from tests.support_graphe import BaseGraphe, jour


def image(couleur="white", format_="PNG"):
    tampon = io.BytesIO()
    Image.new("RGB", (8, 8), couleur).save(tampon, format_)
    return tampon.getvalue()


class BaseEdl(BaseGraphe):
    def setUp(self):
        super().setUp()
        racine = tempfile.mkdtemp(prefix="lockimmo-edl-")
        self.addCleanup(shutil.rmtree, racine, True)
        reglage = override_settings(PRIVATE_MEDIA_ROOT=racine)
        reglage.enable()
        self.addCleanup(reglage.disable)
        make(FICHE_ELEMENT, self.moi, designation="Cuisine", ordre=1)
        make(FICHE_ELEMENT, self.moi, designation="Salon", ordre=2)
        make(FICHE_ELEMENT, self.etranger, designation="Chambre B", ordre=1)
        self.bail_a = self.bail(designation="Bail Lilas", date_debut=jour(1, 1, 2026))
        self.edl, _ = service.preparer(self.moi, self.bail_a.pk, "entree", jour(1, 2, 2026))

    def piece(self, nom="Cuisine"):
        return self.edl.pieces.get(nom=nom)

    def tout_constater(self, edl=None):
        for piece in (edl or self.edl).pieces.all():
            service.renseigner(self.moi, piece.pk, "bon")


class BrouillonTests(BaseEdl):
    def test_pieces_come_from_the_agency_referential_and_nothing_is_pre_filled(self):
        self.assertEqual(list(self.edl.pieces.values_list("nom", "constat")), [("Cuisine", ""), ("Salon", "")])   # « Chambre B » est d'une autre agence

    def test_opening_twice_does_not_duplicate(self):
        edl, creee = service.preparer(self.moi, self.bail_a.pk, "entree", jour(1, 3, 2026))
        self.assertEqual((edl.pk, creee, EtatDesLieux.objects.count(), edl.pieces.count()), (self.edl.pk, False, 1, 2))

    def test_observation_and_constat_are_saved_by_a_person(self):
        service.renseigner(self.moi, self.piece().pk, "usage", "Plan de travail rayé")
        self.assertEqual((self.piece().constat, self.piece().observation), ("usage", "Plan de travail rayé"))
        with self.assertRaises(service.EtatDesLieuxRefuse):
            service.renseigner(self.moi, self.piece().pk, "catastrophique")

    def test_a_private_photo_is_checked_deduplicated_and_stored(self):
        photo, creee = service.ajouter_photo(self.moi, self.piece().pk, "a.png", image())
        autre, creee2 = service.ajouter_photo(self.moi, self.piece().pk, "b.png", image())
        self.assertEqual((creee, creee2, autre.pk, PhotoEtatDesLieux.objects.count()), (True, False, photo.pk, 1))
        for nom, octets in (("virus.exe", b"MZ"), ("faux.png", b"<html>"), ("doc.pdf", b"%PDF-1.4 x"), ("vide.png", b"")):
            with self.subTest(nom=nom), self.assertRaises(service.EtatDesLieuxRefuse):
                service.ajouter_photo(self.moi, self.piece().pk, nom, octets)

    def test_a_piece_can_be_added_once(self):
        service.ajouter_piece(self.moi, self.edl.pk, "Cave")
        with self.assertRaises(service.EtatDesLieuxRefuse):
            service.ajouter_piece(self.moi, self.edl.pk, "cave")
        with self.assertRaises(service.EtatDesLieuxRefuse):
            service.ajouter_piece(self.moi, self.edl.pk, "  ")


class ValidationTests(BaseEdl):
    def test_validation_requires_every_piece_to_be_assessed(self):
        service.renseigner(self.moi, self.piece().pk, "bon")
        with self.assertRaises(GardeRefusee) as erreur:
            service.valider(self.moi, self.edl.pk)
        self.assertIn("Salon", str(erreur.exception))
        self.assertEqual(EtatDesLieux.objects.get().etat, "brouillon")

    def test_a_validated_statement_is_frozen_but_still_accepts_reserves(self):
        self.tout_constater()
        valide = service.valider(self.moi, self.edl.pk)
        self.assertEqual((valide.etat, valide.valide_par), ("valide", self.moi))
        for appel in (lambda: service.renseigner(self.moi, self.piece().pk, "degrade"),
                      lambda: service.ajouter_photo(self.moi, self.piece().pk, "a.png", image()),
                      lambda: service.ajouter_piece(self.moi, self.edl.pk, "Cave")):
            with self.assertRaises(service.EtatDesLieuxRefuse):
                appel()
        reserve = service.ajouter_reserve(self.moi, self.piece().pk, "locataire", "Rayure déjà présente")
        self.assertEqual((reserve.statut, self.piece().constat), ("ouverte", "bon"))     # la réserve ne modifie jamais le constat

    def test_validating_twice_is_refused(self):
        self.tout_constater()
        service.valider(self.moi, self.edl.pk)
        from core.machine import EtatSourceInvalide
        with self.assertRaises(EtatSourceInvalide):
            service.valider(self.moi, self.edl.pk)

    def test_an_empty_statement_cannot_be_validated(self):
        vide, _ = service.preparer(self.moi, self.bail(designation="Autre bail").pk, "sortie", jour(2, 1, 2026))
        vide.pieces.all().delete()
        with self.assertRaises(GardeRefusee):
            service.valider(self.moi, vide.pk)


class ReservesTests(BaseEdl):
    def test_contradictory_reserves_are_kept_listed_and_lifted_with_a_reason(self):
        reserve = service.ajouter_reserve(self.moi, self.piece().pk, "proprietaire", "Fissure au plafond")
        service.ajouter_reserve(self.moi, self.piece().pk, "locataire", "Fissure déjà là")
        with self.assertRaises(service.EtatDesLieuxRefuse):
            service.lever_reserve(self.moi, reserve.pk, " ")
        levee = service.lever_reserve(self.moi, reserve.pk, "Réparée")
        self.assertEqual((levee.statut, levee.motif_levee), ("levee", "Réparée"))
        self.assertEqual(self.piece().reserves.count(), 2)            # rien n'est supprimé

    def test_a_reserve_needs_a_known_author_and_a_text(self):
        for role, texte in (("inconnu", "x"), ("agence", "")):
            with self.assertRaises(service.EtatDesLieuxRefuse):
                service.ajouter_reserve(self.moi, self.piece().pk, role, texte)


class ComparaisonEtExportTests(BaseEdl):
    def test_the_comparison_flags_gaps_without_concluding(self):
        self.assertEqual(service.comparer(self.moi, self.bail_a.pk), [])           # pas de sortie : rien à comparer
        sortie, _ = service.preparer(self.moi, self.bail_a.pk, "sortie", jour(12, 1, 2026))
        service.renseigner(self.moi, self.piece().pk, "bon")
        service.renseigner(self.moi, sortie.pieces.get(nom="Cuisine").pk, "degrade")
        service.renseigner(self.moi, self.piece("Salon").pk, "bon")
        service.renseigner(self.moi, sortie.pieces.get(nom="Salon").pk, "bon")
        service.ajouter_piece(self.moi, sortie.pk, "Garage")
        service.ajouter_reserve(self.moi, sortie.pieces.get(nom="Cuisine").pk, "locataire", "Usure normale")
        lignes = {ligne.piece: ligne for ligne in service.comparer(self.moi, self.bail_a.pk)}
        self.assertEqual(lignes["Cuisine"].statut, "écart à examiner")
        self.assertEqual(lignes["Cuisine"].reserves_ouvertes, 1)
        self.assertEqual(lignes["Salon"].statut, "identique")
        self.assertEqual(lignes["Garage"].statut, "absente à l'entrée")
        self.assertEqual(sortie.pieces.get(nom="Cuisine").constat, "degrade")        # lecture seule

    def test_the_csv_export_lists_the_open_reserves_and_neutralises_formulas(self):
        service.renseigner(self.moi, self.piece().pk, "bon", "=SOMME(A1)")
        service.ajouter_reserve(self.moi, self.piece().pk, "locataire", "Tache au mur")
        contenu = service.csv_de_l_etat(self.moi, self.edl.pk).decode("utf-8-sig")
        self.assertIn("Tache au mur", contenu)
        self.assertIn("'=SOMME(A1)", contenu)
        self.assertEqual(contenu.count("\r\n"), 4)


class AgencesTests(BaseEdl):
    def test_another_agency_finds_nothing_and_a_reader_cannot_write(self):
        piece, photo = self.piece(), service.ajouter_photo(self.moi, self.piece().pk, "a.png", image())[0]
        for appel in (lambda: service.renseigner(self.etranger, piece.pk, "bon"), lambda: service.ajouter_reserve(self.etranger, piece.pk, "agence", "x"),
                      lambda: service.photo_de_l_agence(self.etranger, photo.pk), lambda: service.csv_de_l_etat(self.etranger, self.edl.pk),
                      lambda: service.comparer(self.etranger, self.bail_a.pk), lambda: service.preparer(self.etranger, self.bail_a.pk, "sortie", jour(1, 1))):
            with self.assertRaises(service.EtatDesLieuxRefuse):
                appel()
        with self.assertRaises(PermissionRefusee):
            service.renseigner(self.lecteur, piece.pk, "bon")
        with self.assertRaises(PermissionRefusee):
            service.preparer(self.lecteur, self.bail_a.pk, "sortie", jour(1, 1))


class VuesEdlTests(BaseEdl):
    def test_the_screens_work_end_to_end(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(reverse("etats_du_bail", args=[self.bail_a.pk])).status_code, 200)
        piece = self.piece()
        url = reverse("piece_etat_lieux", args=[piece.pk])
        self.client.post(url, {"envoi": "piece", "p-constat": "usage", "p-observation": "Rayures"})
        self.client.post(url, {"envoi": "photo", "f-photo": SimpleUploadedFile("a.png", image(), "image/png")})
        self.client.post(url, {"envoi": "reserve", "r-auteur_role": "locataire", "r-texte": "Déjà abîmé"})
        piece = self.piece()
        self.assertEqual((piece.constat, piece.photos.count(), piece.reserves.count()), ("usage", 1, 1))
        reponse = self.client.get(url)
        self.assertContains(reponse, "Déjà abîmé")
        photo = piece.photos.get()
        self.assertEqual(self.client.get(reverse("photo_etat_lieux", args=[photo.pk])).status_code, 200)
        self.client.post(reverse("valider_etat_lieux", args=[self.edl.pk]))
        self.assertEqual(EtatDesLieux.objects.get().etat, "brouillon")                # « Salon » reste à constater
        self.tout_constater()
        self.client.post(reverse("valider_etat_lieux", args=[self.edl.pk]))
        self.assertEqual(EtatDesLieux.objects.get().etat, "valide")
        export = self.client.get(reverse("exporter_etat_lieux", args=[self.edl.pk]))
        self.assertEqual(export.status_code, 200)
        self.assertIn("Déjà abîmé", export.content.decode("utf-8-sig"))
        reserve = ReserveEtatDesLieux.objects.get()
        self.client.post(reverse("lever_reserve_etat_lieux", args=[reserve.pk]), {"l-motif": "Constaté contradictoirement"})
        reserve.refresh_from_db()
        self.assertEqual(reserve.statut, "levee")

    def test_another_agency_gets_404_and_a_reader_403(self):
        photo = service.ajouter_photo(self.moi, self.piece().pk, "a.png", image())[0]
        self.client.force_login(self.etranger)
        for nom, args in (("detail_etat_lieux", [self.edl.pk]), ("piece_etat_lieux", [self.piece().pk]), ("photo_etat_lieux", [photo.pk]),
                          ("exporter_etat_lieux", [self.edl.pk]), ("etats_du_bail", [self.bail_a.pk])):
            with self.subTest(vue=nom):
                self.assertEqual(self.client.get(reverse(nom, args=args)).status_code, 404)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.post(reverse("piece_etat_lieux", args=[self.piece().pk]), {"envoi": "piece", "p-constat": "bon"}).status_code, 403)
        self.assertEqual(self.piece().constat, "")


class EntreeEtEdlTests(BaseEdl):
    def test_the_entry_prepares_the_entry_statement_draft_once(self):
        sauvegarde = dict(entree._branchements)
        entree._branchements.clear()
        self.addCleanup(lambda: (entree._branchements.clear(), entree._branchements.update(sauvegarde)))
        entree.brancher(entree.ETAT_DES_LIEUX, service.brancher_entree)
        locataire = self.locataire(name="Nouveau")
        donnees = {"designation": "Bail Entrée", "nature": "habitation", "colocataires": [], "proprietaire": None, "adresse_du_bien": "x",
                   "date_debut": "2026-03-01", "date_fin": "2026-12-31", "loyer_mensuel": "800.00", "charges_mensuelles": "0", "depot_garantie": "0"}
        resume = entree.ouvrir(self.moi, cle="e", locataire_pk=locataire.pk, donnees=donnees)
        entree.avancer(self.moi, resume.entree.pk)
        edl = EtatDesLieux.objects.get(bail=resume.entree.bail)
        self.assertEqual((edl.type, edl.etat, edl.date_constat, EtatDesLieux.objects.filter(bail=resume.entree.bail).count()), ("entree", "brouillon", jour(3, 1, 2026), 1))
        self.assertEqual(resume.entree.etapes.get(etape="etat_des_lieux").etat, "faite")


class EcritureTardiveApresValidationTests(BaseEdl):
    """D-R-02 : une écriture lue avant la validation ne passe jamais après elle (verrou + revérification)."""

    def _perimee(self):
        piece = self.piece()                     # lue quand l'état est encore un brouillon
        self.tout_constater()
        service.valider(self.moi, self.edl.pk)   # l'autre requête valide entre la lecture et l'écriture
        return piece

    def test_a_stale_piece_never_gets_a_constat_after_validation(self):
        piece = self._perimee()
        with mock.patch.object(service, "_piece", return_value=piece):
            with self.assertRaises(service.EtatDesLieuxRefuse):
                service.renseigner(self.moi, piece.pk, "degrade", "trop tard")
        self.assertEqual(self.piece().constat, "bon")

    def test_a_stale_edl_never_gets_a_piece_after_validation(self):
        perimee = EtatDesLieux.objects.get(pk=self.edl.pk)
        self.tout_constater()
        service.valider(self.moi, self.edl.pk)
        with mock.patch.object(service, "_edl", return_value=perimee):
            with self.assertRaises(service.EtatDesLieuxRefuse):
                service.ajouter_piece(self.moi, self.edl.pk, "Cave")
        self.assertFalse(self.edl.pieces.filter(nom="Cave").exists())

    def test_a_stale_piece_never_gets_a_photo_after_validation(self):
        piece = self._perimee()
        with mock.patch.object(service, "_piece", return_value=piece):
            with self.assertRaises(service.EtatDesLieuxRefuse):
                service.ajouter_photo(self.moi, piece.pk, "p.png", image())
        self.assertEqual(PhotoEtatDesLieux.objects.count(), 0)


class RobustesseDesEcransTests(BaseEdl):
    """D-R-07 : réserve disparue = 404 ; taille contrôlée avant lecture ; erreurs typées."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.moi)

    def test_lifting_an_unknown_reserve_is_a_404_through_a_typed_error(self):
        self.assertTrue(issubclass(service.ReserveIntrouvable, service.EtatDesLieuxRefuse))
        reponse = self.client.post(reverse("lever_reserve_etat_lieux", args=[999999]), {"l-motif": "ok"})
        self.assertEqual(reponse.status_code, 404)

    def test_lifting_a_reserve_that_vanishes_after_the_service_refused_is_a_404_not_a_500(self):
        with mock.patch.object(service, "lever_reserve", side_effect=service.EtatDesLieuxRefuse("Le motif de la levée est obligatoire.")):
            reponse = self.client.post(reverse("lever_reserve_etat_lieux", args=[999999]), {"l-motif": ""})
        self.assertEqual(reponse.status_code, 404)

    def test_an_oversized_photo_is_refused_by_the_form_from_its_declared_size(self):
        from md_etat_lieu.forms import PhotoForm
        fichier = SimpleUploadedFile("p.png", image())
        with override_settings(GED_TAILLE_MAX_OCTETS=fichier.size - 1):
            formulaire = PhotoForm({}, {"photo": fichier})
            self.assertFalse(formulaire.is_valid())
        self.assertIn("taille maximale", str(formulaire.errors["photo"]))
