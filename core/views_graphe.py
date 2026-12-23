"""Interface du graphe immobilier : recherche, fiche contextuelle d'un bien avec chronologie, recherches contextualisées, qualité des données.

Pages en LECTURE SEULE (GET), connexion obligatoire, droit de lecture de l'agence exigé. Tout est calculé par `core.graphe`, `core.recherche` et
`core.qualite_donnees` : les vues ne contiennent aucune règle. Une relation suggérée est toujours présentée comme telle, avec sa source.
"""
import datetime
from functools import wraps
from types import SimpleNamespace

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.graphe import (
    CONFIRMEE,
    SUGGEREE,
    bien_visible,
    chronologie_etendue,
    relations_du_bien,
)
from core.fiche_bien import situation_du_bien
from core.http import forbidden
from core.qualite_donnees import analyser_qualite
from core.recherche import (
    baux_arrivant_a_echeance,
    biens_avec_incidents_recurrents,
    biens_du_prestataire,
    biens_sans_document,
    fournisseurs_de_l_agence,
    rechercher,
)
from core.relations import cout_des_ordres_de_service
from md_locative.models import FICHE_BIEN_LOCATIVE_locat

LOGIN = "accounts_login"
JOURS_PAR_DEFAUT, JOURS_MAXIMUM = 90, 3650
VUES_CONTEXTE = ("baux", "incidents", "sans_document", "prestataire")
LIBELLES_CATEGORIES = {
    "pret": "Prêt", "sinistre": "Sinistre", "travaux_debut": "Début des travaux", "travaux_fin": "Fin des travaux",
    "ordre_de_service": "Ordre de service", "intervention": "Intervention", "bail_debut": "Début de bail", "bail_fin": "Fin de bail",
    "mandat_debut": "Début de mandat", "mandat_fin": "Fin de mandat", "paiement": "Règlement de loyer",
}


def lecture_seule(vue):
    """GET seulement ; connexion et droit de lecture de l'agence exigés (refus par défaut : sans agence, aucun droit)."""
    @wraps(vue)
    @login_required(login_url=LOGIN)
    @require_http_methods(["GET"])
    def enveloppe(request, *args, **kwargs):
        if not peut(request.user, DONNEES_LIRE):
            return forbidden(request, "Vous n'avez pas accès aux données d'une agence.")
        return vue(request, *args, **kwargs)
    return enveloppe


def _entier(valeur, defaut, minimum=1, maximum=JOURS_MAXIMUM):
    try:
        return max(minimum, min(int(valeur), maximum))
    except (TypeError, ValueError):
        return defaut


def _avec_libelle(evenement):
    """L'événement et son libellé de catégorie lisible, pour le gabarit."""
    return SimpleNamespace(**{**vars(evenement), "libelle_categorie": LIBELLES_CATEGORIES.get(evenement.categorie, evenement.categorie)})


@lecture_seule
def recherche(request):
    terme = request.GET.get("q", "").strip()
    resultats = rechercher(request.user, terme) if terme else None
    total = sum(len(lot) for lot in resultats.values()) if resultats else 0
    return render(request, "core/graphe_recherche.html", {"nav_actif": "recherche", "q": terme, "resultats": resultats, "total": total})


@lecture_seule
def fiche_bien(request, pk):
    bien = get_object_or_404(FICHE_BIEN_LOCATIVE_locat, pk=pk)
    if not bien_visible(request.user, bien):
        raise Http404  # un bien est global : sans fiche de l'agence qui le cite, il n'existe pas pour elle
    relations = relations_du_bien(request.user, bien)
    return render(request, "core/graphe_bien.html", {
        "nav_actif": "recherche", "bien": bien,
        "confirmees": [relation for relation in relations if relation.statut == CONFIRMEE], "suggerees": [relation for relation in relations if relation.statut == SUGGEREE],
        "chronologie": [_avec_libelle(evenement) for evenement in chronologie_etendue(request.user, bien)], "cout": cout_des_ordres_de_service(request.user, bien),
        "situation": situation_du_bien(request.user, bien, datetime.date.today()), "SUGGEREE": SUGGEREE})


@lecture_seule
def qualite(request):
    return render(request, "core/graphe_qualite.html", {"nav_actif": "qualite", "anomalies": analyser_qualite(request.user)})


@lecture_seule
def contexte(request):
    vue = request.GET.get("vue", "")
    aujourd_hui = datetime.date.today()
    jours = _entier(request.GET.get("jours"), JOURS_PAR_DEFAUT)
    donnees = {"nav_actif": "contexte", "vue": vue if vue in VUES_CONTEXTE else "", "jours": jours}
    if vue == "baux":
        donnees["baux"] = baux_arrivant_a_echeance(request.user, aujourd_hui, jours)
    elif vue == "incidents":
        type_contient = request.GET.get("type", "").strip()
        donnees.update(type=type_contient, incidents=biens_avec_incidents_recurrents(request.user, aujourd_hui=aujourd_hui, type_contient=type_contient))
    elif vue == "sans_document":
        donnees["biens"] = biens_sans_document(request.user)
    elif vue == "prestataire":
        identifiant = _entier(request.GET.get("fournisseur"), None, maximum=2**62)
        # SEC-12 : l'identifiant n'est jamais une permission. Le prestataire n'est résolu que parmi ceux CITÉS par l'agence (annuaire global sans propriétaire).
        fournisseur = next((f for f in fournisseurs_de_l_agence(request.user) if f.pk == identifiant), None) if identifiant else None
        if fournisseur is None:
            donnees["fournisseurs"] = fournisseurs_de_l_agence(request.user)
        else:
            donnees.update(fournisseur=fournisseur, liens=biens_du_prestataire(request.user, fournisseur))
    return render(request, "core/graphe_contexte.html", donnees)
