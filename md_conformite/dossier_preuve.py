"""Dossier de preuve d'une échéance de conformité : contenu (objet immuable, testable en texte) puis PDF.

Le dossier RASSEMBLE ce que l'outil connaît : l'échéance, la règle de la matrice appliquée (avec sa source et sa validation), les
pièces jointes (avec l'empreinte SHA-256 de leur fichier, calculée à l'édition) et l'historique d'audit. Il n'atteste JAMAIS que
l'obligation est remplie, et le dit en tête, en pied et au bas de chaque page.

Comme pour la quittance (md_locative.quittances), tout le texte est dessiné ligne à ligne : aucun balisage n'est interprété (un
intitulé « <b>x</b> » reste du texte) et les caractères que la police du PDF ne sait pas représenter deviennent « ? ».

Bornes (déclarées dans le dossier quand elles jouent, jamais en silence) : texte de la source, notes, nombre de pièces, nombre
d'événements, taille d'un fichier hachagé, nombre total de lignes du PDF.
"""
import hashlib
import io
import logging
from dataclasses import dataclass
from pathlib import Path

from django.core.exceptions import SuspiciousFileOperation
from django.utils import timezone
from django.utils.text import slugify
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from audit.models import Action, AuditEvent
from core.services import organisation_de
from md_conformite.views import OBJET_TYPE, _regle_perimee
from md_locative.quittances import decouper, nettoyer

logger = logging.getLogger(__name__)

MENTION = "Ce document ne certifie pas que l'obligation est remplie."
AVERTISSEMENT_CARACTERES = ("Attention : {nombre} caractère(s) que la police du PDF ne sait pas dessiner ont été remplacés par « ? » "
                            "dans ce document ; le texte d'origine reste dans l'application.")
PRECISION = ("Il rassemble seulement ce que l'outil connaît à la date d'édition : l'échéance saisie, la règle appliquée, "
             "les pièces jointes et l'historique.")
AUCUNE_REGLE = "Aucune règle de la matrice appliquée : échéance saisie à la main."

BLOC_LECTURE = 64 * 1024                    # un fichier se lit par blocs, jamais en entier en mémoire
MAX_OCTETS_PAR_PIECE = 64 * 1024 * 1024     # au-delà : pas d'empreinte (l'envoi est déjà limité à 10 Mo par la GED)
MAX_SOURCE_CARACTERES = 200_000
MAX_NOTES_CARACTERES = 1_500
MAX_PIECES = 200
MAX_EVENEMENTS = 200
MAX_LIGNES = 6_000                          # borne contre un contenu pathologique
LONGUEUR_DETAIL = 80
# Opérations de l'échéance, dites en mots dans l'historique (une opération inconnue est montrée telle quelle, jamais perdue).
LIBELLES_OPERATION = {
    "creee": "créée", "modifiee": "modifiée", "faite": "faite", "rouverte": "rouverte", "regle_liee": "règle liée",
    "regle_detachee": "règle détachée", "piece_ajoutee": "pièce ajoutée", "suivante_creee": "échéance suivante créée",
}

LARGEUR_PAGE, HAUTEUR_PAGE = A4
MARGE = 56
LARGEUR_UTILE = LARGEUR_PAGE - 2 * MARGE
STYLES = {  # style -> (police, taille, interligne)
    "titre": ("Helvetica-Bold", 20, 30),
    "section": ("Helvetica-Bold", 14, 24),
    "gras": ("Helvetica-Bold", 11, 16),
    "normal": ("Helvetica", 11, 16),
    "petit": ("Helvetica-Oblique", 9, 13),
    "source": ("Courier", 9, 12),
    "espace": ("Helvetica", 11, 10),
}
PIED_DE_PAGE = ("Helvetica-Oblique", 8)
INTERLIGNE_PIED = 30


@dataclass(frozen=True)
class ContenuDossier:
    blocs: tuple          # suite de (style, texte)
    nom_fichier: str
    titre_document: str

    @property
    def lignes(self):
        return tuple(texte for _, texte in self.blocs)


@dataclass(frozen=True)
class LecturePiece:
    """Résultat de la lecture du fichier d'une pièce : soit (taille, empreinte), soit un motif lisible sans aucun chemin."""
    taille: int | None = None
    empreinte: str | None = None
    motif: str | None = None


def _formater_date(date):
    return f"{date:%d/%m/%Y}"


def _lignes_de(texte):
    """Les lignes d'un texte saisi (sauts de ligne conservés) ; une ligne vide reste une ligne vide."""
    return str(texte).splitlines() or [""]


def _tronquer_aux_mots(texte, limite):
    """(texte coupé, vrai si coupé) : la coupure tombe sur une espace ou un saut de ligne quand il y en a une proche."""
    if len(texte) <= limite:
        return texte, False
    coupe = texte[:limite]
    dernier_blanc = max(coupe.rfind(" "), coupe.rfind("\n"))
    if dernier_blanc >= limite * 0.8:
        coupe = coupe[:dernier_blanc]
    return coupe.rstrip(), True


def _taille_lisible(octets):
    plusieurs = "s" if octets > 1 else ""
    return f"{octets:,}".replace(",", " ") + f" octet{plusieurs}"


def calculer_taille_et_empreinte(fichier):
    """Taille et SHA-256 du fichier d'une pièce, lus par blocs dans le stockage privé.

    Ne lève jamais pour un problème de fichier : introuvable, illisible ou trop gros donnent un motif, sans chemin ni message du
    système (la cause reste dans les journaux, où un fichier manquant se diagnostique).
    """
    try:
        flux = fichier.open("rb")
    except (FileNotFoundError, ValueError) as erreur:  # ValueError : aucune fichier associé à la pièce
        logger.warning("dossier de preuve : fichier d'une pièce introuvable (%s)", type(erreur).__name__)
        return LecturePiece(motif="Fichier introuvable : taille et empreinte non calculées.")
    except (OSError, SuspiciousFileOperation) as erreur:
        logger.warning("dossier de preuve : fichier d'une pièce illisible (%s)", erreur)
        return LecturePiece(motif="Fichier illisible : taille et empreinte non calculées.")
    empreinte, taille = hashlib.sha256(), 0
    try:
        while bloc := flux.read(BLOC_LECTURE):
            taille += len(bloc)
            if taille > MAX_OCTETS_PAR_PIECE:
                return LecturePiece(motif="Fichier trop volumineux pour calculer l'empreinte.")
            empreinte.update(bloc)
    except (OSError, ValueError) as erreur:
        logger.warning("dossier de preuve : lecture d'un fichier interrompue (%s)", erreur)
        return LecturePiece(motif="Fichier illisible : taille et empreinte non calculées.")
    finally:
        flux.close()
    return LecturePiece(taille=taille, empreinte=empreinte.hexdigest())


def _blocs_echeance(echeance, aujourd_hui):
    realisation = f" le {_formater_date(echeance.date_realisation)}" if echeance.date_realisation else ""
    blocs = [("section", "1. L'échéance"), ("gras", echeance.intitule),
             ("normal", f"Échéance : {_formater_date(echeance.date_echeance)}"),
             ("normal", f"Statut : {echeance.statut_affiche(aujourd_hui)}{realisation}")]
    if echeance.notes:
        notes, coupees = _tronquer_aux_mots(echeance.notes, MAX_NOTES_CARACTERES)
        blocs.append(("normal", "Notes :"))
        blocs += [("normal", ligne) for ligne in _lignes_de(notes)]
        if coupees:
            blocs.append(("petit", f"[… notes tronquées : {MAX_NOTES_CARACTERES} caractères affichés sur {len(echeance.notes)}]"))
    return blocs


def _blocs_regle(echeance, aujourd_hui):
    blocs = [("espace", ""), ("section", "2. La règle appliquée")]
    regle = echeance.regle
    if regle is None:
        return blocs + [("normal", AUCUNE_REGLE)]
    if _regle_perimee(regle, aujourd_hui):
        if regle.statut != regle.VALIDEE:
            alerte = "ATTENTION : cette règle a été retirée ; l'échéance n'est plus couverte par une règle en vigueur."
        else:
            alerte = (f"ATTENTION : cette règle n'est plus en vigueur depuis le {_formater_date(regle.valide_au)} ; "
                      "l'échéance n'est plus couverte par une règle en vigueur.")
        blocs.append(("gras", alerte))
    vigueur = f"du {_formater_date(regle.valide_du)}" if regle.valide_du else "(début non renseigné)"
    vigueur += f" au {_formater_date(regle.valide_au)} inclus" if regle.valide_au else ", sans date de fin connue"
    blocs += [
        ("gras", f"{regle.code}, version {regle.version}"),
        ("normal", f"Profil : {regle.profil}"),
        ("normal", f"Obligation : {regle.intitule}"),
        ("normal", f"Périodicité : tous les {regle.periodicite_mois} mois"),
        ("normal", f"Point de départ du calcul (dernière réalisation) : "
                   f"{_formater_date(echeance.point_de_depart) if echeance.point_de_depart else 'non renseigné'}"),
        ("normal", f"En vigueur : {vigueur}"),
        ("normal", f"Source consultée le : {_formater_date(regle.date_consultation) if regle.date_consultation else 'non renseigné'}"),
        ("normal", f"Validée le : {_formater_date(regle.date_validation) if regle.date_validation else 'non renseigné'}"
                   f" (référence : {regle.reference_validation or 'non renseignée'})"),
        ("gras", "Source (texte intégral) :"),
    ]
    source = regle.source or ""
    if not source.strip():
        return blocs + [("petit", "(source non renseignée)")]
    affichee = source[:MAX_SOURCE_CARACTERES]
    blocs += [("source", ligne) for ligne in _lignes_de(affichee)]
    if len(source) > MAX_SOURCE_CARACTERES:
        blocs.append(("petit", f"[Source tronquée : {MAX_SOURCE_CARACTERES} caractères affichés sur {len(source)}]"))
    return blocs


def _blocs_pieces(echeance):
    blocs = [("espace", ""), ("section", "3. Les pièces jointes")]
    pieces = list(echeance.pieces.order_by("id")[:MAX_PIECES + 1])
    if not pieces:
        return blocs + [("normal", "Aucune pièce jointe.")]
    for numero, piece in enumerate(pieces[:MAX_PIECES], start=1):
        extension = Path(piece.fichier.name or "").suffix.lower() or "(sans extension)"
        lecture = calculer_taille_et_empreinte(piece.fichier)
        if numero > 1:
            blocs.append(("espace", ""))
        blocs += [("gras", f"{numero}. {piece.name}"), ("normal", f"Type de fichier : {extension}")]
        if lecture.motif:
            blocs.append(("normal", lecture.motif))
        else:
            blocs += [("normal", f"Taille : {_taille_lisible(lecture.taille)}"),
                      ("normal", "Empreinte SHA-256 (calculée à l'édition de ce dossier) :"),
                      ("source", lecture.empreinte)]
    if len(pieces) > MAX_PIECES:
        reste = echeance.pieces.count() - MAX_PIECES
        blocs.append(("petit", f"[{reste} pièces non listées : limite de {MAX_PIECES} pièces par dossier]"))
    return blocs


def _details_lisibles(details):
    """« cle=valeur » pour chaque détail scalaire ; jamais un texte de source, et chaque valeur est bornée."""
    if not isinstance(details, dict):
        return ""
    morceaux = []
    for cle in sorted(details, key=lambda c: (c != "operation", str(c))):
        valeur = details[cle]
        if "source" in str(cle).lower() or isinstance(valeur, (dict, list)):
            continue
        morceaux.append(f"{cle}={str(valeur)[:LONGUEUR_DETAIL]}")
    return ", ".join(morceaux)


def _blocs_historique(echeance):
    blocs = [("espace", ""), ("section", "4. L'historique d'audit")]
    recents = list(AuditEvent.objects.filter(objet_type=OBJET_TYPE, objet_id=str(echeance.pk)).order_by("-id")[:MAX_EVENEMENTS + 1])
    if not recents:
        return blocs + [("normal", "Aucun événement d'audit enregistré pour cette échéance.")]
    affiches = recents[:MAX_EVENEMENTS]
    if len(recents) > MAX_EVENEMENTS:
        anciens = AuditEvent.objects.filter(objet_type=OBJET_TYPE, objet_id=str(echeance.pk), id__lt=affiches[-1].id).count()
        blocs.append(("petit", f"[{anciens} événements plus anciens non listés : limite de {MAX_EVENEMENTS} événements]"))
    for evenement in reversed(affiches):
        quand = timezone.localtime(evenement.horodatage).strftime("%d/%m/%Y %H:%M")
        acteur = f"compte n° {evenement.acteur_id}" if evenement.acteur_id is not None else "compte inconnu"
        details = evenement.details if isinstance(evenement.details, dict) else {}
        operation = details.get("operation") if evenement.action == Action.ECHEANCE_CONFORMITE else None
        if operation:
            libelle = LIBELLES_OPERATION.get(str(operation), str(operation))
            details = {cle: valeur for cle, valeur in details.items() if cle != "operation"}
        else:
            libelle = evenement.get_action_display()
        ligne = f"{quand} | {libelle} | {acteur}"
        if evenement.resultat != "succes":
            ligne += f" | résultat : {evenement.resultat}"
        detail = _details_lisibles(details)
        blocs.append(("normal", ligne + (f" | {detail}" if detail else "")))
    return blocs


def _compter_caracteres_non_dessinables(texte):
    """Nombre de caractères que `nettoyer` remplacera par « ? » (hors « ? » écrit tel quel et hors caractères de contrôle)."""
    return sum(1 for c in str(texte) if c != "?" and c.encode("cp1252", errors="replace") == b"?")


def _avec_avertissement(blocs):
    """Ajoute, en tête et en pied, l'avertissement qui dit combien de caractères le PDF n'a pas pu reproduire (rien s'il n'y en a pas)."""
    nombre = sum(_compter_caracteres_non_dessinables(texte) for _, texte in blocs)
    if not nombre:
        return blocs
    avertissement = ("gras", AVERTISSEMENT_CARACTERES.format(nombre=nombre))
    tete = next(i for i, (_, texte) in enumerate(blocs) if texte == PRECISION) + 1
    return [*blocs[:tete], avertissement, *blocs[tete:], avertissement]


def construire_contenu(echeance, aujourd_hui):
    """Le contenu du dossier d'une échéance (les lectures en base et dans le stockage privé se font ici)."""
    organisation = organisation_de(echeance.user)
    blocs = [
        ("titre", "DOSSIER DE PREUVE"),
        ("gras", "Échéance de conformité"),
        ("normal", f"Agence : {organisation.nom if organisation else '(agence non renseignée)'}"),
        ("normal", f"Édité le {_formater_date(aujourd_hui)}"),
        ("gras", MENTION),
        ("petit", PRECISION),
        ("espace", ""),
        *_blocs_echeance(echeance, aujourd_hui),
        *_blocs_regle(echeance, aujourd_hui),
        *_blocs_pieces(echeance),
        *_blocs_historique(echeance),
        ("espace", ""),
        ("gras", MENTION),
        ("petit", PRECISION),
    ]
    blocs = tuple((style, nettoyer(texte)) for style, texte in _avec_avertissement(blocs))
    nom = f"dossier-preuve-{slugify(echeance.intitule)[:60].strip('-') or 'echeance'}-{echeance.date_echeance:%Y-%m-%d}.pdf"
    return ContenuDossier(blocs=blocs, nom_fichier=nom, titre_document=nettoyer(f"Dossier de preuve : {echeance.intitule}"))


def _mettre_en_pages(contenu):
    """Découpe le contenu en pages de lignes (style, texte, ordonnée) ; coupe et le dit au-delà de MAX_LIGNES."""
    pages, page, y, ecrites = [], [], HAUTEUR_PAGE - MARGE, 0
    for style, texte in contenu.blocs:
        police, taille, interligne = STYLES[style]
        for ligne in decouper(texte, police, taille, LARGEUR_UTILE):
            if ecrites >= MAX_LIGNES:
                page.append(("gras", "[Dossier tronqué : la suite n'est pas reproduite (limite de longueur).]", y))
                return [*pages, page]
            if y < MARGE:
                pages.append(page)
                page, y = [], HAUTEUR_PAGE - MARGE
            page.append((style, ligne, y))
            y -= interligne
            ecrites += 1
    return [*pages, page]


def rendre_pdf(contenu, comprime=True):
    """Le PDF (octets) ; `comprime=False` laisse le texte lisible dans le fichier, ce qui sert aux tests."""
    pages = _mettre_en_pages(contenu)
    tampon = io.BytesIO()
    toile = canvas.Canvas(tampon, pagesize=A4, pageCompression=1 if comprime else 0)
    toile.setTitle(contenu.titre_document)
    toile.setAuthor("")
    for numero, lignes in enumerate(pages, start=1):
        for style, texte, y in lignes:
            police, taille, _ = STYLES[style]
            toile.setFont(police, taille)
            toile.drawString(MARGE, y, texte)
        toile.setFont(*PIED_DE_PAGE)
        toile.drawString(MARGE, INTERLIGNE_PIED, f"Page {numero} / {len(pages)} | {MENTION}")
        toile.showPage()
    toile.save()
    return tampon.getvalue()
