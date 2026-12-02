"""Périmètre d'accès : l'organisation de l'utilisateur (ADR-0004, décision D2).

Une fiche appartient à l'agence si son auteur (`user`) est membre de cette agence. Aucun changement de
schéma : tant qu'une agence n'a qu'un membre, le comportement est celui de l'ancien filtre par compte.
Le périmètre est explicite dans chaque requête (`user__in=utilisateurs_du_perimetre(request.user)`),
jamais caché dans un middleware.
"""
from django.contrib.auth import get_user_model
from django.db.models import Q, Subquery

from core.models import Membre


def utilisateurs_du_perimetre(user):
    """Comptes dont les données sont accessibles à `user` : les membres de son organisation, lui compris.

    Anonyme : aucun compte. Utilisateur sans organisation : lui seul (jamais plus large que son compte).
    L'organisation est une SOUS-REQUÊTE de la requête qui utilise le périmètre : construire le périmètre ne coûte aucune requête (mesuré :
    18 recherches de l'appartenance sur la seule page d'accueil avant), et il ne peut pas être périmé entre sa construction et son emploi.
    `Membre.user` est un OneToOne : la jointure ne duplique aucun compte.
    """
    user_model = get_user_model()
    if user is None or not getattr(user, "is_authenticated", False):
        return user_model.objects.none()
    organisation = Subquery(Membre.objects.filter(user=user).values("organisation_id")[:1])
    return user_model.objects.filter(Q(pk=user.pk) | Q(membre__organisation_id=organisation))
