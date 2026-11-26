"""P5.2 : pièces jointes aux échéances de conformité, par la GED privée existante.

Hypothèses déclarées (aucun entretien) : une pièce est un document de la GED (même stockage privé, mêmes types et taille de
fichier, même téléchargement tracé) rattaché à UNE échéance ; une échéance qui a des pièces ne se supprime pas tant que les
pièces existent (RESTRICT, comme le reste de B3) ; l'outil conserve des pièces, il n'en tire aucune conclusion de conformité.
"""
import datetime
import errno
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, models
from django.db.models import RestrictedError
from django.test import TestCase, override_settings
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT

TODAY = datetime.date.today()
INTITULE = "Contrôle annuel de la chaudière"
NOM_PIECE = "Attestation d'entretien 2026"
CONTENU = b"%PDF-1.4 piece de test"


def fichier(nom="attestation.pdf", contenu=CONTENU):
    return SimpleUploadedFile(nom, contenu, content_type="application/pdf")


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")     # gérante, agence A
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # collaborateur, agence A
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")           # lecture seule, agence A
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # gérante, agence C
        agence = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agence, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agence, role=Role.LECTURE_SEULE)
        self.echeance = EcheanceConformite.objects.create(user=self.alice, intitule=INTITULE, date_echeance=TODAY)

    def deposer(self, echeance=None, nom=NOM_PIECE, **kw):
        echeance = echeance or self.echeance
        return self.client.post(reverse("detail_echeance_conformite", args=[echeance.pk]),
                                {"name": nom, "fichier": kw.get("fichier", fichier())})

    def piece(self, user=None, nom=NOM_PIECE, **kw):
        """Une pièce déjà déposée (créée directement, pour préparer un cas)."""
        return FICHE_DOCUMENT.objects.create(user=user or self.alice, name=nom, fichier=fichier(),
                                             echeance_conformite=kw.get("echeance", self.echeance))


class ModelTests(Base):
    def test_the_link_is_optional_and_restricts_the_deletion_of_the_deadline(self):
        champ = FICHE_DOCUMENT._meta.get_field("echeance_conformite")
        self.assertTrue(champ.null and champ.blank)
        self.assertIs(champ.remote_field.on_delete, models.RESTRICT)
        self.piece()
        with self.assertRaises(RestrictedError):
            self.echeance.delete()

    def test_deleting_the_whole_account_still_works_with_pieces(self):
        self.piece()
        self.alice.delete()
        self.assertEqual((EcheanceConformite.objects.count(), FICHE_DOCUMENT.objects.count()), (0, 0))


class DetailTests(Base):
    def test_the_detail_page_shows_the_deadline_its_pieces_and_the_limits_of_the_tool(self):
        self.piece()
        self.client.force_login(self.bob)                     # collègue : voit la pièce d'Alice
        page = self.client.get(reverse("detail_echeance_conformite", args=[self.echeance.pk])).content.decode()
        self.assertIn(INTITULE, page)
        self.assertIn("Attestation d&#x27;entretien 2026", page)
        self.assertIn("ne tire aucune conclusion", page)

    def test_a_piece_of_another_deadline_is_not_shown(self):
        autre = EcheanceConformite.objects.create(user=self.alice, intitule="Autre", date_echeance=TODAY)
        self.piece(nom="Pièce de l'autre", echeance=autre)
        self.client.force_login(self.alice)
        page = self.client.get(reverse("detail_echeance_conformite", args=[self.echeance.pk])).content.decode()
        self.assertNotIn("Pièce de l&#x27;autre", page)

    def test_another_agency_gets_a_404_to_read_or_to_upload(self):
        self.client.force_login(self.carol)
        self.assertEqual(self.client.get(reverse("detail_echeance_conformite", args=[self.echeance.pk])).status_code, 404)
        self.assertEqual(self.deposer().status_code, 404)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)

    def test_an_unknown_deadline_is_a_404(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("detail_echeance_conformite", args=[987654])).status_code, 404)

    def test_the_list_links_to_the_detail_and_counts_the_pieces(self):
        self.piece()
        self.piece(nom="Deuxième")
        self.client.force_login(self.alice)
        page = self.client.get(reverse("liste_echeances_conformite")).content.decode()
        self.assertIn(reverse("detail_echeance_conformite", args=[self.echeance.pk]), page)
        self.assertIn("2 pièces", page)


class UploadTests(Base):
    def test_a_collaborator_uploads_a_piece_stored_privately_and_audited(self):
        self.client.force_login(self.bob)
        self.assertEqual(self.deposer().status_code, 302)
        document = FICHE_DOCUMENT.objects.get()
        self.assertEqual((document.user, document.echeance_conformite, document.name), (self.bob, self.echeance, NOM_PIECE))
        racine = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
        self.assertTrue(Path(document.fichier.path).resolve().is_relative_to(racine))
        evenement = AuditEvent.objects.get(action=Action.ECHEANCE_CONFORMITE, details__operation="piece_ajoutee")
        self.assertEqual(evenement.objet_id, str(self.echeance.pk))
        self.assertNotIn(NOM_PIECE, str(evenement.details))

    def test_a_forbidden_type_an_empty_file_and_an_oversized_file_are_refused(self):
        self.client.force_login(self.alice)
        cas = {"exécutable": fichier("virus.exe"), "vide": fichier(contenu=b""), "sans extension": fichier("piece")}
        for nom, f in cas.items():
            with self.subTest(cas=nom):
                self.assertEqual(self.deposer(nom=f"Pièce {nom}", fichier=f).status_code, 200)
        with override_settings(GED_TAILLE_MAX_OCTETS=len(CONTENU) - 1):
            self.assertEqual(self.deposer(nom="Trop gros").status_code, 200)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)

    def test_the_name_and_the_file_are_required(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.post(reverse("detail_echeance_conformite", args=[self.echeance.pk]),
                                          {"name": "", "fichier": fichier()}).status_code, 200)
        self.assertEqual(self.client.post(reverse("detail_echeance_conformite", args=[self.echeance.pk]),
                                          {"name": NOM_PIECE}).status_code, 200)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)

    def test_a_name_used_in_the_same_agency_is_refused_and_in_another_agency_is_not_disclosed(self):
        self.piece(user=self.alice)
        self.client.force_login(self.bob)                                   # même agence : refusé
        self.assertEqual(self.deposer().status_code, 200)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 1)
        autre = EcheanceConformite.objects.create(user=self.carol, intitule="Agence C", date_echeance=TODAY)
        self.client.force_login(self.carol)                                 # autre agence : aucun refus, rien de révélé
        self.assertEqual(self.deposer(echeance=autre).status_code, 302)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 2)

    def test_a_storage_failure_is_explained_without_revealing_the_server_path(self):
        self.client.force_login(self.alice)
        with mock.patch.object(FICHE_DOCUMENT, "save", side_effect=OSError("/var/interne/secret-disque")):
            reponse = self.deposer()
        self.assertEqual(reponse.status_code, 200)
        page = reponse.content.decode()
        self.assertIn("n&#x27;a pas pu être enregistré", page)
        self.assertNotIn("secret-disque", page)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)
        self.assertFalse(AuditEvent.objects.filter(details__operation="piece_ajoutee").exists())

    def test_a_name_taken_by_a_simultaneous_upload_is_refused_cleanly(self):
        self.client.force_login(self.alice)
        with mock.patch.object(FICHE_DOCUMENT, "save", side_effect=IntegrityError("doublon")):
            reponse = self.deposer()
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "existe déjà dans votre agence")

    def test_read_only_user_cannot_upload(self):
        self.client.force_login(self.lea)
        self.assertEqual(self.client.get(reverse("detail_echeance_conformite", args=[self.echeance.pk])).status_code, 200)
        self.assertEqual(self.deposer().status_code, 403)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)

    def test_a_forged_deadline_or_owner_in_the_post_is_ignored(self):
        autre = EcheanceConformite.objects.create(user=self.carol, intitule="Agence C", date_echeance=TODAY)
        self.client.force_login(self.alice)
        self.client.post(reverse("detail_echeance_conformite", args=[self.echeance.pk]),
                         {"name": NOM_PIECE, "fichier": fichier(), "echeance_conformite": autre.pk, "user": self.carol.pk})
        document = FICHE_DOCUMENT.objects.get()
        self.assertEqual((document.echeance_conformite, document.user), (self.echeance, self.alice))

    def test_a_piece_can_be_downloaded_from_the_page_by_the_agency_only(self):
        self.client.force_login(self.alice)
        self.deposer()
        document = FICHE_DOCUMENT.objects.get()
        lien = reverse("telecharger_docGD", args=[document.pk])
        self.assertIn(lien, self.client.get(reverse("detail_echeance_conformite", args=[self.echeance.pk])).content.decode())
        reponse = self.client.get(lien)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("attachment", reponse["Content-Disposition"])
        self.assertEqual(b"".join(reponse.streaming_content), CONTENU)
        self.client.force_login(self.carol)
        self.assertEqual(self.client.get(lien).status_code, 404)


class FileIOFailureTests(Base):
    """Échecs d'entrée-sortie FICHIER, au niveau du vrai stockage privé (pas seulement la base) : dépôt, téléchargement, suppression."""
    CHEMIN_DU_SERVEUR = "/var/interne/secret-disque"

    def fichiers_du_stockage(self):
        racine = Path(settings.PRIVATE_MEDIA_ROOT)
        return sorted(str(f) for f in racine.rglob("*") if f.is_file()) if racine.exists() else []

    def test_a_write_failure_of_the_real_storage_is_explained_and_leaves_no_trace(self):
        self.client.force_login(self.alice)
        avant = self.fichiers_du_stockage()
        for erreur in (OSError(self.CHEMIN_DU_SERVEUR), OSError(errno.ENOSPC, "No space left on device", self.CHEMIN_DU_SERVEUR),
                       PermissionError(errno.EACCES, "Permission denied", self.CHEMIN_DU_SERVEUR)):
            with self.subTest(erreur=type(erreur).__name__, errno=erreur.errno), \
                    mock.patch("md_GED.storage.StockagePrive._save", side_effect=erreur), \
                    self.assertLogs("md_conformite.views", level="ERROR"):
                reponse = self.deposer(nom=f"Pièce {erreur.errno}")
            self.assertEqual(reponse.status_code, 200)
            page = reponse.content.decode()
            self.assertIn("n&#x27;a pas pu être enregistré", page)
            self.assertNotIn("secret-disque", page)
            self.assertNotIn("Permission denied", page)
            self.assertNotIn("No space left", page)
        self.assertEqual(FICHE_DOCUMENT.objects.count(), 0)
        self.assertEqual(self.fichiers_du_stockage(), avant)
        self.assertFalse(AuditEvent.objects.filter(details__operation="piece_ajoutee").exists())

    def test_a_missing_file_gives_a_404_and_other_read_errors_a_clean_500(self):
        self.client.force_login(self.alice)
        document = self.piece()
        lien = reverse("telecharger_docGD", args=[document.pk])
        Path(document.fichier.path).unlink()                              # fichier disparu du disque
        self.assertEqual(self.client.get(lien).status_code, 404)
        for erreur in (PermissionError(errno.EACCES, "Permission denied", self.CHEMIN_DU_SERVEUR),
                       OSError(errno.EIO, "Input/output error", self.CHEMIN_DU_SERVEUR)):
            with self.subTest(erreur=type(erreur).__name__), mock.patch("django.db.models.fields.files.FieldFile.open", side_effect=erreur):
                reponse = self.client.get(lien)
            self.assertEqual(reponse.status_code, 500)
            page = reponse.content.decode()
            for fuite in ("secret-disque", "Permission denied", "Input/output error", "Traceback"):
                self.assertNotIn(fuite, page)

    def test_a_failure_to_remove_the_file_still_removes_the_row_and_is_logged_without_reaching_the_user(self):
        self.client.force_login(self.alice)
        document = self.piece()
        with mock.patch("md_GED.storage.StockagePrive.delete", side_effect=PermissionError(errno.EACCES, "Permission denied", self.CHEMIN_DU_SERVEUR)), \
                self.assertLogs("md_GED.views", level="ERROR"):
            reponse = self.client.post(reverse("supprimer_docGD", args=[document.pk]), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(FICHE_DOCUMENT.objects.filter(pk=document.pk).exists())
        self.assertNotIn("secret-disque", reponse.content.decode())


class DeletionTests(Base):
    def test_a_deadline_with_pieces_is_not_deleted_and_the_pieces_are_kept(self):
        document = self.piece()
        self.client.force_login(self.alice)
        reponse = self.client.post(reverse("supprimer_echeance_conformite", args=[self.echeance.pk]), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(EcheanceConformite.objects.filter(pk=self.echeance.pk).exists())
        self.assertTrue(FICHE_DOCUMENT.objects.filter(pk=document.pk).exists())
        self.assertIn("supprimez-les d'abord", " ".join(str(m) for m in reponse.context["messages"]))

    def test_the_confirmation_page_announces_the_pieces_that_block_the_deletion(self):
        self.piece()
        self.client.force_login(self.alice)
        page = self.client.get(reverse("supprimer_echeance_conformite", args=[self.echeance.pk])).content.decode()
        self.assertIn("1 pièce", page)
        self.assertIn("suppression impossible", page)

    def test_a_deadline_without_piece_is_still_deleted(self):
        self.client.force_login(self.alice)
        self.client.post(reverse("supprimer_echeance_conformite", args=[self.echeance.pk]))
        self.assertFalse(EcheanceConformite.objects.filter(pk=self.echeance.pk).exists())

    def test_a_piece_added_between_the_check_and_the_deletion_is_refused_cleanly(self):
        self.client.force_login(self.alice)
        with mock.patch.object(EcheanceConformite, "delete", side_effect=RestrictedError("pièce apparue", set())):
            reponse = self.client.post(reverse("supprimer_echeance_conformite", args=[self.echeance.pk]), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(EcheanceConformite.objects.filter(pk=self.echeance.pk).exists())

    def test_deleting_the_piece_through_the_gallery_then_the_deadline_works(self):
        document = self.piece()
        self.client.force_login(self.alice)
        self.client.post(reverse("supprimer_docGD", args=[document.pk]))
        self.client.post(reverse("supprimer_echeance_conformite", args=[self.echeance.pk]))
        self.assertFalse(EcheanceConformite.objects.exists())
