"""Recherches contextualisées sur les données réelles de l'agence (PIG-2). Lecture seule, bornées à l'agence, nombre de requêtes constant.

Répond à ce que les données permettent : baux arrivant à échéance, incidents récurrents par type, biens liés à un prestataire (par ses devis,
demandes d'avis ou dossiers), biens sans aucun document, recherche libre. « Travaux au-dessus du budget » est volontairement absente : aucun
budget n'est enregistré. « Documents manquants » est traduite honnêtement en « biens sans aucun document » : aucune liste de pièces attendues n'existe.
"""
import datetime
from dataclasses import dataclass

from django.db.models import Q

from core.graphe import _est_connecte, biens_visibles
from core.scope import utilisateurs_du_perimetre
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat, FICHE_FOURNISSEUR, FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat
from md_travaux.models import FICHE_AUTRE_INFOS, FICHE_DEMANDE_AVIS_TRAVAUX, FICHE_DOSSIER_TRAVAUX, FICHE_PROPOSITION_TRAVAUX, FICHE_SINISTRE

LONGUEUR_MINIMALE = 2
LIMITE_PAR_DEFAUT = 20


@dataclass(frozen=True)
class IncidentRecurrent:
    bien: FICHE_BIEN_LOCATIVE_locat
    type_incident: str
    nombre: int
    sinistres: tuple


@dataclass(frozen=True)
class BienDuPrestataire:
    bien: FICHE_BIEN_LOCATIVE_locat
    sources: tuple


@dataclass(frozen=True)
class Resultat:
    categorie: str
    objet_type: str
    objet_id: str
    libelle: str
    detail: str = ""


def baux_arrivant_a_echeance(user, aujourd_hui, jours=90) -> list:
    """Baux de l'agence qui finissent entre aujourd'hui et dans `jours` jours (bornes comprises), le plus proche d'abord. Un bail sans fin n'y figure pas."""
    if not _est_connecte(user):
        return []
    fin = aujourd_hui + datetime.timedelta(days=jours)
    return list(FICHE_CONTRAT_BAIL_locat.objects.filter(user__in=utilisateurs_du_perimetre(user), date_fin__gte=aujourd_hui, date_fin__lte=fin)
                .order_by("date_fin", "pk"))


def biens_avec_incidents_recurrents(user, *, aujourd_hui, minimum=2, jours=365, type_contient="") -> list:
    """Biens ayant au moins `minimum` sinistres du même type sur les `jours` derniers jours ; `type_contient` filtre le type par son nom."""
    if not _est_connecte(user):
        return []
    sinistres = FICHE_SINISTRE.objects.filter(user__in=utilisateurs_du_perimetre(user), date__gte=aujourd_hui - datetime.timedelta(days=jours),
                                              date__lte=aujourd_hui).select_related("bien", "type_incident").order_by("date", "pk")
    if type_contient:
        sinistres = sinistres.filter(type_incident__designation__icontains=type_contient)
    groupes = {}
    for sinistre in sinistres:
        groupes.setdefault((sinistre.bien_id, sinistre.type_incident_id), []).append(sinistre)
    recurrents = [IncidentRecurrent(groupe[0].bien, groupe[0].type_incident.designation, len(groupe), tuple(groupe)) for groupe in groupes.values() if len(groupe) >= minimum]
    return sorted(recurrents, key=lambda recurrent: (-recurrent.nombre, recurrent.bien.pk))


def biens_du_prestataire(user, fournisseur) -> list:
    """Biens dont un dossier de l'agence cite ce prestataire (devis, demande d'avis ou artisan), avec la raison stockée de chaque lien."""
    if fournisseur is None or not _est_connecte(user):
        return []
    perimetre = utilisateurs_du_perimetre(user)
    par_bien = {}
    for modele, source in ((FICHE_PROPOSITION_TRAVAUX, "devis"), (FICHE_DEMANDE_AVIS_TRAVAUX, "demande_avis")):
        cites = modele.objects.filter(fournisseur=fournisseur, dossier_travaux__user__in=perimetre, dossier_travaux__bien__isnull=False)
        for bien_id in cites.values_list("dossier_travaux__bien_id", flat=True):
            par_bien.setdefault(bien_id, set()).add(source)
    artisans = FICHE_AUTRE_INFOS.objects.filter(artisan=fournisseur, dossier_travaux__user__in=perimetre, sinistre__user__in=perimetre)
    for dossier_bien, sinistre_bien in artisans.values_list("dossier_travaux__bien_id", "sinistre__bien_id"):
        for bien_id in (dossier_bien, sinistre_bien):
            if bien_id is not None:
                par_bien.setdefault(bien_id, set()).add("artisan")
    biens = FICHE_BIEN_LOCATIVE_locat.objects.in_bulk(par_bien)
    return [BienDuPrestataire(biens[pk], tuple(sorted(par_bien[pk]))) for pk in sorted(biens)]


def fournisseurs_de_l_agence(user) -> list:
    """Fournisseurs cités par un devis, une demande d'avis ou un dossier de l'agence."""
    if not _est_connecte(user):
        return []
    p = utilisateurs_du_perimetre(user)
    cites = (Q(pk__in=FICHE_PROPOSITION_TRAVAUX.objects.filter(dossier_travaux__user__in=p).values("fournisseur_id"))
             | Q(pk__in=FICHE_DEMANDE_AVIS_TRAVAUX.objects.filter(dossier_travaux__user__in=p).values("fournisseur_id"))
             | Q(pk__in=FICHE_AUTRE_INFOS.objects.filter(dossier_travaux__user__in=p, sinistre__user__in=p).values("artisan_id")))
    return list(FICHE_FOURNISSEUR.objects.filter(cites).order_by("name", "pk"))


def biens_sans_document(user) -> list:
    """Biens cités par l'agence sans aucun document de l'agence. Ce n'est PAS une liste de pièces manquantes : aucune pièce attendue n'est définie."""
    if not _est_connecte(user):
        return []
    avec_document = FICHE_DOCUMENT.objects.filter(user__in=utilisateurs_du_perimetre(user), bien__isnull=False).values("bien_id")
    return list(biens_visibles(user).exclude(pk__in=avec_document))


def rechercher(user, texte, limite=LIMITE_PAR_DEFAUT) -> dict:
    """Recherche libre dans les fiches de l'agence, par catégorie, `limite` résultats au plus chacune. Moins de 2 caractères : rien."""
    categories = ("biens", "proprietaires", "locataires", "baux", "dossiers", "sinistres", "fournisseurs", "documents")
    terme = (texte or "").strip()
    if len(terme) < LONGUEUR_MINIMALE or not _est_connecte(user):
        return {categorie: [] for categorie in categories}
    p = utilisateurs_du_perimetre(user)

    def trouver(categorie, requete, libelle, detail=lambda fiche: ""):
        return [Resultat(categorie, fiche._meta.label_lower, str(fiche.pk), libelle(fiche), detail(fiche)) for fiche in requete[:limite]]

    def contient(*champs):
        condition = Q()
        for champ in champs:
            condition |= Q(**{f"{champ}__icontains": terme})
        return condition

    return {
        "biens": trouver("biens", biens_visibles(user).filter(contient("designation")), lambda fiche: fiche.designation),
        "proprietaires": trouver("proprietaires", FICHE_PROPRIETAIRE_locat.objects.filter(contient("name", "email", "adress"), user__in=p).order_by("name", "pk"),
                                 lambda fiche: fiche.name, lambda fiche: fiche.email),
        "locataires": trouver("locataires", FICHE_LOCATAIRE_locat.objects.filter(contient("name", "email", "telephone", "adress"), user__in=p).order_by("name", "pk"),
                              lambda fiche: fiche.name, lambda fiche: fiche.email),
        "baux": trouver("baux", FICHE_CONTRAT_BAIL_locat.objects.filter(contient("designation", "adresse_du_bien"), user__in=p).order_by("designation", "pk"),
                        lambda fiche: fiche.designation, lambda fiche: fiche.adresse_du_bien),
        "dossiers": trouver("dossiers", FICHE_DOSSIER_TRAVAUX.objects.filter(contient("designation", "reference_travaux"), user__in=p).order_by("designation", "pk"),
                            lambda fiche: fiche.designation, lambda fiche: fiche.reference_travaux),
        "sinistres": trouver("sinistres", FICHE_SINISTRE.objects.filter(contient("designation"), user__in=p).order_by("designation", "pk"),
                             lambda fiche: fiche.designation),
        "fournisseurs": trouver("fournisseurs", FICHE_FOURNISSEUR.objects.filter(contient("name"), pk__in=[fournisseur.pk for fournisseur in fournisseurs_de_l_agence(user)])
                                .order_by("name", "pk"), lambda fiche: fiche.name),
        "documents": trouver("documents", FICHE_DOCUMENT.objects.filter(contient("name"), user__in=p).order_by("name", "pk"), lambda fiche: fiche.name),
    }
