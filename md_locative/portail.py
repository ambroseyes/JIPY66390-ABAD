"""Portails locataire et propriétaire (INV-16) : accès externes distincts, révocables, bornés par lot, période, rôle et pièce.

`md_extranet` (annuaire de prestataires) n'est PAS touché : un accès externe est une personne qui consulte SES données, pas un prestataire de l'agence.
Principes :
- le jeton (256 bits) n'est jamais conservé, seul son hachage l'est ; il ne se relit pas : on en émet un nouveau (`renouveler_lien`) ;
- CHAQUE requête relit l'accès (`resoudre`) : révocation et expiration agissent immédiatement, y compris entre une liste et un téléchargement ;
- un accès ne s'ouvre que sur des baux de la même agence ET réellement liés à la personne (locataire principal ou colocataire ; propriétaire du bail) ;
- le rôle fixe la nature des données : le locataire voit ses échéances et ce qu'il doit ; le propriétaire voit les encaissements du lot, sans coordonnées du locataire.
Aucune règle juridique de partage n'est inventée : c'est à l'agence de décider ce qu'elle ouvre, pièce par pièce.
"""
import datetime
import hashlib
import secrets
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.db.models import Exists, Q
from django.utils import timezone

from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE
from core.machine import PermissionRefusee
from core.scope import fiches_de_l_agence
from core.services import organisation_de
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import (AccesExterne, DroitAcces, DroitPiece, EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat,
                                FICHE_PROPRIETAIRE_locat)

VALIDITE_PAR_DEFAUT = datetime.timedelta(days=30)
VALIDITE_MAXIMALE = datetime.timedelta(days=365)
TAILLE_MAX_JETON = 100
INTERVALLE_USAGE = datetime.timedelta(minutes=1)     # au plus une écriture de `derniere_utilisation_le` par minute et par accès


class AccesRefuse(Exception):
    """Demande invalide (partie, bail ou pièce hors agence ou non liés, durée absurde…). Le message est affichable."""


@dataclass(frozen=True)
class Emission:
    acces: object
    jeton: str | None      # None : demande rejouée, le jeton d'origine n'est plus lisible (voir `renouveler_lien`)
    rejoue: bool


def hacher(jeton):
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


def _exiger_ecriture(user):
    if not peut(user, DONNEES_ECRIRE):
        raise PermissionRefusee("Vous n'avez pas le droit de gérer les accès externes.")


def _bails_lies(user, role, partie, bail_pks):
    bails = list(fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.filter(pk__in=bail_pks), user))
    if not bails or len(bails) != len(set(bail_pks)):
        raise AccesRefuse("Un des baux demandés est introuvable dans votre agence.")
    for bail in bails:
        if role == AccesExterne.LOCATAIRE:
            lie = bail.locataire_id == partie.pk or bail.colocataires.filter(pk=partie.pk).exists()
        else:
            lie = bail.proprietaire_id == partie.pk
        if not lie:
            raise AccesRefuse(f"Le bail « {bail.designation} » n'est pas lié à cette personne.")
    return bails


def emettre(user, *, role, partie_pk, bail_pks, email, periode=(None, None), pieces=(), cle="", validite=VALIDITE_PAR_DEFAUT) -> Emission:
    """Crée un accès externe et son jeton. Rejouable par `cle` : la même clé dans l'agence renvoie l'accès existant, sans second jeton."""
    _exiger_ecriture(user)
    organisation = organisation_de(user)
    if organisation is None or role not in (AccesExterne.LOCATAIRE, AccesExterne.PROPRIETAIRE):
        raise AccesRefuse("Demande invalide.")
    cle = str(cle or "")[:100]
    if cle:
        existant = AccesExterne.objects.filter(organisation=organisation, cle=cle).first()
        if existant is not None:
            return Emission(existant, None, True)
    _validite_bornee(validite)
    debut, fin = periode
    if debut and fin and fin < debut:
        raise AccesRefuse("La fin de la période ne peut pas précéder son début.")
    modele, champ = (FICHE_LOCATAIRE_locat, "locataire") if role == AccesExterne.LOCATAIRE else (FICHE_PROPRIETAIRE_locat, "proprietaire")
    partie = fiches_de_l_agence(modele.objects.all(), user).filter(pk=partie_pk).first()
    if partie is None:
        raise AccesRefuse("Personne introuvable dans votre agence.")
    bails = _bails_lies(user, role, partie, list(bail_pks))
    documents = list(fiches_de_l_agence(FICHE_DOCUMENT.objects.filter(pk__in=list(pieces)), user))
    if len(documents) != len(set(pieces)):
        raise AccesRefuse("Un des documents demandés est introuvable dans votre agence.")
    jeton = secrets.token_urlsafe(32)
    try:
        with transaction.atomic():
            acces = AccesExterne.objects.create(
                organisation=organisation, user=user, role=role, email=(email or "").strip().lower(), jeton_hash=hacher(jeton), cle=cle,
                expire_le=timezone.now() + validite, **{champ: partie})
            DroitAcces.objects.bulk_create([DroitAcces(acces=acces, bail=bail, periode_debut=debut, periode_fin=fin) for bail in bails])
            DroitPiece.objects.bulk_create([DroitPiece(acces=acces, document=document) for document in documents])
    except IntegrityError:        # deux émissions simultanées de la même clé : la contrainte garde la première
        existant = AccesExterne.objects.filter(organisation=organisation, cle=cle).first() if cle else None
        if existant is None:
            raise
        return Emission(existant, None, True)
    return Emission(acces, jeton, False)


def _validite_bornee(validite):
    if not isinstance(validite, datetime.timedelta) or not datetime.timedelta(0) < validite <= VALIDITE_MAXIMALE:
        raise AccesRefuse("La durée de validité doit être comprise entre un instant et un an.")
    return validite


def _acces_de_l_agence(user, acces_pk):
    acces = fiches_de_l_agence(AccesExterne.objects.all(), user).filter(pk=acces_pk).first()
    if acces is None:
        raise AccesRefuse("Accès introuvable.")
    return acces


def revoquer(user, acces_pk):
    """Révoque l'accès (immédiat, définitif). Rejouable."""
    _exiger_ecriture(user)
    acces = _acces_de_l_agence(user, acces_pk)
    AccesExterne.objects.filter(pk=acces.pk, revoque_le__isnull=True).update(revoque_le=timezone.now())
    return _acces_de_l_agence(user, acces_pk)


def renouveler_lien(user, acces_pk, validite=VALIDITE_PAR_DEFAUT):
    """Remplace le jeton d'un accès non révoqué (l'ancien lien cesse de fonctionner) et renvoie le nouveau, lisible une seule fois."""
    _exiger_ecriture(user)
    acces = _acces_de_l_agence(user, acces_pk)
    if acces.revoque_le is not None:
        raise AccesRefuse("Cet accès est révoqué : créez un nouvel accès.")
    _validite_bornee(validite)
    jeton = secrets.token_urlsafe(32)
    AccesExterne.objects.filter(pk=acces.pk, revoque_le__isnull=True).update(jeton_hash=hacher(jeton), expire_le=timezone.now() + validite)
    return jeton


def resoudre(jeton):
    """L'accès valide (non révoqué, non expiré) porté par ce jeton, ou None : on ne distingue jamais les cas vis-à-vis de l'extérieur."""
    if not jeton or len(jeton) > TAILLE_MAX_JETON:
        return None
    acces = AccesExterne.objects.select_related("locataire", "proprietaire", "organisation").filter(jeton_hash=hacher(jeton)).first()
    if acces is None or acces.revoque_le is not None or acces.expire_le <= timezone.now():
        return None
    maintenant = timezone.now()
    AccesExterne.objects.filter(pk=acces.pk).filter(
        Q(derniere_utilisation_le__isnull=True) | Q(derniere_utilisation_le__lt=maintenant - INTERVALLE_USAGE)).update(derniere_utilisation_le=maintenant)
    return acces


def _relation_vivante(acces):
    """Les baux de l'agence encore liés à la personne ET en vigueur : seule cette relation ouvre des données, à chaque lecture."""
    baux = FICHE_CONTRAT_BAIL_locat.objects.filter(organisation=acces.organisation, etat_cycle=FICHE_CONTRAT_BAIL_locat.ETAT_EN_VIGUEUR)
    if acces.role == AccesExterne.LOCATAIRE:
        return baux.filter(Q(locataire_id=acces.locataire_id) | Q(colocataires=acces.locataire_id))
    return baux.filter(proprietaire_id=acces.proprietaire_id)


def _droits_vivants(acces):
    return acces.droits.select_related("bail", "bail__locataire").filter(bail__in=_relation_vivante(acces).values("pk"))


def revoquer_pour_bail(bail):
    """Sortie ou archivage du bail : révoque les accès qui n'ont plus aucun bail en vigueur (un accès sur un autre bail vivant reste).
    À appeler dans la transaction de la transition (le bail y est encore lu « en vigueur » : il est exclu explicitement) ; rejouable (ne touche pas un accès déjà révoqué)."""
    for acces in AccesExterne.objects.filter(droits__bail=bail, revoque_le__isnull=True).distinct():
        if not _droits_vivants(acces).exclude(bail=bail).exists():
            AccesExterne.objects.filter(pk=acces.pk, revoque_le__isnull=True).update(revoque_le=timezone.now())


def _bornes(droit):
    return droit.periode_debut, droit.periode_fin


def contenu(acces, aujourd_hui):
    """Ce que l'accès a le droit de voir : une liste de lots, chacun avec ses échéances de la période (jamais au-delà des droits)."""
    lots = []
    for droit in _droits_vivants(acces):
        bail = droit.bail
        echeances = EcheanceLoyer.objects.filter(bail=bail, organisation=acces.organisation)
        debut, fin = _bornes(droit)
        if debut:
            echeances = echeances.filter(date_echeance__gte=debut)
        if fin:
            echeances = echeances.filter(date_echeance__lte=fin)
        lignes = [{"echeance": e, "statut": e.statut(aujourd_hui)} for e in echeances.order_by("date_echeance")]
        lot = {"bail": bail, "periode": (debut, fin), "echeances": lignes}
        if acces.role == AccesExterne.PROPRIETAIRE:
            lot["encaisse"] = sum((ligne["echeance"].montant_regle for ligne in lignes), start=0)
            lot["attendu"] = sum((ligne["echeance"].montant for ligne in lignes), start=0)
            lot["locataire_nom"] = bail.locataire.name if bail.locataire else ""
        else:
            lot["reste_a_payer"] = sum((ligne["echeance"].reste_a_payer for ligne in lignes), start=0)
        lots.append(lot)
    return lots


def documents_visibles(acces):
    vivants = _droits_vivants(acces).values("bail_id")
    ouverts = FICHE_DOCUMENT.objects.filter(droits_externes__acces=acces, organisation=acces.organisation)
    return ouverts.filter(Q(bail__isnull=True) | Q(bail_id__in=vivants)).filter(Exists(vivants)).order_by("name")


def document_autorise(jeton, document_pk):
    """Le document, si l'accès est TOUJOURS valide et que ce document lui est ouvert ; sinon None (rien n'est lu)."""
    acces = resoudre(jeton)
    if acces is None:
        return None
    return documents_visibles(acces).filter(pk=document_pk).first()


def brancher_entree(entree, user):
    """Étape « accès externe » de l'entrée d'un locataire : un seul accès par entrée (clé `entree-<id>`), jamais deux invitations."""
    from md_locative.entree import DependanceAbsente
    if not (entree.locataire.email or "").strip():
        raise DependanceAbsente("l'adresse e-mail du locataire est à renseigner")
    emettre(user, role=AccesExterne.LOCATAIRE, partie_pk=entree.locataire_id, bail_pks=[entree.bail_id], email=entree.locataire.email,
            cle=f"entree-{entree.pk}")
