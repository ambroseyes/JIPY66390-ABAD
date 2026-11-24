from django.conf import settings


def demo(request):
    """Rend `demo_mode` disponible dans tous les gabarits (bandeau « plateforme de démonstration »)."""
    return {"demo_mode": settings.DEMO_MODE}
