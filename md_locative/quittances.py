"""Quittance de loyer : contenu (testable en texte) puis PDF.

Une quittance n'est délivrée que pour un mois ENTIÈREMENT réglé (un règlement partiel ne donne qu'un reçu, et sans
journal de versements il n'aurait pas de base fiable). Le détail loyer / charges est celui du moment où l'échéance a été
générée, pas celui du bail aujourd'hui. Le contenu n'a pas été validé juridiquement : chaque quittance le dit.

Tout le texte est dessiné ligne à ligne (aucun balisage interprété : un nom contenant « <b> » ou « % » reste du texte),
et les caractères que la police du PDF ne sait pas représenter sont remplacés par « ? » au lieu de faire échouer le document.
"""
import io
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

from django.utils.text import slugify
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

MENTION_JURIDIQUE = "Document généré à titre indicatif : son contenu n'a pas été validé juridiquement."
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre")
PROPRIETAIRE_ABSENT = "(propriétaire non renseigné)"
ADRESSE_ABSENTE = "(adresse non renseignée)"
DETAIL_ABSENT = "(détail loyer / charges non conservé pour cette échéance)"

LARGEUR_PAGE, HAUTEUR_PAGE = A4
MARGE = 56
LARGEUR_UTILE = LARGEUR_PAGE - 2 * MARGE
MAX_LIGNES = 400  # borne contre un contenu pathologique (des centaines de colocataires)

STYLES = {  # style -> (police, taille, interligne)
    "titre": ("Helvetica-Bold", 20, 30),
    "gras": ("Helvetica-Bold", 12, 18),
    "normal": ("Helvetica", 11, 16),
    "petit": ("Helvetica-Oblique", 9, 13),
    "espace": ("Helvetica", 11, 10),
}
CENTIEME = Decimal("0.01")
_CARACTERES_DE_CONTROLE = re.compile(r"[\x00-\x1f\x7f]+")


class QuittanceImpossibleError(Exception):
    """Le mois n'est pas entièrement réglé : aucune quittance ne peut être délivrée."""


@dataclass(frozen=True)
class Contenu:
    blocs: tuple          # suite de (style, texte)
    nom_fichier: str
    titre_document: str

    @property
    def lignes(self):
        return tuple(texte for _, texte in self.blocs)


def euros(montant):
    """650 -> « 650,00 € » ; 1250.5 -> « 1 250,50 € »."""
    valeur = Decimal(montant).quantize(CENTIEME, rounding=ROUND_HALF_EVEN)
    texte = f"{valeur:,.2f}".replace(",", " ").replace(".", ",")
    return f"{texte} €"


def nettoyer(texte):
    """Une seule ligne, sans caractère de contrôle, et uniquement des caractères que la police du PDF sait dessiner."""
    sans_controle = _CARACTERES_DE_CONTROLE.sub(" ", str(texte))
    representable = sans_controle.encode("cp1252", errors="replace").decode("cp1252")
    return re.sub(r" {2,}", " ", representable).strip()


def decouper(texte, police, taille, largeur):
    """Découpe `texte` en lignes qui tiennent dans `largeur` ; un mot trop long est coupé au caractère."""
    lignes, courante = [], ""
    for mot in texte.split(" "):
        while stringWidth(mot, police, taille) > largeur:
            if courante:
                lignes.append(courante)
                courante = ""
            coupe = len(mot)
            while coupe > 1 and stringWidth(mot[:coupe], police, taille) > largeur:
                coupe -= 1
            lignes.append(mot[:coupe])
            mot = mot[coupe:]
        essai = f"{courante} {mot}".strip() if courante else mot
        if courante and stringWidth(essai, police, taille) > largeur:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    if courante or not lignes:
        lignes.append(courante)
    return lignes


def _date(date):
    return f"{date:%d/%m/%Y}"


def contenu_quittance(echeance, aujourd_hui):
    """Le contenu de la quittance d'une échéance soldée ; `QuittanceImpossibleError` sinon."""
    if echeance.montant_regle < echeance.montant:
        raise QuittanceImpossibleError("Une quittance n'est délivrée que pour un mois entièrement réglé.")
    bail = echeance.bail
    locataires = [bail.locataire.name] if bail.locataire else []
    locataires += [coloc.name for coloc in bail.colocataires.all()]
    mois = f"{MOIS[echeance.date_echeance.month - 1]} {echeance.date_echeance.year}"
    numero = f"{bail.designation}/{echeance.numero}"
    blocs = [
        ("titre", "QUITTANCE DE LOYER"),
        ("gras", f"Quittance n° {numero}"),
        ("normal", f"Loyer du mois de {mois} (échéance du {_date(echeance.date_echeance)})"),
        ("espace", ""),
        ("normal", f"Bailleur : {bail.proprietaire.name if bail.proprietaire else PROPRIETAIRE_ABSENT}"),
        ("normal", f"Locataire(s) : {', '.join(locataires) if locataires else '(non renseigné)'}"),
        ("normal", f"Adresse du bien loué : {bail.adresse_du_bien or ADRESSE_ABSENTE}"),
        ("espace", ""),
    ]
    if echeance.loyer is not None and echeance.charges is not None:
        blocs += [("normal", f"Loyer : {euros(echeance.loyer)}"), ("normal", f"Charges : {euros(echeance.charges)}")]
    else:
        blocs.append(("petit", DETAIL_ABSENT))
    blocs.append(("gras", f"Total reçu : {euros(echeance.montant)}"))
    if echeance.date_dernier_reglement:
        blocs.append(("normal", f"Dernier règlement reçu le {_date(echeance.date_dernier_reglement)}"))
    blocs += [("espace", ""), ("normal", f"Fait le {_date(aujourd_hui)}"), ("espace", ""), ("petit", MENTION_JURIDIQUE)]
    blocs = tuple((style, nettoyer(texte)) for style, texte in blocs)
    nom = f"quittance-{slugify(bail.designation) or 'bail'}-{echeance.date_echeance:%Y-%m}.pdf"
    return Contenu(blocs=blocs, nom_fichier=nom, titre_document=nettoyer(f"Quittance de loyer {numero}"))


def pdf_quittance(contenu, comprime=True):
    """Le PDF (octets) ; `comprime=False` laisse le texte lisible dans le fichier, ce qui sert aux tests."""
    tampon = io.BytesIO()
    page = canvas.Canvas(tampon, pagesize=A4, pageCompression=1 if comprime else 0)
    page.setTitle(contenu.titre_document)
    page.setAuthor("")
    y, ecrites = HAUTEUR_PAGE - MARGE, 0
    for style, texte in contenu.blocs:
        police, taille, interligne = STYLES[style]
        for ligne in decouper(texte, police, taille, LARGEUR_UTILE):
            if ecrites >= MAX_LIGNES:
                break
            if y < MARGE:
                page.showPage()
                y = HAUTEUR_PAGE - MARGE
            page.setFont(police, taille)
            page.drawString(MARGE, y, ligne)
            y -= interligne
            ecrites += 1
    page.showPage()
    page.save()
    return tampon.getvalue()
