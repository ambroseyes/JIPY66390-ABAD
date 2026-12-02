"""Pannes de base de données sur TOUTES les lectures du graphe, de la recherche, de la qualité, de la maintenance et des relations.

Propriété vérifiée : une panne de lecture n'est JAMAIS transformée en résultat vide ou rassurant (« aucun incident », « aucune anomalie »), ce qui
tromperait un gestionnaire. Chaque service laisse remonter l'erreur ; chaque écran répond par la page d'erreur 500 du projet, sans détail technique.
"""
import secrets
from unittest import mock

from django.db import DatabaseError
from django.urls import reverse

from core.graphe import biens_visibles, chronologie_etendue, relations_du_bien
from core.maintenance import evaluer, prevision_budget
from core.qualite_donnees import analyser_qualite
from core.recherche import (baux_arrivant_a_echeance, biens_avec_incidents_recurrents, biens_du_prestataire, biens_sans_document,
                            rechercher)
from core.relations import biens_lies_au_proprietaire, cout_des_ordres_de_service, travaux_en_attente
from tests.support_graphe import AUJOURDHUI, BaseGraphe

# Marqueur tiré au hasard à chaque exécution : jamais de faux secret littéral dans le dépôt ; le retrouver dans une page serait une fuite.
MARQUEUR_DE_PANNE = "marqueur-" + secrets.token_hex(6)


class ServicesEnPanneTests(BaseGraphe):
    def appels(self):
        fournisseur, proprietaire = self.fournisseur(), self.proprietaire()
        return {
            "core.graphe": {
                "relations_du_bien": lambda: relations_du_bien(self.moi, self.bien),
                "chronologie_etendue": lambda: chronologie_etendue(self.moi, self.bien),
                "biens_visibles": lambda: list(biens_visibles(self.moi)),
            },
            "core.recherche": {
                "rechercher": lambda: rechercher(self.moi, "lilas"),
                "baux_arrivant_a_echeance": lambda: baux_arrivant_a_echeance(self.moi, AUJOURDHUI),
                "biens_avec_incidents_recurrents": lambda: biens_avec_incidents_recurrents(self.moi, aujourd_hui=AUJOURDHUI),
                "biens_du_prestataire": lambda: biens_du_prestataire(self.moi, fournisseur),
                "biens_sans_document": lambda: biens_sans_document(self.moi),
            },
            "core.qualite_donnees": {"analyser_qualite": lambda: analyser_qualite(self.moi, AUJOURDHUI)},
            "core.maintenance": {
                "evaluer": lambda: evaluer(self.moi, AUJOURDHUI),
                "prevision_budget": lambda: prevision_budget(self.moi, self.bien, AUJOURDHUI),
            },
            "core.relations": {
                "biens_lies_au_proprietaire": lambda: biens_lies_au_proprietaire(self.moi, proprietaire),
                "cout_des_ordres_de_service": lambda: cout_des_ordres_de_service(self.moi, self.bien),
                "travaux_en_attente": lambda: travaux_en_attente(self.moi),
            },
        }

    def test_every_read_service_lets_a_database_failure_through_instead_of_returning_an_empty_result(self):
        self.dossier()
        verifies = 0
        for module, services in self.appels().items():
            for nom, appel in services.items():
                with self.subTest(service=f"{module}.{nom}"):
                    appel()  # sans panne, l'appel fonctionne : le test ne se trompe pas de cible
                    with mock.patch(f"{module}.utilisateurs_du_perimetre", side_effect=DatabaseError(MARQUEUR_DE_PANNE)), \
                            self.assertRaises(DatabaseError):
                        appel()
                    verifies += 1
        self.assertEqual(verifies, 14, "tous les services de lecture sont couverts")


class EcransEnPanneTests(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.client.raise_request_exception = False
        self.client.force_login(self.moi)
        self.dossier()

    def verifier_500_sans_detail(self, reponse):
        html = reponse.content.decode()
        self.assertEqual(reponse.status_code, 500)
        for fuite in (MARQUEUR_DE_PANNE, "DatabaseError", "Traceback"):
            self.assertNotIn(fuite, html)

    def test_each_graph_screen_answers_with_the_project_error_page_and_no_technical_detail(self):
        panne = DatabaseError(MARQUEUR_DE_PANNE)
        cas = (
            ("recherche", "core.views_graphe.rechercher", reverse("graphe_recherche") + "?q=lilas"),
            ("fiche d'un bien", "core.views_graphe.bien_visible", reverse("graphe_bien", args=[self.bien.pk])),
            ("qualité", "core.views_graphe.analyser_qualite", reverse("graphe_qualite")),
            ("recherches ciblées", "core.views_graphe.baux_arrivant_a_echeance", reverse("graphe_contexte") + "?vue=baux"),
        )
        for nom, cible, url in cas:
            with self.subTest(ecran=nom), mock.patch(cible, side_effect=panne):
                self.verifier_500_sans_detail(self.client.get(url))

    def test_without_a_fault_the_same_screens_work(self):
        for url in (reverse("graphe_recherche") + "?q=lilas", reverse("graphe_bien", args=[self.bien.pk]), reverse("graphe_qualite"),
                    reverse("graphe_contexte") + "?vue=baux"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
