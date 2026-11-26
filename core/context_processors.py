from django.conf import settings


def public_signup(request):
    """Rend `public_signup` disponible dans les gabarits (lien « Pas encore de compte ? » de la page de connexion)."""
    return {"public_signup": settings.PUBLIC_SIGNUP}


def demo(request):
    """Rend `demo_mode` disponible dans tous les gabarits (bandeau « plateforme de démonstration »)."""
    return {"demo_mode": settings.DEMO_MODE}


def droit_de_suppression(request):
    """Rend `peut_supprimer` disponible dans les gabarits : seul le gérant supprime (décision D9, appliquée par le middleware).

    Les gabarits ne proposent la suppression qu'à lui, pour qu'aucun lien affiché ne mène à un refus.
    """
    from core.models import Role  # import tardif : le modèle dépend de l'application, pas l'inverse
    # Visiteur anonyme, requête sans utilisateur ou compte sans agence (RelatedObjectDoesNotExist est un AttributeError) : pas de membre.
    membre = getattr(getattr(request, "user", None), "membre", None)
    return {"peut_supprimer": membre is not None and membre.role == Role.GERANT}
