"""Nouvelle version des CGU pour un compte existant (UI-02) : qui doit accepter, et le garde-fou appliqué à chaque requête.

Un compte doit accepter la version applicable des CGU quand : elle est publiée, en vigueur, exige une acceptation, et ce compte a déjà une preuve
d'acceptation d'une autre version des CGU. Un compte sans aucune preuve (antérieur au dispositif) n'est PAS verrouillé ici : le régulariser est une
décision humaine (dette L2-ui). L'état est calculé à l'ouverture de session puis relu au plus toutes les `DELAI_VERIFICATION_SECONDES` : une
requête ordinaire ne coûte aucune requête SQL de plus. Les voies de sortie (textes légaux, assistance, déconnexion, refus) restent ouvertes.
"""
import logging
import time

from django.contrib.auth.signals import user_logged_in
from django.db import DatabaseError
from django.dispatch import receiver
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import Resolver404, resolve, reverse

from core.juridique import PAGES
from core.models import AcceptationJuridique, DocumentJuridique
from core.pannes import MESSAGE_INDISPONIBLE

logger = logging.getLogger(__name__)

CLE_SESSION = "cgu_reacceptation"
DELAI_VERIFICATION_SECONDES = 60
SAFE_METHODS = frozenset({"GET", "HEAD"})
ROUTES_OUVERTES = frozenset({page.nom_de_route for page in PAGES} | {
    "reacceptation_cgu", "reacceptation_cgu_refus", "accounts_logout", "aide", "healthz", "readyz", "metrics"})


def exigence(utilisateur) -> DocumentJuridique | None:
    """La version des CGU que ce compte doit accepter maintenant, ou None."""
    applicable = DocumentJuridique.en_vigueur("cgu")
    if applicable is None or not applicable.requiert_acceptation:
        return None
    preuves = AcceptationJuridique.objects.filter(identifiant_utilisateur=utilisateur.pk, document__type="cgu", document__langue=applicable.langue)
    if preuves.filter(document=applicable).exists() or not preuves.exists():
        return None
    return applicable


def verifier(request) -> int:
    """Recalcule l'état, le garde dans la session et rend l'identifiant de la version à accepter (0 si aucune)."""
    exigee = exigence(request.user)
    request.session[CLE_SESSION] = {"verifie": int(time.time()), "version": exigee.pk if exigee else 0}
    return exigee.pk if exigee else 0


@receiver(user_logged_in, dispatch_uid="core_reacceptation_a_l_ouverture")
def verifier_a_l_ouverture(sender, request, user, **kwargs):
    if request is not None and hasattr(request, "session"):
        request.user = user
        verifier(request)


def _chemin_ouvert(request) -> bool:
    try:
        return resolve(request.path_info).url_name in ROUTES_OUVERTES
    except Resolver404:
        return True


class ReacceptationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated or _chemin_ouvert(request):
            return self.get_response(request)
        etat = request.session.get(CLE_SESSION)
        try:
            if not isinstance(etat, dict) or time.time() - etat.get("verifie", 0) > DELAI_VERIFICATION_SECONDES:
                version = verifier(request)
            else:
                version = etat.get("version", 0)
        except DatabaseError:
            logger.exception("contrôle des conditions générales : base de données indisponible")
            return HttpResponse(MESSAGE_INDISPONIBLE, status=503, content_type="text/plain; charset=utf-8", headers={"Retry-After": "30"})
        if not version:
            return self.get_response(request)
        if request.method in SAFE_METHODS and "text/html" in request.headers.get("Accept", "text/html"):
            return redirect(f"{reverse('reacceptation_cgu')}?suite={request.get_full_path()}")
        return HttpResponse("Nouvelles conditions générales d'utilisation à accepter avant de continuer.", status=403, content_type="text/plain; charset=utf-8")
