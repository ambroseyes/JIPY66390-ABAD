from django.conf import settings


def public_signup(request):
    """Rend `public_signup` disponible dans les gabarits (lien « Pas encore de compte ? » de la page de connexion)."""
    return {"public_signup": settings.PUBLIC_SIGNUP}


def demo(request):
    """Rend `demo_mode` disponible dans tous les gabarits (bandeau « plateforme de démonstration »)."""
    return {"demo_mode": settings.DEMO_MODE}
