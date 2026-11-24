"""Suppression en deux temps : une requête GET n'écrit jamais, seul le POST supprime.

Pourquoi : une suppression déclenchée par GET contourne la protection CSRF, car un simple lien ou une
image placés sur un site tiers suffisent à l'exécuter avec la session d'un utilisateur connecté
(audit SEC-03, invariant n° 14 : confirmation puis POST).

Contrat : la vue qui utilise ce mixin
  - définit `get_model(request, <argument de l'URL>)`, qui limite la recherche au compte connecté et
    lève Http404 sinon ;
  - définit `post(...)`, qui supprime, enregistre un message et redirige ;
  - renseigne `libelle`, `retour` (nom de la route de la liste), `libelle_retour` et `nav_actif`.
"""
from django.shortcuts import render


def _describe(objet):
    """Texte à montrer pour l'objet ; un `__str__` défectueux ne doit pas empêcher la confirmation."""
    try:
        return str(objet)
    except (AttributeError, TypeError, ValueError):
        return f"{objet._meta.verbose_name} n° {objet.pk}"


class ConfirmDeleteMixin:
    libelle = "cet élément"
    retour = None
    libelle_retour = "Retour à la liste"
    nav_actif = None
    template_confirmation = "confirmer_suppression.html"

    def extra_details(self, objet):
        """Lignes (étiquette, valeur) à ajouter à la confirmation, par exemple ce qui empêchera la suppression."""
        return []

    def get_model(self, request, **kwargs):
        """À redéfinir : l'objet à supprimer, limité au compte connecté (Http404 sinon)."""
        raise NotImplementedError

    def get(self, request, *args, **kwargs):
        # Les arguments de l'URL portent le même nom que ceux de get_model (classe_id, cpt_id, id…).
        objet = self.get_model(request, **kwargs)
        return render(request, self.template_confirmation, {
            "nav_actif": self.nav_actif,
            "titre": f"Supprimer {self.libelle}",
            "question": f"Voulez-vous vraiment supprimer {self.libelle} ? Cette action est définitive.",
            "details": [("Élément", _describe(objet)), *self.extra_details(objet)],
            "retour": self.retour,
            "libelle_retour": self.libelle_retour,
            "bouton": "Supprimer définitivement",
        })
