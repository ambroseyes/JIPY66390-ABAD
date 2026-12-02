"""Chaînage des échéances : liens précédente / suivante sur la page de détail, et trace d'audit de la suppression.

Avant : une suivante détachée par la suppression de sa précédente ne se voyait nulle part, et supprimer une échéance n'était pas tracé.
Règles FICTIVES seulement (aucune règle légale).
"""
import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT

D = datetime.date
TITRE = "Contrôle périodique fictif"
NOTES = "notes qui ne doivent jamais apparaître dans l'audit"


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")     # gérante, agence A
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # collaborateur, agence A
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # gérante, agence C
        Membre.objects.filter(user=self.bob).update(organisation=self.alice.membre.organisation, role=Role.COLLABORATEUR)
        self.today = timezone.localdate()
        self.premiere = EcheanceConformite.objects.create(user=self.alice, intitule=TITRE, notes=NOTES, date_echeance=D(2025, 1, 31),
                                                          statut=EcheanceConformite.FAIT, date_realisation=D(2025, 1, 31))
        self.seconde = EcheanceConformite.objects.create(user=self.alice, intitule=TITRE, date_echeance=D(2026, 1, 31),
                                                         precedente=self.premiere)
        self.client.force_login(self.alice)

    def detail(self, echeance):
        return self.client.get(reverse("detail_echeance_conformite", args=[echeance.pk]))

    def evenements(self, operation):
        return [e for e in AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE) if e.details.get("operation") == operation]


class LiensTests(Base):
    def test_the_second_deadline_links_to_the_previous_one(self):
        page = self.detail(self.seconde)
        self.assertContains(page, "Échéance précédente")
        self.assertContains(page, reverse("detail_echeance_conformite", args=[self.premiere.pk]))

    def test_the_first_deadline_links_to_the_next_one(self):
        page = self.detail(self.premiere)
        self.assertContains(page, "Échéance suivante")
        self.assertContains(page, reverse("detail_echeance_conformite", args=[self.seconde.pk]))

    def test_the_first_deadline_has_no_previous_link_and_the_last_has_no_next_link(self):
        self.assertNotContains(self.detail(self.premiere), "Échéance précédente")
        self.assertNotContains(self.detail(self.seconde), "Échéance suivante")

    def test_a_standalone_deadline_shows_no_chain_at_all(self):
        seule = EcheanceConformite.objects.create(user=self.alice, intitule="Seule", date_echeance=D(2026, 5, 5))
        page = self.detail(seule)
        self.assertNotContains(page, "Échéance précédente")
        self.assertNotContains(page, "Échéance suivante")

    def test_a_standalone_deadline_renders_no_empty_chain_block(self):
        seule = EcheanceConformite.objects.create(user=self.alice, intitule="Seule", date_echeance=D(2026, 5, 5))
        self.assertNotContains(self.detail(seule), 'class="serie"')

    def test_a_successor_of_another_agency_is_never_linked_from_the_first_deadline(self):
        EcheanceConformite.objects.filter(pk=self.seconde.pk).update(precedente=None)   # une seule suivante par échéance (contrainte)
        etrangere = EcheanceConformite.objects.create(user=self.carol, intitule="Autre agence", date_echeance=D(2026, 1, 31),
                                                      precedente=self.premiere)
        page = self.detail(self.premiere)
        self.assertNotContains(page, "Échéance suivante")
        self.assertNotContains(page, reverse("detail_echeance_conformite", args=[etrangere.pk]))

    def test_the_link_shows_the_date_of_the_linked_deadline(self):
        self.assertContains(self.detail(self.seconde), "31/01/2025")
        self.assertContains(self.detail(self.premiere), "31/01/2026")

    def test_a_link_to_a_deadline_of_another_agency_is_never_shown(self):
        etrangere = EcheanceConformite.objects.create(user=self.carol, intitule="Autre agence", date_echeance=D(2024, 1, 1))
        EcheanceConformite.objects.filter(pk=self.seconde.pk).update(precedente=etrangere)
        page = self.detail(self.seconde)
        self.assertNotContains(page, "Échéance précédente")
        self.assertNotContains(page, reverse("detail_echeance_conformite", args=[etrangere.pk]))

    def test_the_links_are_visible_to_a_collaborator_of_the_same_agency(self):
        self.client.force_login(self.bob)
        self.assertContains(self.detail(self.seconde), "Échéance précédente")


class SuppressionTests(Base):
    def supprimer(self, echeance, utilisateur=None):
        if utilisateur is not None:
            self.client.force_login(utilisateur)
        return self.client.post(reverse("supprimer_echeance_conformite", args=[echeance.pk]), follow=True)

    def test_deleting_a_deadline_is_audited_with_ids_only(self):
        pk = self.seconde.pk
        reponse = self.supprimer(self.seconde)
        self.assertNotIn("n'est plus reliée", " ".join(str(m) for m in reponse.context["messages"]),
                         "rien n'est détaché : le message ne doit pas apparaître")
        (evenement,) = self.evenements("supprimee")
        self.assertEqual(evenement.objet_id, str(pk))
        self.assertEqual(evenement.details["precedente"], self.premiere.pk)
        self.assertIsNone(evenement.details["suivante_detachee"])
        self.assertNotIn(NOTES, str(evenement.details))
        self.assertNotIn(TITRE, str(evenement.details))

    def test_deleting_a_deadline_that_has_a_successor_says_so_and_keeps_the_successor(self):
        reponse = self.supprimer(self.premiere)
        textes = " ".join(str(m) for m in reponse.context["messages"])
        self.assertIn("n'est plus reliée", textes)
        self.seconde.refresh_from_db()
        self.assertIsNone(self.seconde.precedente_id)
        (evenement,) = self.evenements("supprimee")
        self.assertEqual(evenement.details["suivante_detachee"], self.seconde.pk)

    def test_the_audit_trace_is_written_once_and_only_after_the_deletion(self):
        self.supprimer(self.seconde)
        self.assertFalse(EcheanceConformite.objects.filter(pk=self.seconde.pk).exists())
        self.assertEqual(len(self.evenements("supprimee")), 1)

    def test_a_deletion_refused_because_of_attached_pieces_is_not_audited_as_a_deletion(self):
        FICHE_DOCUMENT.objects.create(user=self.alice, name="Pièce", echeance_conformite=self.seconde,
                                      fichier=_fichier())
        self.supprimer(self.seconde)
        self.assertTrue(EcheanceConformite.objects.filter(pk=self.seconde.pk).exists())
        self.assertEqual(self.evenements("supprimee"), [])

    def test_deleting_a_deadline_of_another_agency_is_a_404_and_leaves_no_trace(self):
        self.client.force_login(self.carol)
        reponse = self.client.post(reverse("supprimer_echeance_conformite", args=[self.seconde.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(EcheanceConformite.objects.filter(pk=self.seconde.pk).exists())
        self.assertEqual(self.evenements("supprimee"), [])

    def test_a_collaborator_cannot_delete_and_nothing_is_audited_as_a_deletion(self):
        self.client.force_login(self.bob)
        reponse = self.client.post(reverse("supprimer_echeance_conformite", args=[self.seconde.pk]))
        self.assertEqual(reponse.status_code, 403)
        self.assertTrue(EcheanceConformite.objects.filter(pk=self.seconde.pk).exists())
        self.assertEqual(self.evenements("supprimee"), [])

    def test_an_audit_failure_never_undoes_the_deletion(self):
        with mock.patch("md_conformite.views.record", side_effect=OSError("piste indisponible")):
            reponse = self.client.post(reverse("supprimer_echeance_conformite", args=[self.seconde.pk]))
        self.assertFalse(EcheanceConformite.objects.filter(pk=self.seconde.pk).exists())
        self.assertIn(reponse.status_code, (200, 302, 500))


def _fichier():
    return SimpleUploadedFile("piece.pdf", b"%PDF-1.4 piece de test", content_type="application/pdf")
