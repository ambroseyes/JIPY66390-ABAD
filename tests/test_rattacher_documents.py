"""Documents orphelins (B3, F1) : la commande `rattacher_documents` les liste puis les rattache à la main, sans jamais deviner.

La migration B3 reprend le propriétaire quand tous les liens concordent ; les autres documents restent sans propriétaire,
donc invisibles. La commande laisse un humain décider : `--lister` montre les orphelins par numéro (jamais un nom ni un fichier),
`--document N --utilisateur ADRESSE` en rattache un, en refusant ce qui sortirait de l'agence et en laissant une trace d'audit.
"""
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from audit.models import Action, AuditEvent
from core.models import Membre
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat, FICHE_PROPRIETAIRE_locat
from tests.factories import make

NOM_PRIVE = "Testament de Madame Exemple"


def run(**options):
    out = StringIO()
    call_command("rattacher_documents", stdout=out, stderr=StringIO(), **options)
    return out.getvalue()


def orphan(owner, **links):
    """Un document créé pour `owner` puis rendu orphelin, comme avant la migration B3."""
    document = make(FICHE_DOCUMENT, owner, name=NOM_PRIVE, **links)
    FICHE_DOCUMENT.objects.filter(pk=document.pk).update(user=None)
    document.refresh_from_db()
    return document


class OrphanDocumentsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice@agence-a.fr", "alice@agence-a.fr")
        cls.carole = User.objects.create_user("carole@agence-a.fr", "carole@agence-a.fr")
        Membre.objects.filter(user=cls.carole).update(organisation=cls.alice.membre.organisation)
        cls.bob = User.objects.create_user("bob@agence-b.fr", "bob@agence-b.fr")

    # -- lister -------------------------------------------------------------------------------------------------
    def test_listing_says_so_when_there_is_no_orphan(self):
        self.assertIn("Aucun document sans propriétaire", run(lister=True))

    def test_listing_shows_orphans_by_number_with_their_links_and_never_a_name(self):
        proprio = make(FICHE_PROPRIETAIRE_locat, self.alice)
        document = orphan(self.alice, proprietaire=proprio)
        texte = run(lister=True)
        self.assertIn(f"n°{document.pk}", texte)
        self.assertIn(f"proprietaire n°{proprio.pk}", texte)
        self.assertNotIn(NOM_PRIVE, texte)
        self.assertTrue(document.fichier.name)  # témoin : le document a bien un nom de fichier
        self.assertNotIn(document.fichier.name, texte)

    def test_listing_marks_the_links_that_cannot_be_checked(self):
        document = orphan(self.alice, bien=make(FICHE_BIEN_LOCATIVE_locat, self.alice))
        self.assertIn("non vérifiable", run(lister=True))
        self.assertIn(f"n°{document.pk}", run(lister=True))

    def test_listing_writes_nothing(self):
        orphan(self.alice)
        avant = (FICHE_DOCUMENT.objects.filter(user__isnull=True).count(), AuditEvent.objects.count())
        run(lister=True)
        self.assertEqual(avant, (FICHE_DOCUMENT.objects.filter(user__isnull=True).count(), AuditEvent.objects.count()))

    # -- rattacher ----------------------------------------------------------------------------------------------
    def test_an_orphan_is_attached_to_the_chosen_account_and_the_action_is_audited(self):
        document = orphan(self.alice)
        run(document=document.pk, utilisateur="Alice@Agence-A.fr")
        document.refresh_from_db()
        self.assertEqual(document.user, self.alice)
        evenement = AuditEvent.objects.filter(action=Action.DOCUMENT_RATTACHE).get()
        self.assertEqual(evenement.objet_id, str(document.pk))
        self.assertNotIn(NOM_PRIVE, str(evenement.details))
        self.assertNotIn("alice@agence-a.fr", str(evenement.details))

    def test_the_attachment_is_refused_when_a_checkable_link_belongs_to_another_agency(self):
        proprio_de_bob = make(FICHE_PROPRIETAIRE_locat, self.bob)
        document = orphan(self.bob, proprietaire=proprio_de_bob)
        with self.assertRaisesMessage(CommandError, "autre agence"):
            run(document=document.pk, utilisateur="alice@agence-a.fr")
        document.refresh_from_db()
        self.assertIsNone(document.user)
        self.assertFalse(AuditEvent.objects.filter(action=Action.DOCUMENT_RATTACHE).exists())

    def test_a_lease_of_another_agency_blocks_the_attachment_too(self):
        bail_de_bob = make(FICHE_CONTRAT_BAIL_locat, self.bob)
        document = orphan(self.bob, bail=bail_de_bob)
        with self.assertRaisesMessage(CommandError, "autre agence"):
            run(document=document.pk, utilisateur="alice@agence-a.fr")
        document.refresh_from_db()
        self.assertIsNone(document.user)

    def test_a_colleague_of_the_same_agency_is_accepted(self):
        proprio = make(FICHE_PROPRIETAIRE_locat, self.alice)
        document = orphan(self.alice, proprietaire=proprio)
        run(document=document.pk, utilisateur="carole@agence-a.fr")
        document.refresh_from_db()
        self.assertEqual(document.user, self.carole)

    def test_a_document_that_already_has_an_owner_is_never_overwritten(self):
        document = make(FICHE_DOCUMENT, self.alice)
        with self.assertRaisesMessage(CommandError, "déjà un propriétaire"):
            run(document=document.pk, utilisateur="bob@agence-b.fr")
        document.refresh_from_db()
        self.assertEqual(document.user, self.alice)

    def test_unknown_document_and_unknown_account_are_refused_without_echoing_the_address(self):
        with self.assertRaisesMessage(CommandError, "Aucun document"):
            run(document=999999, utilisateur="alice@agence-a.fr")
        document = orphan(self.alice)
        with self.assertRaises(CommandError) as ctx:
            run(document=document.pk, utilisateur="inconnu@agence-z.fr")
        self.assertNotIn("inconnu@agence-z.fr", str(ctx.exception))
        document.refresh_from_db()
        self.assertIsNone(document.user)

    def test_a_name_already_used_in_the_target_account_is_refused_and_nothing_changes(self):
        document = orphan(self.alice)
        make(FICHE_DOCUMENT, self.alice, name=NOM_PRIVE)  # après : un orphelin (compte NULL) ne heurte aucune contrainte
        with self.assertRaises(CommandError) as ctx:
            run(document=document.pk, utilisateur="alice@agence-a.fr")
        self.assertNotIn(NOM_PRIVE, str(ctx.exception))
        document.refresh_from_db()
        self.assertIsNone(document.user)

    def test_a_document_attached_by_someone_else_in_the_meantime_is_not_overwritten(self):
        document = orphan(self.alice)
        from core.scope import utilisateurs_du_perimetre as reel

        def perimetre_puis_rattachement_concurrent(user):
            FICHE_DOCUMENT.objects.filter(pk=document.pk).update(user=self.bob)  # l'autre personne passe juste avant l'écriture
            return reel(user)

        with mock.patch("core.management.commands.rattacher_documents.utilisateurs_du_perimetre",
                        side_effect=perimetre_puis_rattachement_concurrent):
            with self.assertRaisesMessage(CommandError, "vient d'être rattaché"):
                run(document=document.pk, utilisateur="alice@agence-a.fr")
        document.refresh_from_db()
        self.assertEqual(document.user, self.bob)
        self.assertFalse(AuditEvent.objects.filter(action=Action.DOCUMENT_RATTACHE).exists())

    def test_arguments_must_be_a_listing_or_a_complete_attachment(self):
        for options in ({}, {"document": 1}, {"utilisateur": "alice@agence-a.fr"},
                        {"lister": True, "document": 1, "utilisateur": "alice@agence-a.fr"}):
            with self.subTest(options=options), self.assertRaises(CommandError):
                run(**options)

    def test_an_attached_document_is_visible_to_its_new_owner_again(self):
        document = orphan(self.alice)
        self.assertFalse(FICHE_DOCUMENT.objects.filter(user=self.alice, pk=document.pk).exists())
        run(document=document.pk, utilisateur="alice@agence-a.fr")
        self.assertTrue(FICHE_DOCUMENT.objects.filter(user=self.alice, pk=document.pk).exists())
