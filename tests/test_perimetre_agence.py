"""IAM-3, incrément C2 : le périmètre d'une fiche est l'AGENCE qui la possède (colonne `organisation`), plus « les comptes membres de l'agence ».

Comportement conservé tant qu'un compte n'a qu'une agence : les membres d'une agence voient les fiches de l'agence, un compte sans agence ne voit que les siennes,
un anonyme rien. Nouveau et voulu : une fiche reste à l'agence qui l'a créée quand son auteur en change.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from core.models import Membre, Organisation
from core.scope import fiches_de_l_agence
from md_GED.models import FICHE_CLASSEUR
from tests.factories import make


class FichesDeLAgenceTests(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="A")
        self.autre = Organisation.objects.create(nom="B")
        User = get_user_model()
        self.alice, self.alain, self.bob = (User.objects.create_user(n, f"{n}@x.fr") for n in ("alice", "alain", "bob"))
        Membre.objects.filter(user__in=[self.alice, self.alain]).update(organisation=self.agence)
        Membre.objects.filter(user=self.bob).update(organisation=self.autre)
        self.seul = User.objects.create_user("seul", "s@x.fr")
        Membre.objects.filter(user=self.seul).delete()

    def noms(self, utilisateur):
        return sorted(fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), utilisateur).values_list("name", flat=True))

    def test_members_see_the_records_of_their_whole_agency_and_nothing_else(self):
        make(FICHE_CLASSEUR, self.alice, name="a")
        make(FICHE_CLASSEUR, self.alain, name="b")
        make(FICHE_CLASSEUR, self.bob, name="c")
        self.assertEqual(self.noms(self.alice), ["a", "b"])
        self.assertEqual(self.noms(self.alain), ["a", "b"])
        self.assertEqual(self.noms(self.bob), ["c"])

    def test_an_account_without_agency_sees_only_its_own_records(self):
        make(FICHE_CLASSEUR, self.seul, name="mienne")
        make(FICHE_CLASSEUR, self.alice, name="autre")
        self.assertEqual(self.noms(self.seul), ["mienne"])

    def test_an_anonymous_visitor_sees_nothing(self):
        make(FICHE_CLASSEUR, self.alice, name="a")
        self.assertEqual(self.noms(AnonymousUser()), [])
        self.assertEqual(self.noms(None), [])

    def test_a_record_stays_with_the_agency_that_created_it_when_its_author_moves(self):
        make(FICHE_CLASSEUR, self.alain, name="de-l-ancienne-agence")
        Membre.objects.filter(user=self.alain).update(organisation=self.autre)
        self.assertEqual(self.noms(self.alice), ["de-l-ancienne-agence"])
        self.assertEqual(self.noms(self.bob), [])

    def test_the_filter_costs_one_query_and_does_not_depend_on_a_prior_lookup(self):
        make(FICHE_CLASSEUR, self.alice, name="a")
        with self.assertNumQueries(1):
            list(fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), self.alice))
