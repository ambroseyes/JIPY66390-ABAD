"""Filet générique : sur TOUTES les routes GET sans paramètre de l'application, une panne de base (sur les tables métier) ne fuit aucun détail
technique et ne donne jamais une page vide ou une trace. Remplace la relecture vue par vue des anciens écrans (comptabilité, travaux, mandats, finance...).

La panne est une vraie `OperationalError` injectée au niveau du pilote SQL, sur toute requête qui touche une table métier ; l'authentification
et la session restent saines (on teste l'écran, pas la connexion).
"""
import re

from django.db import OperationalError, connection, transaction
from django.urls import URLPattern, URLResolver, get_resolver

from tests.support_graphe import BaseGraphe

MARQUEUR = "detail-secret-de-base"
TABLES_METIER = re.compile(r"\b(md_\w+|annonces_\w+)\b")
FUITES = (MARQUEUR, "OperationalError", "Traceback", "django.db", "SELECT ", 'File "')
ROUTES_IGNOREES = ("/admin/", "/static/", "/media/")


def routes_sans_parametre(patterns=None, prefixe=""):
    for motif in (patterns if patterns is not None else get_resolver().url_patterns):
        chemin = prefixe + str(motif.pattern)
        if isinstance(motif, URLResolver):
            yield from routes_sans_parametre(motif.url_patterns, chemin)
        elif isinstance(motif, URLPattern) and "<" not in chemin and "(" not in chemin and "^" not in chemin and "$" not in chemin:
            yield "/" + chemin.lstrip("/")


class PanneSurToutesLesRoutesTests(BaseGraphe):
    def test_no_route_leaks_a_technical_detail_when_the_business_tables_fail(self):
        self.client.raise_request_exception = False
        self.client.force_login(self.etranger)       # gérant : accès au plus grand nombre d'écrans
        injections = []
        routes_en_panne = 0

        def panne(execute, sql, params, many, context):
            if TABLES_METIER.search(sql):
                injections.append(sql)
                raise OperationalError(MARQUEUR)
            return execute(sql, params, many, context)

        routes = sorted({r for r in routes_sans_parametre() if not r.startswith(ROUTES_IGNOREES)})
        self.assertGreater(len(routes), 20, "le parcours des routes n'a presque rien trouvé : le test est vide")
        for route in routes:
            with self.subTest(route=route), connection.execute_wrapper(panne):
                reponse = self.client.get(route)
                transaction.set_rollback(False)       # la panne est simulée : la base est saine, on remet la transaction du test en état
                page = reponse.content.decode(errors="replace")
                for fuite in FUITES:
                    self.assertNotIn(fuite, page, f"{route} : fuite « {fuite} »")
                if injections:
                    routes_en_panne += 1
                    if reponse.status_code == 200:       # un écran qui répond 200 en panne doit l'AFFIRMER (message lisible), jamais afficher une page normale
                        self.assertIn("momentanément indisponible", page, f"{route} : 200 sans message d'indisponibilité")
                    else:
                        self.assertIn(reponse.status_code, (500, 503, 302, 403, 404), f"{route} : statut inattendu {reponse.status_code}")
                injections.clear()
        self.assertGreater(routes_en_panne, 30, "trop peu de routes ont réellement subi la panne : le test ne prouve rien")
