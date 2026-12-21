from django import template

from profils.completude import progression

register = template.Library()


@register.inclusion_tag("profils/_progression.html", takes_context=True)
def progression_profil(context, compact: bool = False) -> dict:
    """Jauge de progression du profil et liste « À compléter » ; rien d'affiché pour un visiteur ou un profil complet."""
    user = context["request"].user if "request" in context else None
    if user is None or not user.is_authenticated:
        return {"progression": None}
    resultat = progression(user)
    return {"progression": None if resultat.complet else resultat, "compact": compact}
