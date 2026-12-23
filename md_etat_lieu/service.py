"""État des lieux (INV-11) : pièces, constats, photos privées, réserves contradictoires, validation, comparaison, export.

Règles :
- RIEN n'est constaté automatiquement : une pièce reste « à constater » tant qu'une personne n'a pas saisi son état ; la comparaison entrée/sortie SIGNALE un
  écart à examiner, elle ne conclut ni à une dégradation ni à une retenue (aucune règle de responsabilité n'est inventée) ;
- le brouillon se modifie ; la validation (machine `MACHINE_EDL`) fige pièces, constats, observations et photos ; une réserve contradictoire peut encore être
  ajoutée ou levée après validation, sans jamais modifier le constat ;
- les photos sont privées (stockage hors média public), contrôlées (PNG ou JPEG, signature, taille) et dédupliquées par empreinte ;
- tout est borné à l'agence (`core.scope`) : un objet d'une autre agence est « introuvable ».
"""
import csv
import datetime
import hashlib
import io
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone

from abonnements.services import AbonnementRefuseError, verifier_stockage
from core import antivirus
from core.autorisation import peut
from core.services import organisation_de
from core.catalogue import DONNEES_ECRIRE
from core.machine import MachineAEtats, PermissionRefusee, Transition, effectuer_transition
from core.scope import fiches_de_l_agence
from md_etat_lieu.models import (EtatDesLieux, FICHE_ELEMENT, PhotoEtatDesLieux, PieceEtatDesLieux, ReserveEtatDesLieux)
from md_locative import ocr
from md_locative.export_releve import cellule_sure
from md_locative.models import FICHE_CONTRAT_BAIL_locat

LONGUEUR_NOM, LONGUEUR_TEXTE, MOTIF_MAX = 80, 2000, 300
FORMATS_PHOTO = {"png", "jpg"}


class EtatDesLieuxRefuse(Exception):
    """Demande refusée ; le message est affichable (jamais de donnée personnelle)."""


class ReserveIntrouvable(EtatDesLieuxRefuse):
    """Réserve inconnue ou d'une autre agence (indiscernables)."""


def _ecriture(user):
    if not peut(user, DONNEES_ECRIRE):
        raise PermissionRefusee("Vous n'avez pas le droit de modifier un état des lieux.")


def _garde_validation(edl, _user, _contexte):
    pieces = list(edl.pieces.all())
    if not pieces:
        return "Ajoutez au moins une pièce avant de valider."
    manquantes = [p.nom for p in pieces if not p.constat]
    return f"Pièces à constater avant validation : {', '.join(manquantes)}." if manquantes else None


def _effet_validation(edl, contexte):
    edl.valide_le, edl.valide_par = timezone.now(), contexte["acteur"]
    return ["valide_le", "valide_par"]


MACHINE_EDL = MachineAEtats(
    nom="etat_des_lieux", etats=(EtatDesLieux.BROUILLON, EtatDesLieux.VALIDE), initial=EtatDesLieux.BROUILLON,
    transitions=(Transition("valider", (EtatDesLieux.BROUILLON,), EtatDesLieux.VALIDE, "etat_des_lieux.valide.v1",
                            permission=DONNEES_ECRIRE, garde=_garde_validation, effet=_effet_validation),),
)


def _edl(user, pk):
    edl = fiches_de_l_agence(EtatDesLieux.objects.select_related("bail"), user).filter(pk=pk).first()
    if edl is None:
        raise EtatDesLieuxRefuse("État des lieux introuvable.")
    return edl


def _piece(user, pk):
    piece = PieceEtatDesLieux.objects.select_related("edl", "edl__bail").filter(
        pk=pk, edl__in=fiches_de_l_agence(EtatDesLieux.objects.all(), user)).first()
    if piece is None:
        raise EtatDesLieuxRefuse("Pièce introuvable.")
    return piece


def edl_de_l_agence(user, pk):
    return _edl(user, pk)


def piece_de_l_agence(user, pk):
    return _piece(user, pk)


def _brouillon(edl):
    if edl.etat != EtatDesLieux.BROUILLON:
        raise EtatDesLieuxRefuse("Cet état des lieux est validé : le constat ne se modifie plus. Vous pouvez ajouter une réserve.")


def _verrouiller(edl):
    """Relit l'état des lieux sous verrou de ligne (à appeler dans `transaction.atomic()`) : l'état vu par l'appelant peut être périmé."""
    return EtatDesLieux.objects.select_related("bail").select_for_update(of=("self",)).get(pk=edl.pk)


def _verrouiller_brouillon(edl):
    """Verrouille puis exige le brouillon : aucune écriture ne passe après la validation."""
    frais = _verrouiller(edl)
    _brouillon(frais)
    return frais


def preparer(user, bail_pk, type_edl, date_constat):
    """(état des lieux, créé) : ouvre le brouillon d'un bail pour ce type, ou retrouve celui qui existe (rejouable). Les pièces viennent du référentiel
    d'éléments de l'agence ; aucun constat n'est pré-rempli."""
    _ecriture(user)
    if type_edl not in (EtatDesLieux.ENTREE, EtatDesLieux.SORTIE):
        raise EtatDesLieuxRefuse("Type d'état des lieux inconnu.")
    bail = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), user).filter(pk=bail_pk).first()
    if bail is None:
        raise EtatDesLieuxRefuse("Bail introuvable.")
    try:
        with transaction.atomic():
            edl, creee = EtatDesLieux.objects.get_or_create(bail=bail, type=type_edl, defaults={
                "user": user, "organisation": bail.organisation, "date_constat": date_constat})
            if creee:
                elements = fiches_de_l_agence(FICHE_ELEMENT.objects.all(), user).order_by("ordre", "pk")
                PieceEtatDesLieux.objects.bulk_create([PieceEtatDesLieux(edl=edl, nom=e.designation[:LONGUEUR_NOM], ordre=i) for i, e in enumerate(elements)],
                                                      ignore_conflicts=True)
    except IntegrityError:
        edl, creee = EtatDesLieux.objects.get(bail=bail, type=type_edl), False
    return edl, creee


def ajouter_piece(user, edl_pk, nom):
    _ecriture(user)
    lu = _edl(user, edl_pk)
    nom = (nom or "").strip()
    if not nom or len(nom) > LONGUEUR_NOM:
        _brouillon(lu)
        raise EtatDesLieuxRefuse(f"Le nom de la pièce est obligatoire ({LONGUEUR_NOM} caractères au plus).")
    with transaction.atomic():
        edl = _verrouiller_brouillon(lu)
        if edl.pieces.filter(nom__iexact=nom).exists():
            raise EtatDesLieuxRefuse("Cette pièce existe déjà dans cet état des lieux.")
        return PieceEtatDesLieux.objects.create(edl=edl, nom=nom, ordre=edl.pieces.count())


def renseigner(user, piece_pk, constat, observation=""):
    """Saisit le constat d'une pièce (par une personne). `constat` vide : la pièce redevient « à constater »."""
    _ecriture(user)
    piece = _piece(user, piece_pk)
    if constat not in {c for c, _ in PieceEtatDesLieux.CONSTATS}:
        _brouillon(piece.edl)
        raise EtatDesLieuxRefuse("Constat inconnu.")
    if len(observation or "") > LONGUEUR_TEXTE:
        _brouillon(piece.edl)
        raise EtatDesLieuxRefuse(f"Les observations ne peuvent pas dépasser {LONGUEUR_TEXTE} caractères.")
    with transaction.atomic():
        _verrouiller_brouillon(piece.edl)
        piece.constat, piece.observation = constat, (observation or "").strip()
        piece.save(update_fields=["constat", "observation"])
    return piece


def ajouter_photo(user, piece_pk, nom, octets):
    """(photo, créée) : photo privée d'une pièce du brouillon. PNG ou JPEG seulement ; la même image sur la même pièce n'est enregistrée qu'une fois."""
    _ecriture(user)
    piece = _piece(user, piece_pk)
    _brouillon(piece.edl)
    try:
        format_ = ocr.controler_fichier(nom, octets)
    except ocr.DepotRefuse as refus:
        raise EtatDesLieuxRefuse(str(refus)) from None
    if format_ not in FORMATS_PHOTO:
        raise EtatDesLieuxRefuse("Une photo est au format PNG ou JPEG.")
    empreinte = hashlib.sha256(octets).hexdigest()
    try:
        with transaction.atomic():
            _verrouiller_brouillon(piece.edl)
            existante = piece.photos.filter(empreinte=empreinte).first()
            if existante is not None:
                return existante, False
            try:
                verifier_stockage(organisation_de(user), len(octets))
            except AbonnementRefuseError as refus:
                raise EtatDesLieuxRefuse(str(refus)) from None
            try:
                statut_controle = antivirus.statut_du_flux(io.BytesIO(octets))
            except ValidationError as refus:
                raise EtatDesLieuxRefuse(refus.messages[0]) from None
            photo = PhotoEtatDesLieux(piece=piece, statut_controle=statut_controle, format=format_, taille=len(octets), empreinte=empreinte, ajoutee_par=user)
            photo.fichier.save(f"photo.{format_}", ContentFile(octets), save=False)
            photo.save()
    except IntegrityError:
        return piece.photos.get(empreinte=empreinte), False
    return photo, True


def photo_de_l_agence(user, photo_pk):
    photo = PhotoEtatDesLieux.objects.select_related("piece__edl").filter(
        pk=photo_pk, piece__edl__in=fiches_de_l_agence(EtatDesLieux.objects.all(), user)).first()
    if photo is None:
        raise EtatDesLieuxRefuse("Photo introuvable.")
    return photo


def ajouter_reserve(user, piece_pk, auteur_role, texte):
    """Réserve contradictoire : permise aussi après validation ; elle ne touche jamais au constat."""
    _ecriture(user)
    piece = _piece(user, piece_pk)
    if auteur_role not in {r for r, _ in ReserveEtatDesLieux.AUTEURS}:
        raise EtatDesLieuxRefuse("Auteur de la réserve inconnu.")
    texte = (texte or "").strip()
    if not texte or len(texte) > LONGUEUR_TEXTE:
        raise EtatDesLieuxRefuse(f"Le texte de la réserve est obligatoire ({LONGUEUR_TEXTE} caractères au plus).")
    return ReserveEtatDesLieux.objects.create(piece=piece, auteur_role=auteur_role, texte=texte, enregistree_par=user)


def lever_reserve(user, reserve_pk, motif):
    _ecriture(user)
    reserve = ReserveEtatDesLieux.objects.select_related("piece__edl").filter(
        pk=reserve_pk, piece__edl__in=fiches_de_l_agence(EtatDesLieux.objects.all(), user)).first()
    if reserve is None:
        raise ReserveIntrouvable("Réserve introuvable.")
    motif = (motif or "").strip()
    if not motif or len(motif) > MOTIF_MAX:
        raise EtatDesLieuxRefuse("Le motif de la levée est obligatoire.")
    ReserveEtatDesLieux.objects.filter(pk=reserve.pk, statut=ReserveEtatDesLieux.OUVERTE).update(
        statut=ReserveEtatDesLieux.LEVEE, motif_levee=motif, levee_le=timezone.now())
    return ReserveEtatDesLieux.objects.get(pk=reserve.pk)


def valider(user, edl_pk):
    """Valide l'état des lieux (machine) : toutes les pièces constatées ; les réserves ouvertes restent visibles et exportées."""
    lu = _edl(user, edl_pk)
    with transaction.atomic():
        edl = _verrouiller(lu)       # revérifie l'état et les pièces sous le même verrou que les écritures
        effectuer_transition(MACHINE_EDL, edl, "etat", "valider", user=user, organisation=edl.organisation, contexte={"acteur": user},
                             charge={"bail": edl.bail_id, "type": edl.type})
    return _edl(user, edl_pk)


@dataclass(frozen=True)
class LigneComparaison:
    piece: str
    constat_entree: str
    constat_sortie: str
    statut: str          # « identique », « écart à examiner », « à constater », « absente à l'entrée », « absente à la sortie »
    reserves_ouvertes: int


def comparer(user, bail_pk):
    """Compare entrée et sortie, pièce par pièce (par nom). Lecture seule : signale, ne conclut pas. [] si l'un des deux manque."""
    bail = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), user).filter(pk=bail_pk).first()
    if bail is None:
        raise EtatDesLieuxRefuse("Bail introuvable.")
    edls = {e.type: e for e in EtatDesLieux.objects.filter(bail=bail)}
    if len(edls) < 2:
        return []

    def pieces(edl):
        return {p.nom.lower(): p for p in edl.pieces.prefetch_related("reserves")}

    entree, sortie = pieces(edls[EtatDesLieux.ENTREE]), pieces(edls[EtatDesLieux.SORTIE])
    lignes = []
    for cle in list(entree) + [c for c in sortie if c not in entree]:
        a, b = entree.get(cle), sortie.get(cle)
        ouvertes = sum(1 for p in (a, b) if p for r in p.reserves.all() if r.statut == ReserveEtatDesLieux.OUVERTE)
        if a is None or b is None:
            statut = "absente à l'entrée" if a is None else "absente à la sortie"
        elif not a.constat or not b.constat:
            statut = "à constater"
        else:
            statut = "identique" if a.constat == b.constat else "écart à examiner"
        lignes.append(LigneComparaison((a or b).nom, a.get_constat_display() if a else "—", b.get_constat_display() if b else "—", statut, ouvertes))
    return lignes


def csv_de_l_etat(user, edl_pk) -> bytes:
    """Export CSV (UTF-8 avec BOM, `;`), cellules protégées contre l'injection de formule. Les réserves ouvertes sont indiquées telles quelles."""
    edl = _edl(user, edl_pk)
    sortie = io.StringIO()
    ecrivain = csv.writer(sortie, delimiter=";", lineterminator="\r\n")
    ecrivain.writerow([cellule_sure(f"{edl.get_type_display()} — {edl.bail.designation}"), edl.date_constat.isoformat(), edl.get_etat_display()])
    ecrivain.writerow(["Pièce", "Constat", "Observations", "Photos", "Réserves ouvertes", "Réserves levées"])
    for piece in edl.pieces.prefetch_related("reserves", "photos"):
        reserves = list(piece.reserves.all())
        ouvertes = " | ".join(f"{r.get_auteur_role_display()} : {r.texte}" for r in reserves if r.statut == ReserveEtatDesLieux.OUVERTE)
        levees = " | ".join(f"{r.get_auteur_role_display()} : {r.texte} (levée : {r.motif_levee})" for r in reserves if r.statut == ReserveEtatDesLieux.LEVEE)
        ecrivain.writerow([cellule_sure(piece.nom), piece.get_constat_display(), cellule_sure(piece.observation), piece.photos.count(),
                           cellule_sure(ouvertes), cellule_sure(levees)])
    return b"\xef\xbb\xbf" + sortie.getvalue().encode("utf-8")


def brancher_entree(entree, user):
    """Étape « état des lieux » de l'entrée d'un locataire : prépare le BROUILLON d'entrée (rejouable). Il reste à constater et à valider par une personne."""
    debut = entree.donnees.get("date_debut")
    preparer(user, entree.bail_id, EtatDesLieux.ENTREE, datetime.date.fromisoformat(debut) if debut else timezone.localdate())
