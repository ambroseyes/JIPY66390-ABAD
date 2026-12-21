"""Écrans du cycle de vie d'un bail (INV-06). Aucune règle ici : `md_locative.cycle_bail`."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from core.http import forbidden
from core.machine import GardeRefusee, PermissionRefusee, TransitionRefusee
from core.scope import fiches_de_l_agence
from md_locative import cycle_bail as cycle
from md_locative.forms_cycle import FORMULAIRES
from md_locative.models import FICHE_CONTRAT_BAIL_locat

LOGIN = "accounts_login"
SUCCES = {cycle.AVENANT: "Avenant enregistré.", cycle.RENOUVELLEMENT: "Bail renouvelé.", cycle.SORTIE: "Sortie du locataire enregistrée.",
          cycle.RESTITUTION_DEPOT: "Restitution du dépôt de garantie enregistrée.", cycle.ARCHIVAGE: "Bail archivé."}


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def operation_bail(request, pk, operation):
    bail = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), request.user).filter(pk=pk).first()
    classe = FORMULAIRES.get(operation)
    if bail is None or classe is None:
        raise Http404
    formulaire = classe(request.POST or None, initial={"date_effet": timezone.localdate()})
    if request.method == "POST" and formulaire.is_valid():
        try:
            resultat = cycle.effectuer(request.user, bail.pk, operation, cle=formulaire.cleaned_data["cle"], **formulaire.donnees())
        except cycle.BailIntrouvable:
            raise Http404 from None
        except PermissionRefusee:
            return forbidden(request)
        except GardeRefusee as refus:
            formulaire.add_error(None, str(refus))
        except TransitionRefusee as refus:           # étape de départ non permise, transition inconnue
            messages.error(request, str(refus))
            return redirect("detail_bail", pk=bail.pk)
        else:
            messages.success(request, SUCCES[operation] if not resultat.rejoue else "Cette opération était déjà enregistrée : rien n'a été dupliqué.")
            return redirect("detail_bail", pk=bail.pk)
    return render(request, "md_locative/bail_operation.html", {"nav_actif": "baux", "bail": bail, "form": formulaire, "operation": operation,
                                                              "titre_operation": cycle.LIBELLES[operation]})
