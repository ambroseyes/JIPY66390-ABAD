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
    from core.models import (
        Role,  # import tardif : le modèle dépend de l'application, pas l'inverse
    )
    # Visiteur anonyme, requête sans utilisateur ou compte sans agence (RelatedObjectDoesNotExist est un AttributeError) : pas de membre.
    membre = getattr(getattr(request, "user", None), "membre", None)
    if membre is not None and membre.role_agence_id is not None:  # IAM-2 : un rôle d'agence peut déléguer la suppression
        from core.autorisation import role_et_permissions
        from core.catalogue import DONNEES_SUPPRIMER
        return {"peut_supprimer": DONNEES_SUPPRIMER in role_et_permissions(request.user)[1]}
    return {"peut_supprimer": membre is not None and membre.role == Role.GERANT}


def droits_d_ecriture(request):
    """Rend `peut_ecrire` disponible dans les gabarits : les listes ne proposent « Ajouter … » qu'à qui peut enregistrer.

    Présentation seulement : le serveur refuse de toute façon l'écriture (`core.autorisation.peut`). Compte inactif, visiteur anonyme ou
    sans agence : faux. Lit `user.membre`, déjà chargé par la requête : aucune recherche supplémentaire.
    """
    from core.catalogue import DONNEES_ECRIRE, permissions_du_role_systeme
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False) or not user.is_active:
        return {"peut_ecrire": False}
    membre = getattr(user, "membre", None)          # RelatedObjectDoesNotExist est un AttributeError : pas de membre
    if membre is not None and membre.role_agence_id is not None:  # IAM-2 : les permissions viennent du rôle d'agence
        from core.autorisation import role_et_permissions
        return {"peut_ecrire": DONNEES_ECRIRE in role_et_permissions(user)[1]}
    return {"peut_ecrire": membre is not None and DONNEES_ECRIRE in permissions_du_role_systeme(membre.role)}


def reseaux_sociaux(request):
    """Rend `reseaux_sociaux` disponible dans les gabarits : les profils configurés ((libellé, adresse), …), vide par défaut."""
    return {"reseaux_sociaux": settings.RESEAUX_SOCIAUX}


def documents_juridiques(request):
    """Rend `documents_juridiques` disponible dans les gabarits : les documents que le demandeur peut lire ((libellé, nom de route), …).

    Fourni par une fonction : le gabarit l'appelle seulement s'il s'en sert (pied de page des pages d'accès), les autres pages n'ont aucune requête de plus."""
    from core.juridique import pages_disponibles
    return {"documents_juridiques": lambda: pages_disponibles(request)}

