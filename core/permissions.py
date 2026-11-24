from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

from audit.models import Action, Resultat
from audit.services import record
from core.models import Membre, Role


def gerant_requis(view):
    """Réserve la vue au gérant de l'agence (D9) ; un refus est inscrit dans la piste d'audit."""

    @wraps(view)
    @login_required(login_url="accounts_login")
    def enveloppe(request, *args, **kwargs):
        role = Membre.objects.filter(user=request.user).values_list("role", flat=True).first()
        if role != Role.GERANT:
            match = getattr(request, "resolver_match", None)
            record(Action.REFUS_ACCES, request=request, resultat=Resultat.REFUS,
                   details={"route": getattr(match, "url_name", None) or "", "methode": request.method,
                            "motif": "gerant_requis"})
            return HttpResponseForbidden("Seul le gérant de l'agence gère l'équipe.",
                                         content_type="text/plain; charset=utf-8")
        return view(request, *args, **kwargs)

    return enveloppe
