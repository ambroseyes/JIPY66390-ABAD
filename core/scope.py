"""Périmètre d'accès : l'organisation de l'utilisateur (ADR-0004, décision D2).

Une fiche appartient à l'agence si son auteur (`user`) est membre de cette agence. Aucun changement de
schéma : tant qu'une agence n'a qu'un membre, le comportement est celui de l'ancien filtre par compte.
Le périmètre est explicite dans chaque requête (`user__in=utilisateurs_du_perimetre(request.user)`),
jamais caché dans un middleware.
"""
from dataclasses import dataclass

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


def verrouiller_agence(agence_ou_utilisateur):
    """Verrou de ligne sur l'organisation (à appeler dans `transaction.atomic()`), pour sérialiser un contrôle suivi d'une écriture.

    Accepte une organisation ou un utilisateur (on prend alors celle dont il est membre). Renvoie l'organisation verrouillée, ou `None` pour un
    compte sans organisation : son périmètre est lui seul, aucun autre écrivain concurrent à attendre. Sur SQLite le verrou est sans effet
    (les écritures y sont déjà sérialisées) ; sur PostgreSQL il fait attendre le second appel jusqu'à la fin du premier.
    """
    from core.models import Organisation
    if isinstance(agence_ou_utilisateur, Organisation):
        organisation_id = agence_ou_utilisateur.pk
    else:
        organisation_id = Membre.objects.filter(user=agence_ou_utilisateur).values_list("organisation_id", flat=True).first()
    if organisation_id is None:
        return None
    return Organisation.objects.select_for_update().get(pk=organisation_id)


@dataclass(frozen=True)
class PerimetreAgence:
    """Les fiches de l'agence de `user`, sous forme de conditions de filtre réutilisables (IAM-3, C2).

    `.q` : condition sur le modèle lui-même ; `.via("lien")` : la même condition à travers un lien (ex. `dossier_travaux`). Même règle partout : anonyme, rien ;
    compte sans agence, ses seules fiches ; sinon les fiches de son agence. L'agence est une sous-requête : construire le périmètre ne coûte aucune requête.
    """

    user: object = None
    organisation: object = None   # périmètre d'une agence entière, sans personne connectée (recalcul d'une alerte par le moteur de tâches)

    def via(self, lien: str = "") -> Q:
        prefixe = f"{lien}__" if lien else ""
        if self.organisation is not None:
            return Q(**{f"{prefixe}organisation": self.organisation})
        if self.user is None or not getattr(self.user, "is_authenticated", False):
            return Q(pk__in=[])
        agence = Subquery(Membre.objects.filter(user=self.user).values("organisation_id")[:1])
        return Q(**{f"{prefixe}organisation_id": agence}) | Q(**{f"{prefixe}user": self.user, f"{prefixe}organisation__isnull": True})

    @property
    def q(self) -> Q:
        return self.via()


def perimetre_de(user) -> PerimetreAgence:
    return PerimetreAgence(user=user)


def perimetre_de_l_agence(organisation) -> PerimetreAgence:
    return PerimetreAgence(organisation=organisation)


def fiches_de_l_agence(fiches, user):
    """Fiches de `fiches` qui appartiennent à l'agence de `user` (IAM-3, C2) : filtre sur la colonne `organisation` des fiches, non plus sur leurs auteurs.

    Différence voulue avec l'ancien périmètre par comptes : une fiche reste à l'agence qui l'a créée si son auteur en change. Le modèle de `fiches` doit hériter
    de `RattacheAUneAgence`.
    """
    return fiches.filter(perimetre_de(user).q)
