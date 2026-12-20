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


class PerimetreAgenceTests(FichesDeLAgenceTests):
    """`perimetre_de(user)` : même règle que `fiches_de_l_agence`, sous forme de conditions réutilisables (`.q`) et traversant un lien (`.via`)."""

    def test_the_condition_selects_the_same_records_as_the_helper(self):
        from core.scope import perimetre_de

        make(FICHE_CLASSEUR, self.alice, name="a")
        make(FICHE_CLASSEUR, self.bob, name="c")
        make(FICHE_CLASSEUR, self.seul, name="s")
        for utilisateur in (self.alice, self.bob, self.seul, AnonymousUser(), None):
            with self.subTest(utilisateur=str(utilisateur)):
                attendu = sorted(fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), utilisateur).values_list("name", flat=True))
                obtenu = sorted(FICHE_CLASSEUR.objects.filter(perimetre_de(utilisateur).q).values_list("name", flat=True))
                self.assertEqual(obtenu, attendu)

    def test_the_condition_crosses_a_relation(self):
        from core.scope import perimetre_de
        from md_GED.models import FICHE_DOCUMENT

        classeur_a = make(FICHE_CLASSEUR, self.alice, name="ca")
        classeur_b = make(FICHE_CLASSEUR, self.bob, name="cb")
        make(FICHE_DOCUMENT, self.alice, name="da", classeur=classeur_a)
        make(FICHE_DOCUMENT, self.bob, name="db", classeur=classeur_b)
        noms = sorted(FICHE_DOCUMENT.objects.filter(perimetre_de(self.alice).via("classeur")).values_list("name", flat=True))
        self.assertEqual(noms, ["da"])

    def test_the_perimeter_keeps_its_user(self):
        from core.scope import perimetre_de

        self.assertEqual(perimetre_de(self.alice).user, self.alice)


class PerimetreDUneAgenceTests(FichesDeLAgenceTests):
    def test_an_agency_perimeter_needs_no_signed_in_person(self):
        from core.scope import perimetre_de_l_agence

        make(FICHE_CLASSEUR, self.alice, name="a")
        make(FICHE_CLASSEUR, self.alain, name="b")
        make(FICHE_CLASSEUR, self.bob, name="c")
        noms = sorted(FICHE_CLASSEUR.objects.filter(perimetre_de_l_agence(self.agence).q).values_list("name", flat=True))
        self.assertEqual(noms, ["a", "b"])
