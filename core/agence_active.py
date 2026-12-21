"""Agence ACTIVE d'un compte (IAM-3, C3) : un compte peut appartenir à plusieurs agences, une seule est active à la fois.

L'agence active est portée par l'objet utilisateur de la requête (`user.agence_active_id`, posé par `core.middleware.AgenceActiveMiddleware` d'après la session).
Sans choix, c'est la plus ancienne adhésion : un compte à une seule agence se comporte exactement comme avant. Une agence dont le compte n'est pas membre
n'est JAMAIS active (aucune adhésion trouvée : refus par défaut). Les fiches, droits et rôles suivent l'agence active, jamais les autres.
"""
from django.db.models import Count, OuterRef, Subquery

from core.models import Membre

CLE_SESSION_AGENCE = "agence_active_id"      # clé de session : l'agence choisie par la personne
ATTRIBUT = "agence_active_id"
CACHE = "_adhesion_active"


class SansAgenceError(AttributeError):
    """Le compte n'a aucune adhésion active. Sous-classe d'`AttributeError` : `getattr(user, "membre", None)` rend `None`, comme avant."""


def adhesion_active(user):
    """Adhésions du compte restreintes à l'agence active (la plus ancienne si aucune n'est choisie), ordonnées ; au plus une."""
    adhesions = Membre.objects.filter(user=user)
    choisie = getattr(user, ATTRIBUT, None)
    if choisie is not None:
        adhesions = adhesions.filter(organisation_id=choisie)
    return adhesions.order_by("pk")


def agence_active_en_sous_requete(user):
    """Identifiant de l'agence active, en sous-requête : aucune recherche préalable, jamais périmé entre sa construction et son emploi."""
    return Subquery(adhesion_active(user).values("organisation_id")[:1])


def activer(user, organisation_id):
    """Choisit l'agence active de `user` pour la suite de la requête. Aucune vérification ici : une agence sans adhésion ne donne simplement rien."""
    setattr(user, ATTRIBUT, organisation_id)
    setattr(user, CACHE, None)


def _nombre_d_adhesions():
    """Sous-requête : combien d'agences compte le compte de cette adhésion (portée par la même requête, sans recherche de plus)."""
    return Subquery(Membre.objects.filter(user=OuterRef("user")).values("user").annotate(n=Count("pk")).values("n"))


def adhesion_courante(user):
    """L'adhésion active (instance, avec son agence), mémorisée sur l'objet utilisateur ; `SansAgenceError` s'il n'y en a pas."""
    memorisee = getattr(user, CACHE, None)
    if memorisee is None:
        memorisee = adhesion_active(user).select_related("organisation").annotate(nb_agences=_nombre_d_adhesions()).first()
        if memorisee is None:
            raise SansAgenceError("ce compte n'a pas d'agence active")
        setattr(user, CACHE, memorisee)
    return memorisee
