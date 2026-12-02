"""Relations immobilières lues dans les liens existants (PIG-1, ADR-0013) : aucune table nouvelle, lecture seule.

Les tables `BIEN`, `IMMEUBLE`, `LOCATION`… sont globales : elles ne portent ni compte ni agence. Le périmètre se déduit donc
de la fiche qui RÉFÉRENCE le bien (dossier de travaux, sinistre, ordre de service, prêt, document) : une fiche n'entre dans un
résultat que si son auteur appartient à l'agence de l'utilisateur (`core.scope`). Un bien partagé par deux agences n'expose jamais
les fiches de l'autre. Refus par défaut : utilisateur anonyme ou absent, aucun résultat.

Limites connues (à lire avant d'interpréter un résultat) :
- il n'existe aucun lien de PROPRIÉTÉ entre un bien et un propriétaire dans les données : `biens_lies_au_proprietaire` renvoie des
  biens DÉDUITS de fiches qui citent les deux, avec leurs sources, jamais une propriété affirmée ;
- un document n'a pas de date : il ne figure pas dans la chronologie ;
- le prestataire (`FICHE_AUTRE_INFOS.artisan`, lié au dossier ou au sinistre, pas à l'intervention) et les montants de cette fiche
  ne sont pas repris ici : le coût renvoyé ne compte que les ordres de service.
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Q

from core.scope import utilisateurs_du_perimetre
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import FICHE_BIEN_LOCATIVE_locat
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_INTERVENTION, FICHE_ORDRE_SERVICE, FICHE_SINISTRE

# Hypothèse métier à confirmer : « travaux en attente » = dossiers en prévision ou en attente (pas en cours, pas terminés).
STATUTS_TRAVAUX_EN_ATTENTE = ("prevision", "en_attente")
CENTIMES = Decimal("0.01")
LIBELLE_COURT = 60

PRET = "pret"
SINISTRE = "sinistre"
TRAVAUX_DEBUT = "travaux_debut"
TRAVAUX_FIN = "travaux_fin"
ORDRE_DE_SERVICE = "ordre_de_service"
INTERVENTION = "intervention"
# Catégories issues d'une relation SUGGÉRÉE (bail ou mandat reliés au bien par une adresse écrite à la main) : voir `core.graphe`.
BAIL_DEBUT, BAIL_FIN, MANDAT_DEBUT, MANDAT_FIN, PAIEMENT = "bail_debut", "bail_fin", "mandat_debut", "mandat_fin", "paiement"
# Ordre d'affichage à date égale : le dossier précède ses ordres, qui précèdent les interventions.
ORDRE_DES_CATEGORIES = (PRET, SINISTRE, TRAVAUX_DEBUT, ORDRE_DE_SERVICE, INTERVENTION, TRAVAUX_FIN,
                        MANDAT_DEBUT, BAIL_DEBUT, PAIEMENT, BAIL_FIN, MANDAT_FIN)


@dataclass(frozen=True)
class Evenement:
    """Un fait daté sur un bien, avec l'objet qui le porte (modèle et identifiant) pour pouvoir y retourner."""

    date: datetime.date
    categorie: str
    libelle: str
    statut: str
    objet: str
    identifiant: int
    statut_relation: str = "confirmee"  # « suggeree » : l'événement vient d'une relation non stockée (voir `core.graphe`)


@dataclass(frozen=True)
class LienBien:
    """Un bien rattaché à un propriétaire par au moins une fiche ; `sources` dit lesquelles (lien déduit, pas propriété)."""

    bien: FICHE_BIEN_LOCATIVE_locat
    sources: tuple


def _evenement(date, categorie, libelle, statut, fiche):
    return Evenement(date=date, categorie=categorie, libelle=libelle, statut=statut or "",
                     objet=fiche._meta.label, identifiant=fiche.pk)


def _ordres_de_service(perimetre, bien):
    """Ordres de service d'un bien : l'ordre ET ses deux parents doivent appartenir à l'agence (refus par défaut)."""
    return FICHE_ORDRE_SERVICE.objects.filter(
        Q(dossier_travaux__bien=bien) | Q(sinistre__bien=bien),
        user__in=perimetre, dossier_travaux__user__in=perimetre, sinistre__user__in=perimetre)


def _evenements_des_travaux(perimetre, bien):
    for dossier in FICHE_DOSSIER_TRAVAUX.objects.filter(bien=bien, user__in=perimetre):
        yield _evenement(dossier.date_deb, TRAVAUX_DEBUT, dossier.designation, dossier.statut, dossier)
        yield _evenement(dossier.date_fin, TRAVAUX_FIN, dossier.designation, dossier.statut, dossier)
    for sinistre in FICHE_SINISTRE.objects.filter(bien=bien, user__in=perimetre):
        yield _evenement(sinistre.date, SINISTRE, sinistre.designation, sinistre.statut, sinistre)


def _evenements_des_interventions(perimetre, bien):
    interventions = FICHE_INTERVENTION.objects.filter(
        Q(dossier_travaux__bien=bien) | Q(sinistre__bien=bien) | Q(lieu_interv_bien=bien),
        dossier_travaux__user__in=perimetre, sinistre__user__in=perimetre)
    for intervention in interventions:
        yield _evenement(intervention.date_interv, INTERVENTION, (intervention.description or "")[:LIBELLE_COURT],
                         intervention.statut, intervention)


def _evenements_des_ordres_et_prets(perimetre, bien):
    for ordre in _ordres_de_service(perimetre, bien):
        yield _evenement(ordre.date_creation, ORDRE_DE_SERVICE, ordre.designation, "", ordre)
    for pret in FICHE_PRET_IMMOBILIER.objects.filter(bien=bien, user__in=perimetre):
        yield _evenement(pret.date_pret, PRET, pret.designation, "", pret)


def chronologie_du_bien(user, bien) -> tuple:
    """Faits connus sur `bien`, du plus ancien au plus récent, limités aux fiches de l'agence de `user`. Vide si rien n'est visible."""
    if bien is None:
        return ()
    perimetre = utilisateurs_du_perimetre(user)
    evenements = [*_evenements_des_travaux(perimetre, bien),
                  *_evenements_des_interventions(perimetre, bien),
                  *_evenements_des_ordres_et_prets(perimetre, bien)]
    return tuple(sorted(evenements, key=lambda evenement: (evenement.date, ORDRE_DES_CATEGORIES.index(evenement.categorie), evenement.identifiant)))


def cout_des_ordres_de_service(user, bien) -> Decimal:
    """Somme exacte (décimale, deux décimales) des ordres de service d'un bien visibles par l'agence de `user` ; zéro s'il n'y en a pas."""
    if bien is None:
        return Decimal("0.00")
    montants = _ordres_de_service(utilisateurs_du_perimetre(user), bien).values_list("montant_os", flat=True)
    return sum(montants, Decimal("0.00")).quantize(CENTIMES)


def travaux_en_attente(user) -> list:
    """[(bien, [dossiers…])] des dossiers de travaux en attente de l'agence, par bien ; un dossier sans bien n'est attribué à aucun."""
    dossiers = (FICHE_DOSSIER_TRAVAUX.objects
                .filter(user__in=utilisateurs_du_perimetre(user), statut__in=STATUTS_TRAVAUX_EN_ATTENTE, bien__isnull=False)
                .select_related("bien").order_by("bien_id", "pk"))
    groupes = {}
    for dossier in dossiers:
        groupes.setdefault(dossier.bien_id, (dossier.bien, []))[1].append(dossier)
    return list(groupes.values())


def _biens_cites_avec_le_proprietaire(perimetre, proprietaire):
    """(source, identifiant de bien) de chaque fiche de l'agence qui cite à la fois ce propriétaire et un bien."""
    sources = (
        ("dossier_travaux", FICHE_DOSSIER_TRAVAUX.objects.filter(proprietaire=proprietaire)),
        ("sinistre", FICHE_SINISTRE.objects.filter(proprietaire=proprietaire)),
        ("pret", FICHE_PRET_IMMOBILIER.objects.filter(proprio=proprietaire)),
        ("document", FICHE_DOCUMENT.objects.filter(proprietaire=proprietaire)),
    )
    for nom, fiches in sources:
        for bien_id in fiches.filter(user__in=perimetre, bien__isnull=False).values_list("bien_id", flat=True):
            yield nom, bien_id


def biens_lies_au_proprietaire(user, proprietaire) -> list:
    """Biens DÉDUITS de fiches de l'agence qui citent ce propriétaire (voir les limites en tête de module). Vide hors périmètre."""
    perimetre = utilisateurs_du_perimetre(user)
    if proprietaire is None or proprietaire.user_id is None or not perimetre.filter(pk=proprietaire.user_id).exists():
        return []
    par_bien = {}
    for source, bien_id in _biens_cites_avec_le_proprietaire(perimetre, proprietaire):
        par_bien.setdefault(bien_id, set()).add(source)
    biens = FICHE_BIEN_LOCATIVE_locat.objects.in_bulk(par_bien)
    return [LienBien(bien=biens[pk], sources=tuple(sorted(par_bien[pk]))) for pk in sorted(biens)]
