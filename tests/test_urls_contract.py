"""Chaque paramètre d'adresse (`<int:pk>`) doit exister dans la signature de la vue qui le reçoit.

Un renommage d'un côté seulement (adresse ou vue) ne se voit qu'à la première requête, par une erreur 500. Ce test
parcourt toutes les routes du projet et le dit tout de suite.
"""
import inspect
import unittest

from django.urls import URLPattern, URLResolver, get_resolver


def routes(patterns, prefix=""):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from routes(pattern.url_patterns, prefix + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            yield prefix + str(pattern.pattern), pattern


def accepted_names(callback):
    """Les noms de paramètres que la vue accepte, ou None si elle accepte n'importe lesquels (**kwargs)."""
    view_class = getattr(callback, "view_class", None)
    targets = [callback] if view_class is None else [getattr(view_class, verb) for verb in ("get", "post") if hasattr(view_class, verb)]
    names = set()
    for target in targets:
        parameters = inspect.signature(target).parameters
        if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
            return None
        names |= set(parameters)
    return names


class UrlParametersMatchViewSignaturesTests(unittest.TestCase):
    def test_every_converter_name_is_accepted_by_its_view(self):
        checked = 0
        for route, pattern in routes(get_resolver().url_patterns):
            converters = set(pattern.pattern.converters)
            if not converters:
                continue
            checked += 1
            accepted = accepted_names(pattern.callback)
            if accepted is None:
                continue
            with self.subTest(route=route):
                self.assertEqual(converters - accepted, set(), f"paramètre d'adresse inconnu de la vue : {route}")
        self.assertGreater(checked, 30, "trop peu de routes à paramètres vérifiées : le parcours est cassé")
