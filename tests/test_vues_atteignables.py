"""Une classe de vue qu'aucune route ne résout est du code mort : elle se lit comme une fonctionnalité et n'est pourtant jamais exécutée
(les classes `*DemandeDevis` de `md_travaux` ont longtemps servi de copie morte du dossier de travaux). Garde limitée à `md_travaux`."""
import inspect

from django.test import SimpleTestCase
from django.urls import URLPattern, URLResolver, get_resolver
from django.views.generic.base import View

import md_travaux.views as vues


def classes_routees():
    atteintes = set()

    def parcourir(motifs):
        for motif in motifs:
            if isinstance(motif, URLResolver):
                parcourir(motif.url_patterns)
            elif isinstance(motif, URLPattern) and hasattr(motif.callback, "view_class"):
                atteintes.add(motif.callback.view_class)

    parcourir(get_resolver().url_patterns)
    return atteintes


class VuesDeTravauxTests(SimpleTestCase):
    def test_the_inspection_finds_the_routed_views(self):
        self.assertIn(vues.ListDossierTravaux, classes_routees())

    def test_every_view_class_of_the_travaux_module_is_reached_by_a_route(self):
        definies = [c for _, c in inspect.getmembers(vues, inspect.isclass)
                    if issubclass(c, View) and c.__module__ == vues.__name__]
        mortes = sorted(c.__name__ for c in definies if c not in classes_routees())
        self.assertEqual(mortes, [], "classes de vue que rien ne route : à supprimer")
