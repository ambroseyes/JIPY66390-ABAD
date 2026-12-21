"""IAM-3, incrément C1 : chaque fiche métier porte l'AGENCE qui la possède (colonne `organisation`), posée à la création depuis l'appartenance de l'auteur.

Étape additive : aucun filtre ne lit encore cette colonne (les incréments suivants le feront). Elle est vide pour un compte sans agence, jamais écrasée si elle est
fournie, et la reprise des fiches existantes la remplit depuis l'agence de l'auteur.
"""
from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase

from core.models import Membre, Organisation, RattacheAUneAgence
from core.rattachement import rattacher_les_fiches
from md_GED.models import FICHE_CLASSEUR
from md_locative.models import FICHE_PROPRIETAIRE_locat
from tests.factories import make

# `identites` : méthodes de connexion de la PERSONNE (fournisseur + sujet) ; elles suivent l'utilisateur, jamais une agence.
# `profils` : données PERSONNELLES de l'utilisateur (identité, coordonnées) ; elles ne dépendent d'aucune agence et ne doivent jamais lui être rattachées.
APPLICATIONS_EXCLUES = {"auth", "contenttypes", "sessions", "admin", "core", "accounts", "profils", "identites"}


def modeles_rattaches_a_un_compte():
    """Modèles métier portant un champ `user` : tous doivent porter aussi l'agence."""
    return [m for m in apps.get_models() if m._meta.app_label not in APPLICATIONS_EXCLUES
            and any(f.name == "user" for f in m._meta.get_fields())]


class GardeTests(TestCase):
    def test_every_account_owned_model_is_also_attached_to_an_agency(self):
        manquants = [m._meta.label for m in modeles_rattaches_a_un_compte() if not issubclass(m, RattacheAUneAgence)]
        self.assertEqual(manquants, [], "un modèle rattaché à un compte doit aussi hériter de RattacheAUneAgence")

    def test_the_column_is_optional_protected_and_not_editable(self):
        champ = FICHE_CLASSEUR._meta.get_field("organisation")
        self.assertTrue(champ.null)
        self.assertFalse(champ.editable)
        self.assertEqual(champ.remote_field.on_delete.__name__, "PROTECT")


class PoseALaCreationTests(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        self.alice = get_user_model().objects.create_user("alice", "a@x.fr")
        Membre.objects.filter(user=self.alice).update(organisation=self.agence)
        self.seul = get_user_model().objects.create_user("seul", "s@x.fr")
        Membre.objects.filter(user=self.seul).delete()

    def test_a_new_record_takes_the_agency_of_its_author(self):
        fiche = make(FICHE_CLASSEUR, self.alice)
        fiche.refresh_from_db()
        self.assertEqual(fiche.organisation, self.agence)

    def test_an_author_without_agency_leaves_it_empty(self):
        fiche = make(FICHE_CLASSEUR, self.seul)
        fiche.refresh_from_db()
        self.assertIsNone(fiche.organisation)

    def test_an_explicit_agency_is_never_overwritten(self):
        fiche = make(FICHE_CLASSEUR, self.alice, organisation=self.autre)
        fiche.refresh_from_db()
        self.assertEqual(fiche.organisation, self.autre)

    def test_updating_does_not_move_a_record_to_the_current_agency_of_its_author(self):
        fiche = make(FICHE_CLASSEUR, self.alice)
        Membre.objects.filter(user=self.alice).update(organisation=self.autre)
        fiche = FICHE_CLASSEUR.objects.get(pk=fiche.pk)
        fiche.save()
        fiche.refresh_from_db()
        self.assertEqual(fiche.organisation, self.agence)

    def test_an_agency_with_records_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        make(FICHE_PROPRIETAIRE_locat, self.alice)
        with self.assertRaises(ProtectedError):
            self.agence.delete()


class ReprisesTests(TestCase):
    def test_existing_records_are_attached_to_the_agency_of_their_author(self):
        agence = Organisation.objects.create(nom="A")
        alice = get_user_model().objects.create_user("alice", "a@x.fr")
        Membre.objects.filter(user=alice).update(organisation=agence)
        fiche = make(FICHE_CLASSEUR, alice)
        FICHE_CLASSEUR.objects.filter(pk=fiche.pk).update(organisation=None)
        seul = get_user_model().objects.create_user("seul", "s@x.fr")
        Membre.objects.filter(user=seul).delete()
        orpheline = make(FICHE_CLASSEUR, seul)
        compte = rattacher_les_fiches(apps)
        fiche.refresh_from_db()
        orpheline.refresh_from_db()
        self.assertEqual(fiche.organisation, agence)
        self.assertIsNone(orpheline.organisation)
        self.assertGreaterEqual(compte, 1)

    def test_the_backfill_can_be_replayed_without_changing_anything(self):
        self.assertEqual(rattacher_les_fiches(apps), 0)
