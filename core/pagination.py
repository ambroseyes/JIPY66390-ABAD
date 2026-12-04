"""Pagination des listes (D-PERF-1) : un numéro de page erroné n'est jamais une erreur, le nombre de lignes affichées est borné."""
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator

LIGNES_PAR_PAGE = 50


def paginer(request, elements, par_page=None):
    """La page demandée par `?page=N`. Illisible, négatif ou nul : première page. Au-delà de la fin : dernière page. Liste vide : une page vide."""
    paginateur = Paginator(elements, par_page or LIGNES_PAR_PAGE)
    try:
        return paginateur.page(request.GET.get("page") or 1)
    except PageNotAnInteger:
        return paginateur.page(1)
    except EmptyPage:
        demande = request.GET.get("page") or ""
        return paginateur.page(paginateur.num_pages if demande.lstrip("+").isdigit() and int(demande) > 0 else 1)
