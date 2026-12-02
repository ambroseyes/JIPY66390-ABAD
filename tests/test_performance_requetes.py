"""PERF-1 : le nombre de requêtes SQL d'un écran de liste ne dépend pas du nombre de lignes affichées (pas de N+1).

Méthode : mesurer (voir docs/ops/PERFORMANCE.md), corriger le goulot constaté, garder la mesure comme test de non-régression.
Chaque écran est mesuré avec peu puis beaucoup de lignes ; l'égalité exacte des deux compteurs est l'assertion.
"""
import datetime
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from md_cptable.models import FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, OPERATION_DIVERSE
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import FICHE_PROPRIETAIRE_locat
from tests.factories import make
from tests.support_graphe import BaseGraphe

PEU, BEAUCOUP = 2, 30


class RequetesIndependantesDuVolume(BaseGraphe):
    def requetes(self, nom_de_route):
        self.client.force_login(self.moi)
        with CaptureQueriesContext(connection) as contexte:
            reponse = self.client.get(reverse(nom_de_route))
        self.assertEqual(reponse.status_code, 200)
        return len(contexte)

    def comparer(self, nom_de_route, ajouter):
        ajouter(PEU)
        avant = self.requetes(nom_de_route)
        ajouter(BEAUCOUP)
        apres = self.requetes(nom_de_route)
        self.assertEqual(apres, avant, f"{nom_de_route} : {avant} requêtes pour {PEU} lignes, {apres} pour {PEU + BEAUCOUP}")

    def test_the_accounting_entries_list_does_not_query_per_row(self):
        def ajouter(n):
            for _ in range(n):
                make(OPERATION_DIVERSE, self.moi, debit=Decimal("10.00"), credit=None, date_op=datetime.date(2026, 1, 1),
                     journal=make(FICHE_JOURNAL_COMPTABLE, self.moi), proprio=make(FICHE_PROPRIETAIRE_locat, self.moi))
        self.comparer("list_ODCpt_comptable", ajouter)

    def test_the_accounts_list_does_not_query_per_row(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.moi)
        self.comparer("list_cpt_comptable", lambda n: [make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=classe) for _ in range(n)])

    def test_the_binders_list_counts_documents_without_a_query_per_binder(self):
        def ajouter(n):
            for _ in range(n):
                make(FICHE_DOCUMENT, self.moi, classeur=make(FICHE_CLASSEUR, self.moi))
        self.comparer("list_classGD", ajouter)

    def test_the_binders_list_still_shows_the_right_document_count_per_binder(self):
        classeur = make(FICHE_CLASSEUR, self.moi, name="Baux")
        vide = make(FICHE_CLASSEUR, self.moi, name="Vide")
        for _ in range(3):
            make(FICHE_DOCUMENT, self.moi, classeur=classeur)
        make(FICHE_DOCUMENT, self.etranger, classeur=make(FICHE_CLASSEUR, self.etranger, name="Autre agence"))
        self.client.force_login(self.moi)
        lignes = {c.name: nombre for c, nombre in self.client.get(reverse("list_classGD")).context["lignes"]}
        self.assertEqual(lignes, {"Baux": 3, vide.name: 0})


class PerimetreSansRequeteSeparee(BaseGraphe):
    """Le périmètre de l'agence est une sous-requête de la requête qui l'utilise : le construire ne coûte aucune requête, et il ne peut pas être périmé."""

    def test_building_the_perimeter_costs_no_query_of_its_own(self):
        from core.scope import utilisateurs_du_perimetre
        with self.assertNumQueries(0):
            utilisateurs_du_perimetre(self.moi)

    def test_the_perimeter_follows_a_membership_change_made_after_it_was_built(self):
        from core.models import Membre
        from core.scope import utilisateurs_du_perimetre
        perimetre = utilisateurs_du_perimetre(self.moi)
        self.assertIn(self.collegue, perimetre)
        Membre.objects.filter(user=self.collegue).update(organisation=self.autre_agence)
        self.assertNotIn(self.collegue, utilisateurs_du_perimetre(self.moi))

    def test_a_user_without_agency_sees_only_himself_and_a_visitor_nobody(self):
        from django.contrib.auth.models import AnonymousUser, User

        from core.models import Membre
        from core.scope import utilisateurs_du_perimetre
        Membre.objects.filter(user=self.collegue).delete()
        self.assertEqual(list(utilisateurs_du_perimetre(self.collegue)), [self.collegue])
        self.assertEqual(list(utilisateurs_du_perimetre(AnonymousUser())), [])
        self.assertEqual(list(utilisateurs_du_perimetre(None)), [])
        self.assertEqual(set(utilisateurs_du_perimetre(self.moi)), set(User.objects.filter(membre__organisation=self.agence)))

    def test_the_home_page_does_not_repeat_the_membership_lookup(self):
        self.dossier()
        self.client.force_login(self.moi)
        with CaptureQueriesContext(connection) as contexte:
            self.client.get(reverse("index_annones"))
        recherches = [q for q in contexte.captured_queries if 'FROM "core_membre"' in q["sql"] and 'WHERE "core_membre"."user_id"' in q["sql"]]
        self.assertLessEqual(len(recherches), 3, f"{len(recherches)} recherches de l'appartenance pour une seule page")
