"""Entrée d'un locataire (INV-07) : dossier -> bail -> état des lieux -> échéancier -> accès externe, avec reprise sans doublon.

Garanties :
- `ouvrir` est rejouable : la même clé, dans la même agence, renvoie la même entrée ;
- chaque étape s'exécute dans sa propre transaction et est consignée ; une étape faite n'est jamais refaite, une étape en échec est reprise ;
- le bail et son rattachement à l'entrée s'écrivent ENSEMBLE (une interruption ne laisse pas de bail orphelin) ; l'échéancier n'ajoute que les mois
  manquants (`generer_echeances`) : jamais deux échéanciers ; l'invitation est une seule par (entrée) grâce à sa propre clé ;
- les étapes dont le module n'est pas branché restent « en attente » : jamais un succès fictif. Un module se branche par `brancher`.
La machine `MACHINE_ENTREE` ne laisse terminer l'entrée que si TOUTES les étapes sont faites. Un événement est publié à chaque étape terminée.
"""
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction

from core.catalogue import DONNEES_ECRIRE
from core.evenements import publier
from core.machine import MachineAEtats, PermissionRefusee, Transition, effectuer_transition
from core.scope import fiches_de_l_agence
from core.services import organisation_de
from md_locative.loyers import generer_echeances
from md_locative.models import EntreeLocataire, EtapeEntree, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat

logger = logging.getLogger(__name__)

DOSSIER, BAIL, ETAT_DES_LIEUX, ECHEANCIER, ACCES_EXTERNE = "dossier", "bail", "etat_des_lieux", "echeancier", "acces_externe"
ORDRE = (DOSSIER, BAIL, ETAT_DES_LIEUX, ECHEANCIER, ACCES_EXTERNE)
LIBELLES = {DOSSIER: "Dossier du locataire", BAIL: "Bail", ETAT_DES_LIEUX: "État des lieux d'entrée", ECHEANCIER: "Échéancier des loyers",
            ACCES_EXTERNE: "Accès externe du locataire"}
CHAMPS_DATE = ("date_debut", "date_fin")
CHAMPS_MONTANT = ("loyer_mensuel", "charges_mensuelles", "depot_garantie")


class EntreeIntrouvable(Exception):
    pass


class DependanceAbsente(Exception):
    """L'étape dépend d'un module non branché : elle reste en attente (jamais réussie à vide)."""


@dataclass(frozen=True)
class Resume:
    entree: object
    creee: bool
    terminee: bool


_branchements: dict[str, Callable] = {}


def brancher(etape, fonction):
    """Branche `fonction(entree, user)` sur une étape optionnelle (état des lieux, accès externe). Idempotent : la fonction doit l'être aussi."""
    if etape not in (ETAT_DES_LIEUX, ACCES_EXTERNE):
        raise ValueError(f"L'étape « {etape} » n'est pas branchable.")
    _branchements[etape] = fonction


def debrancher(etape):
    _branchements.pop(etape, None)


def _garde_terminer(entree, _user, _contexte):
    manquantes = [LIBELLES[e] for e in ORDRE if not entree.etapes.filter(etape=e, etat=EtapeEntree.FAITE).exists()]
    return f"Étapes non terminées : {', '.join(manquantes)}." if manquantes else None


MACHINE_ENTREE = MachineAEtats(
    nom="entree_locataire",
    etats=(EntreeLocataire.EN_COURS, EntreeLocataire.TERMINEE, EntreeLocataire.ABANDONNEE),
    initial=EntreeLocataire.EN_COURS,
    transitions=(
        Transition("terminer", (EntreeLocataire.EN_COURS,), EntreeLocataire.TERMINEE, "entree_locataire.terminee.v1",
                   permission=DONNEES_ECRIRE, garde=_garde_terminer),
        Transition("abandonner", (EntreeLocataire.EN_COURS,), EntreeLocataire.ABANDONNEE, "entree_locataire.abandonnee.v1", permission=DONNEES_ECRIRE),
    ),
)


def serialiser(donnees):
    """Saisie du bail (issue du formulaire) -> dictionnaire JSON : montants et dates en texte, liens en identifiants."""
    sortie = {}
    for champ, valeur in donnees.items():
        if champ == "colocataires":
            sortie[champ] = [c.pk for c in valeur]
        elif champ in ("locataire", "proprietaire"):
            sortie[champ] = valeur.pk if valeur is not None else None
        elif isinstance(valeur, date):
            sortie[champ] = valeur.isoformat()
        elif isinstance(valeur, Decimal):
            sortie[champ] = str(valeur)
        else:
            sortie[champ] = valeur
    return sortie


def _entree_de_l_agence(user, pk):
    entree = fiches_de_l_agence(EntreeLocataire.objects.select_related("locataire", "bail"), user).filter(pk=pk).first()
    if entree is None:
        raise EntreeIntrouvable(pk)
    return entree


def _exiger_ecriture(user):
    if not peut_ecrire(user):
        raise PermissionRefusee("Vous n'avez pas le droit d'ouvrir ou de reprendre une entrée de locataire.")


def peut_ecrire(user):
    from core.autorisation import peut
    return peut(user, DONNEES_ECRIRE)


def ouvrir(user, *, cle, locataire_pk, donnees) -> Resume:
    """Ouvre (ou retrouve, par sa clé) l'entrée d'un locataire de l'agence, puis la fait avancer. `donnees` : voir `serialiser`."""
    _exiger_ecriture(user)
    organisation = organisation_de(user)
    locataire = fiches_de_l_agence(FICHE_LOCATAIRE_locat.objects.all(), user).filter(pk=locataire_pk).first()
    if organisation is None or locataire is None:
        raise EntreeIntrouvable(locataire_pk)
    cle = str(cle or "")[:100]
    if not cle:
        raise ValueError("Une entrée porte toujours une clé d'idempotence.")
    creee = False
    try:
        with transaction.atomic():
            entree, creee = EntreeLocataire.objects.get_or_create(
                organisation=organisation, cle=cle, defaults={"user": user, "locataire": locataire, "donnees": donnees})
    except IntegrityError:        # deux envois simultanés : la contrainte garde la première
        entree = EntreeLocataire.objects.get(organisation=organisation, cle=cle)
    entree = _entree_de_l_agence(user, entree.pk)
    avance = avancer(user, entree.pk)
    return Resume(avance.entree, creee, avance.terminee)


def _noter(entree, etape, etat, detail=""):
    EtapeEntree.objects.update_or_create(entree=entree, etape=etape, defaults={"etat": etat, "detail": detail[:200]})


def _faite(entree, etape):
    return entree.etapes.filter(etape=etape, etat=EtapeEntree.FAITE).exists()


def _etape_dossier(entree, _user):
    if entree.locataire_id is None:
        raise ValueError("dossier incomplet")


def _creer_bail(donnees, entree):
    champs = {}
    for champ, valeur in donnees.items():
        if champ in CHAMPS_DATE:
            champs[champ] = date.fromisoformat(valeur) if valeur else None
        elif champ in CHAMPS_MONTANT:
            champs[champ] = Decimal(valeur or "0")
        elif champ in ("designation", "nature", "adresse_du_bien"):
            champs[champ] = valeur
    return FICHE_CONTRAT_BAIL_locat(user=entree.user, organisation=entree.organisation, locataire=entree.locataire,
                                    proprietaire_id=donnees.get("proprietaire"), **champs)


def _etape_bail(entree, _user):
    if entree.bail_id is not None:
        return
    with transaction.atomic():
        verrouillee = EntreeLocataire.objects.select_for_update().get(pk=entree.pk)   # une requête concurrente a pu créer le bail depuis notre lecture
        if verrouillee.bail_id is None:
            bail = _creer_bail(verrouillee.donnees, verrouillee)
            bail.save()
            bail.colocataires.set(verrouillee.donnees.get("colocataires") or [])
            EntreeLocataire.objects.filter(pk=verrouillee.pk).update(bail=bail)
    entree.refresh_from_db()


def _etape_echeancier(entree, _user):
    if entree.bail_id is None:
        raise DependanceAbsente("le bail n'existe pas encore")
    generer_echeances(entree.bail)


def _etape_branchee(etape):
    def executer(entree, user):
        fonction = _branchements.get(etape)
        if fonction is None:
            raise DependanceAbsente(f"« {LIBELLES[etape]} » n'est pas encore branché")
        fonction(entree, user)
    return executer


_ETAPES = {DOSSIER: _etape_dossier, BAIL: _etape_bail, ETAT_DES_LIEUX: _etape_branchee(ETAT_DES_LIEUX), ECHEANCIER: _etape_echeancier,
           ACCES_EXTERNE: _etape_branchee(ACCES_EXTERNE)}


def avancer(user, entree_pk) -> Resume:
    """Exécute chaque étape non faite, dans l'ordre. Une étape en échec est consignée sans arrêter les étapes indépendantes de celle-ci
    (l'échéancier attend le bail ; l'état des lieux et l'accès attendent le bail aussi). Rejouable à volonté."""
    _exiger_ecriture(user)
    entree = _entree_de_l_agence(user, entree_pk)
    if entree.etat != EntreeLocataire.EN_COURS:
        return Resume(entree, False, entree.etat == EntreeLocataire.TERMINEE)
    for etape in ORDRE:
        if _faite(entree, etape):
            continue
        if etape != BAIL and etape != DOSSIER and entree.bail_id is None:
            _noter(entree, etape, EtapeEntree.ATTENTE, "Le bail doit d'abord être créé.")
            continue
        try:
            _ETAPES[etape](entree, user)
        except DependanceAbsente as attente:
            _noter(entree, etape, EtapeEntree.ATTENTE, str(attente))
            continue
        except Exception as erreur:  # noqa: BLE001 - une étape en échec est consignée (classe seule : jamais de donnée personnelle) puis reprise
            logger.warning("entrée %s : étape %s en échec (%s)", entree.pk, etape, type(erreur).__name__)
            _noter(entree, etape, EtapeEntree.ECHEC, f"Erreur à reprendre ({type(erreur).__name__}).")
            entree.refresh_from_db()
            continue
        with transaction.atomic():
            _noter(entree, etape, EtapeEntree.FAITE)
            publier("entree_locataire.etape_terminee.v1", organisation=entree.organisation, objet=entree, acteur=user, charge={"etape": etape})
        entree.refresh_from_db()
    terminee = all(_faite(entree, e) for e in ORDRE)
    if terminee:
        effectuer_transition(MACHINE_ENTREE, entree, "etat", "terminer", user=user, organisation=entree.organisation)
        entree.refresh_from_db()
    return Resume(entree, False, terminee)


def abandonner(user, entree_pk):
    entree = _entree_de_l_agence(user, entree_pk)
    effectuer_transition(MACHINE_ENTREE, entree, "etat", "abandonner", user=user, organisation=entree.organisation)
    return _entree_de_l_agence(user, entree_pk)


def etapes_de(entree):
    """[(identifiant, libellé, état affiché, détail)] pour l'écran, dans l'ordre ; « à faire » pour une étape pas encore tentée."""
    notees = {e.etape: e for e in entree.etapes.all()}
    lignes = []
    for etape in ORDRE:
        ligne = notees.get(etape)
        lignes.append((etape, LIBELLES[etape], ligne.get_etat_display() if ligne else "À faire", ligne.detail if ligne else ""))
    return lignes
