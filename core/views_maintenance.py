"""Tableau de bord de la maintenance (MAINT-2) : page en LECTURE SEULE (GET), connexion et droit de lecture de l'agence exigés.

Tout est calculé par `core.maintenance` : la vue n'ajoute aucune règle, elle filtre seulement par niveau et présente. Un bien sans alerte n'a aucun
niveau, et l'absence d'alerte n'est jamais une garantie.
"""
import datetime

from django.shortcuts import render

from core.maintenance import ATTENTION, ELEVE, INFORMATION, evaluer
from core.pagination import LIGNES_PAR_PAGE, paginer
from core.views_graphe import lecture_seule

LIBELLES_NIVEAUX = ((ELEVE, "Élevé"), (ATTENTION, "Attention"), (INFORMATION, "Information"))
NIVEAUX = frozenset(niveau for niveau, _ in LIBELLES_NIVEAUX)


def aujourd_hui():
    return datetime.date.today()


@lecture_seule
def tableau(request):
    evaluation = evaluer(request.user, aujourd_hui())
    niveau = request.GET.get("niveau", "")
    niveau = niveau if niveau in NIVEAUX else ""
    alertes = [alerte for alerte in evaluation.alertes if not niveau or alerte.niveau == niveau]
    page = paginer(request, alertes, LIGNES_PAR_PAGE)
    compte = {code: sum(1 for alerte in evaluation.alertes if alerte.niveau == code) for code in NIVEAUX}
    return render(request, "core/maintenance_tableau.html", {
        "nav_actif": "maintenance", "page": page, "alertes": page.object_list, "niveau": niveau, "total": len(evaluation.alertes),
        "niveaux": tuple((code, libelle, compte[code]) for code, libelle in LIBELLES_NIVEAUX),
        "insuffisants": evaluation.insuffisants, "non_evaluables": evaluation.non_evaluables})
