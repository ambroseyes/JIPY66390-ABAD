"""Pose, pour chaque requête, le contexte d'agence dans la transaction de la requête (PostgreSQL, si RLS_ENABLED).

Placé APRÈS `AgenceActiveMiddleware` (qui fixe l'agence active d'après la session). Désactivé par défaut : sans le réglage, ce middleware ne fait rien
et le comportement de l'application est inchangé. Les vérifications applicatives (`core.scope`) restent en place : RLS est une seconde barrière.

Ce que fait l'activation : la requête s'exécute dans une transaction (comme ATOMIC_REQUESTS) ; un contexte `(agence active, compte)` y est posé
avec `set_config(..., true)` ; un statut 5xx annule la transaction. Anonyme ou sans agence : contexte vide, donc aucune ligne protégée.
Limite connue : une réponse en flux qui lit la base APRÈS le retour du middleware s'exécute hors transaction, donc sans contexte (aucune ligne).
"""
from django.conf import settings
from django.db import connection, transaction

from core.agence_active import adhesion_active
from isolation_rls.contexte import poser


class ContexteRLSMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, "RLS_ENABLED", False) or connection.vendor != "postgresql":
            return self.get_response(request)
        user = getattr(request, "user", None)
        organisation_id = utilisateur_id = None
        if user is not None and user.is_authenticated:
            utilisateur_id = user.pk
            organisation_id = adhesion_active(user).values_list("organisation_id", flat=True).first()
        with transaction.atomic():
            poser(organisation_id, utilisateur_id)
            response = self.get_response(request)
            if response.status_code >= 500:
                transaction.set_rollback(True)
        return response
