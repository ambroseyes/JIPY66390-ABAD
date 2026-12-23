"""Contrôle central des rôles de l'agence (R2.3, décision D2).

Règle unique, appliquée avant la vue : sur les modules métier (`md_*`, `annonces`), une requête qui
modifie des données (autre chose que GET, HEAD, OPTIONS, TRACE) est refusée (403) si l'utilisateur est en
lecture seule ou n'appartient à aucune agence. Collaborateur et gérant peuvent créer et modifier.
Décision D9 : la suppression (toute route dont le nom contient « supprim », quelle que soit la méthode,
page de confirmation comprise) est réservée au gérant. Un test impose ce nom à toute route qui supprime.

Ce n'est pas un filtre de périmètre : le périmètre reste explicite dans chaque requête
(`core.scope`). Les vues `accounts` (connexion, déconnexion, mon compte) ne sont pas concernées.
"""
import logging

from django.urls import Resolver404, resolve
from django.utils.functional import SimpleLazyObject

from audit.models import Action, Resultat
from audit.services import record
from core.agence_active import CLE_SESSION_AGENCE, activer
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE, DONNEES_SUPPRIMER, FINANCE_CONSULTER
from core.http import forbidden
from core.models import Membre

logger = logging.getLogger("core.roles")

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
BUSINESS_MODULE_PREFIXES = ("md_", "annonces", "core.")


DELETION_ROUTE_MARKER = "supprim"

# SEC-04 : les écrans et exports FINANCIERS exigent le droit « finance.consulter » (lecture comme écriture), en plus du droit de lecture générale.
# Refus par défaut : tout module de ce préfixe est financier, une route de plus n'a donc rien à déclarer. Les routes financières hébergées dans un
# module mixte (`md_locative.views`) sont nommées une à une ; un test échoue si une route de loyers, de règlements ou de relances n'y figure pas.
FINANCIAL_MODULE_PREFIXES = ("md_cptable.", "md_finance.", "md_locative.views_finance", "md_locative.views_solde", "md_locative.views_pilotage")
FINANCIAL_ROUTE_NAMES = frozenset({
    "liste_loyers", "completer_echeancier", "enregistrer_reglement", "telecharger_quittance", "supprimer_reglement",
    "liste_relances", "creer_relance", "modifier_relance", "valider_relance", "marquer_relance_envoyee", "envoyer_relance_email",
    "telecharger_relance", "supprimer_relance",
})


def is_financial_route(match) -> bool:
    return match.func.__module__.startswith(FINANCIAL_MODULE_PREFIXES) or (match.url_name or "") in FINANCIAL_ROUTE_NAMES


def _business_match(request):
    """La résolution de la route si c'est une vue métier, sinon None."""
    try:
        match = resolve(request.path_info)
    except Resolver404:
        return None
    return match if match.func.__module__.startswith(BUSINESS_MODULE_PREFIXES) else None


def _refusal(request, user, reason, motif, route):
    logger.info("accès refusé (%s) user=%s %s %s", motif, user.pk, request.method, request.path)
    record(Action.REFUS_ACCES, request=request, user=user, resultat=Resultat.REFUS,
           details={"route": route or "", "methode": request.method, "motif": motif})
    return forbidden(request, reason)


class RolesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return self.get_response(request)
        match = _business_match(request)
        if match is None:
            return self.get_response(request)
        if DELETION_ROUTE_MARKER in (match.url_name or "") and not peut(user, DONNEES_SUPPRIMER):
            return _refusal(request, user, "Seul le gérant de l'agence peut supprimer des données.",
                            "suppression_reservee_au_gerant", match.url_name)
        if is_financial_route(match) and not peut(user, FINANCE_CONSULTER):
            return _refusal(request, user, "Votre rôle ne donne pas accès aux données financières de l'agence.",
                            "finance_non_autorisee", match.url_name)
        if request.method not in SAFE_METHODS and not peut(user, DONNEES_ECRIRE):
            return _refusal(request, user, "Votre rôle (lecture seule) ne permet pas de modifier les données de l'agence.",
                            "lecture_seule", match.url_name)
        return self.get_response(request)



class AgenceActiveMiddleware:
    """Pose l'agence ACTIVE sur l'utilisateur de la requête, d'après la session (IAM-3, C3).

    PARESSEUX : l'utilisateur de la requête reste chargé au moment où le code en a besoin, comme avant (une panne de base à ce moment-là est traduite par le code
    qui la traitait déjà). Sans choix en session : rien à faire (la plus ancienne adhésion est active, aucune requête de plus). Avec un choix : il n'est retenu que
    si le compte a une adhésion dans cette agence ; une valeur absente, mal formée ou étrangère à ses adhésions est ignorée (plus ancienne adhésion).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utilisateur = getattr(request, "user", None)
        if utilisateur is not None and _agence_choisie(request) is not None:
            request.user = SimpleLazyObject(lambda: _avec_agence_active(request, utilisateur))
        return self.get_response(request)


def _avec_agence_active(request, utilisateur):
    """L'utilisateur chargé, avec son agence active si le choix de la session est valable pour lui."""
    if utilisateur.is_authenticated:
        choisie = _agence_choisie(request)
        if Membre.objects.filter(user=utilisateur, organisation_id=choisie).exists():
            activer(utilisateur, choisie)
    return utilisateur._wrapped if isinstance(utilisateur, SimpleLazyObject) else utilisateur


def _agence_choisie(request):
    valeur = request.session.get(CLE_SESSION_AGENCE) if hasattr(request, "session") else None
    return valeur if isinstance(valeur, int) and not isinstance(valeur, bool) else None
