"""Graphe des relations d'un bien, calculé sur les données réelles de l'agence (PIG-2, ADR-0013). Aucune relation n'est inventée.

Une relation est **CONFIRMÉE** quand ce qu'elle dit est, à la lettre, ce que disent les liens stockés (« dossier de travaux du bien », « devis d'un
dossier du bien »). Elle est **SUGGÉRÉE** quand elle affirme PLUS que les liens stockés : une propriété (il n'existe que des fiches qui citent le
propriétaire et le bien), un bail ou un mandat relié à un bien par une adresse écrite à la main, un locataire atteint par ce bail. Une suggestion
dit toujours d'où elle vient et doit être confirmée par une personne : elle n'est jamais enregistrée ni présentée comme un fait.

Périmètre : les tables de biens sont globales (ni compte, ni agence). Un bien n'est donc visible que si une fiche de l'agence le cite
(`biens_visibles`), et chaque relation n'est lue que dans les fiches dont l'auteur appartient à l'agence (`core.scope`). Le nombre de requêtes
ne dépend pas du nombre de fiches.

Hors du graphe, faute de donnée fiable : les équipements (table sans propriétaire de ligne : les montrer fuirait entre agences), les budgets
(aucun budget n'est enregistré), la propriété juridique (aucun lien de propriété n'existe).
"""
import re
import unicodedata
from dataclasses import dataclass

from django.db.models import Q

from core.relations import (
    BAIL_DEBUT,
    BAIL_FIN,
    MANDAT_DEBUT,
    MANDAT_FIN,
    ORDRE_DES_CATEGORIES,
    PAIEMENT,
    Evenement,
    _evenement,
    _ordres_de_service,
    chronologie_du_bien,
)
from core.agence_active import agence_active_en_sous_requete
from core.scope import perimetre_de
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import (
    EcheanceLoyer,
    FICHE_BIEN_LOCATIVE_locat,
    FICHE_CONTRAT_BAIL_locat,
    FICHE_LOCATAIRE_locat,
    FICHE_PROPRIETAIRE_locat,
)
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import (
    FICHE_AUTRE_INFOS,
    FICHE_DEMANDE_AVIS_TRAVAUX,
    FICHE_DOSSIER_TRAVAUX,
    FICHE_INTERVENTION,
    FICHE_PROPOSITION_TRAVAUX,
    FICHE_SINISTRE,
)

CONFIRMEE, SUGGEREE = "confirmee", "suggeree"
TYPES_SUGGERES = frozenset({"proprietaire", "bail", "locataire", "mandat"})
LIBELLE_COURT = 60
LIBELLES = {
    "dossier_travaux": "Dossier de travaux", "sinistre": "Sinistre", "pret": "Prêt", "document": "Document",
    "intervention": "Intervention", "ordre_de_service": "Ordre de service", "devis": "Devis", "demande_avis": "Demande d'avis",
    "prestataire": "Prestataire", "proprietaire": "Propriétaire cité", "bail": "Bail", "locataire": "Locataire", "mandat": "Mandat",
}
SOURCE_DEVIS = "a remis un devis pour un dossier de travaux du bien"
SOURCE_AVIS = "a reçu une demande d'avis pour un dossier de travaux du bien"
SOURCE_ARTISAN = "est l'artisan d'un dossier de travaux du bien"
SOURCE_BAIL = "adresse du bail identique à la désignation du bien (à confirmer par une personne)"
SOURCE_MANDAT = "adresse du mandat identique à la désignation du bien (à confirmer par une personne)"


@dataclass(frozen=True)
class Relation:
    type: str
    libelle: str
    statut: str
    cible_type: str
    cible_id: str
    cible_libelle: str
    source: str


def normaliser(texte):
    """Texte comparable : sans accents, minuscules, ponctuation et espaces multiples ramenés à un espace."""
    if not texte:
        return ""
    decompose = unicodedata.normalize("NFKD", str(texte))
    sans_accents = "".join(caractere for caractere in decompose if not unicodedata.combining(caractere))
    return re.sub(r"[^a-z0-9]+", " ", sans_accents.casefold()).strip()


def _est_connecte(user):
    return user is not None and getattr(user, "is_authenticated", False)


def biens_visibles(user, *, avec_propres=True):
    """Biens de l'agence, et biens cités par au moins une de ses fiches (dossier, sinistre, prêt, document, lieu d'intervention)."""
    perimetre = perimetre_de(user)
    propres = Q(organisation_id=agence_active_en_sous_requete(user)) if avec_propres else Q(pk__in=[])   # un bien appartient à une agence : le sien est visible sans fiche qui le cite
    cites = (
        propres
        | Q(pk__in=FICHE_DOSSIER_TRAVAUX.objects.filter(perimetre.q, bien__isnull=False).values("bien_id"))
        | Q(pk__in=FICHE_SINISTRE.objects.filter(perimetre.q).values("bien_id"))
        | Q(pk__in=FICHE_PRET_IMMOBILIER.objects.filter(perimetre.q, bien__isnull=False).values("bien_id"))
        | Q(pk__in=FICHE_DOCUMENT.objects.filter(perimetre.q, bien__isnull=False).values("bien_id"))
        | Q(pk__in=FICHE_INTERVENTION.objects.filter(perimetre.via("dossier_travaux"), perimetre.via("sinistre"), lieu_interv_bien__isnull=False)
            .values("lieu_interv_bien_id")))
    return FICHE_BIEN_LOCATIVE_locat.objects.filter(cites).order_by("pk")


def bien_visible(user, bien):
    return bien is not None and _est_connecte(user) and biens_visibles(user).filter(pk=bien.pk).exists()


def _relation(type_, fiche, libelle, statut, source, cible_libelle=None):
    return Relation(type=type_, libelle=LIBELLES[type_], statut=statut, cible_type=fiche._meta.label_lower, cible_id=str(fiche.pk),
                    cible_libelle=cible_libelle if cible_libelle is not None else libelle, source=source)


def _confirmees_simples(perimetre, bien):
    """(relations, fiches) des liens stockés directement du bien : dossiers, sinistres, prêts, documents."""
    dossiers = list(FICHE_DOSSIER_TRAVAUX.objects.filter(perimetre.q, bien=bien))
    sinistres = list(FICHE_SINISTRE.objects.filter(perimetre.q, bien=bien))
    prets = list(FICHE_PRET_IMMOBILIER.objects.filter(perimetre.q, bien=bien))
    documents = list(FICHE_DOCUMENT.objects.filter(perimetre.q, bien=bien))
    relations = [
        *(_relation("dossier_travaux", dossier, dossier.designation, CONFIRMEE, "dossier de travaux rattaché au bien") for dossier in dossiers),
        *(_relation("sinistre", sinistre, sinistre.designation, CONFIRMEE, "sinistre rattaché au bien") for sinistre in sinistres),
        *(_relation("pret", pret, pret.designation, CONFIRMEE, "prêt rattaché au bien") for pret in prets),
        *(_relation("document", document, document.name, CONFIRMEE, "document rattaché au bien") for document in documents),
    ]
    return relations, (dossiers, sinistres, prets, documents)


def _confirmees_des_travaux(perimetre, bien):
    """Interventions, ordres, devis, demandes d'avis et prestataires atteints par les dossiers et sinistres du bien (parents dans l'agence)."""
    relations = []
    interventions = FICHE_INTERVENTION.objects.filter(perimetre.via("dossier_travaux"), perimetre.via("sinistre"), 
        Q(dossier_travaux__bien=bien) | Q(sinistre__bien=bien) | Q(lieu_interv_bien=bien))
    relations += [_relation("intervention", intervention, (intervention.description or "")[:LIBELLE_COURT], CONFIRMEE, "intervention d'un dossier ou sinistre du bien")
                  for intervention in interventions]
    relations += [_relation("ordre_de_service", ordre, ordre.designation, CONFIRMEE, "ordre de service d'un dossier ou sinistre du bien")
                  for ordre in _ordres_de_service(perimetre, bien)]
    prestataires = {}
    for modele, type_, source in ((FICHE_PROPOSITION_TRAVAUX, "devis", SOURCE_DEVIS), (FICHE_DEMANDE_AVIS_TRAVAUX, "demande_avis", SOURCE_AVIS)):
        for fiche in modele.objects.filter(perimetre.via("dossier_travaux"), dossier_travaux__bien=bien).select_related("fournisseur"):
            libelle = getattr(fiche, "reference_devis", None) or getattr(fiche, "libelle", "")
            relations.append(_relation(type_, fiche, libelle, CONFIRMEE, "document de consultation d'un dossier de travaux du bien"))
            prestataires[(fiche.fournisseur_id, source)] = fiche.fournisseur
    artisans = FICHE_AUTRE_INFOS.objects.filter(perimetre.via("dossier_travaux"), perimetre.via("sinistre"), 
        Q(dossier_travaux__bien=bien) | Q(sinistre__bien=bien)).select_related("artisan")
    for fiche in artisans:
        prestataires[(fiche.artisan_id, SOURCE_ARTISAN)] = fiche.artisan
    relations += [_relation("prestataire", f, f.name, CONFIRMEE, source) for (_, source), f in prestataires.items()]
    return relations


def _proprietaires_cites(perimetre, fiches):
    """Propriétaires de l'agence cités par les fiches liées au bien : {id: sources}. Un propriétaire d'une autre agence n'est jamais révélé."""
    dossiers, sinistres, prets, documents = fiches
    sources = {}
    for nom, cites in (("dossier_travaux", (dossier.proprietaire_id for dossier in dossiers)), ("sinistre", (sinistre.proprietaire_id for sinistre in sinistres)),
                       ("pret", (pret.proprio_id for pret in prets)), ("document", (document.proprietaire_id for document in documents))):
        for identifiant in cites:
            if identifiant is not None:
                sources.setdefault(identifiant, set()).add(nom)
    proprietaires = FICHE_PROPRIETAIRE_locat.objects.filter(perimetre.q, pk__in=sources)
    return [(proprietaire, sources[proprietaire.pk]) for proprietaire in proprietaires]


def _suggestions_par_adresse(perimetre, bien):
    """(baux, mandats) de l'agence dont l'adresse écrite est identique à la désignation du bien. Une adresse vide ne correspond à rien."""
    cible = normaliser(bien.designation)
    if not cible:
        return [], []
    baux = [bail for bail in FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre.q).select_related("locataire")
            if normaliser(bail.adresse_du_bien) == cible]
    mandats = [mandat for mandat in FICHE_PROJET_MANDAT.objects.filter(perimetre.q) if normaliser(mandat.adress_mandat) == cible]
    return baux, mandats


def _suggerees(perimetre, bien, fiches):
    relations = []
    for proprietaire, sources in _proprietaires_cites(perimetre, fiches):
        relations.append(_relation("proprietaire", proprietaire, proprietaire.name, SUGGEREE, "cité par : " + ", ".join(sorted(sources))))
    baux, mandats = _suggestions_par_adresse(perimetre, bien)
    for bail in baux:
        relations.append(_relation("bail", bail, bail.designation, SUGGEREE, SOURCE_BAIL))
        locataire = bail.locataire
        if locataire is not None and FICHE_LOCATAIRE_locat.objects.filter(perimetre.q, pk=locataire.pk).exists():
            relations.append(_relation("locataire", locataire, locataire.name, SUGGEREE, f"locataire du bail « {bail.designation} » (relation suggérée)"))
    relations += [_relation("mandat", mandat, mandat.numero_projet_mandat, SUGGEREE, SOURCE_MANDAT) for mandat in mandats]
    return relations


def relations_du_bien(user, bien) -> tuple:
    """Relations du bien, les confirmées d'abord. Vide pour un utilisateur absent ou anonyme, ou si aucune fiche de l'agence ne le cite."""
    if bien is None or not _est_connecte(user):
        return ()
    perimetre = perimetre_de(user)
    simples, fiches = _confirmees_simples(perimetre, bien)
    relations = [*simples, *_confirmees_des_travaux(perimetre, bien), *_suggerees(perimetre, bien, fiches)]
    return tuple(sorted(relations, key=lambda relation: (relation.statut != CONFIRMEE, relation.type, int(relation.cible_id), relation.source)))


def chronologie_etendue(user, bien) -> tuple:
    """Chronologie PIG-1 (liens stockés) complétée des événements d'un bail, d'un mandat et des règlements de loyer reliés au bien par adresse.

    Ces derniers sont marqués « suggeree » : ils dépendent d'une relation à confirmer.
    """
    stockes = chronologie_du_bien(user, bien)
    if bien is None or not _est_connecte(user):
        return stockes
    perimetre = perimetre_de(user)
    baux, mandats = _suggestions_par_adresse(perimetre, bien)
    evenements = [Evenement(evenement.date, evenement.categorie, evenement.libelle, evenement.statut, evenement.objet, evenement.identifiant, CONFIRMEE) for evenement in stockes]
    for bail in baux:
        for categorie, date in ((BAIL_DEBUT, bail.date_debut), (BAIL_FIN, bail.date_fin)):
            if date is not None:
                evenements.append(_evenement_suggere(date, categorie, bail.designation, bail))
    for mandat in mandats:
        for categorie, date in ((MANDAT_DEBUT, mandat.date_deb), (MANDAT_FIN, mandat.date_fin)):
            evenements.append(_evenement_suggere(date, categorie, mandat.numero_projet_mandat, mandat))
    reglements = EcheanceLoyer.objects.filter(perimetre.q, bail__in=[bail.pk for bail in baux], date_dernier_reglement__isnull=False)
    evenements += [_evenement_suggere(reglement.date_dernier_reglement, PAIEMENT, f"Règlement de loyer ({reglement.montant_regle} €)", reglement) for reglement in reglements]
    return tuple(sorted(evenements, key=lambda evenement: (evenement.date, ORDRE_DES_CATEGORIES.index(evenement.categorie), evenement.identifiant)))


def _evenement_suggere(date, categorie, libelle, fiche):
    base = _evenement(date, categorie, libelle, "", fiche)
    return Evenement(base.date, base.categorie, base.libelle, base.statut, base.objet, base.identifiant, SUGGEREE)
