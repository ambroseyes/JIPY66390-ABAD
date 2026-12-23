"""Lecture assistée d'un bail déposé (INV-05, ADR-0016) : des valeurs PROPOSÉES avec page et extrait source, jamais appliquées sans confirmation explicite.

Ce que le code fait réellement :
- contrôle du fichier (extension, signature des octets, taille, vide) et empreinte SHA-256 (un même fichier n'est déposé qu'une fois par bail) ;
- lecture de la COUCHE TEXTE d'un PDF (flux Flate/ASCII85, bibliothèque standard seulement) : un PDF nativement numérique est lu sans moteur externe ;
- reconnaissance de caractères (OCR) d'une IMAGE seulement si `pytesseract` et le programme `tesseract` sont présents. Sinon la lecture est déclarée INDISPONIBLE
  (statut « moteur absent ») et la personne saisit les valeurs elle-même : rien n'est simulé. Un PDF scanné sans couche texte relève du même cas (il faudrait en plus
  un outil de rasterisation, non installé) ;
- extraction de cinq champs par motifs précis ; plusieurs valeurs différentes pour un champ, ou un recoupement suspect : « incertain » ; aucune valeur : « à saisir ».

Rien n'écrit le bail avant `confirmer` : seule la confirmation d'une personne autorisée (valeur relue ou corrigée) met à jour le champ du bail, en gardant la valeur précédente.
"""
import base64
import hashlib
import io
import re
import shutil
import unicodedata
import zlib
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone

from abonnements.services import AbonnementRefuseError, verifier_stockage
from core import antivirus
from core.autorisation import peut
from core.services import organisation_de
from core.catalogue import DONNEES_ECRIRE
from core.controle_contenu import controler_contenu, controler_nom
from core.machine import PermissionRefusee
from core.scope import fiches_de_l_agence
from md_locative.models import ChampBailExtrait, DepotBail, FICHE_CONTRAT_BAIL_locat

EXTENSIONS = {"pdf": "pdf", "png": "png", "jpg": "jpg", "jpeg": "jpg"}
PAGES_MAX = 50
FLUX_MAX = 400
DECOMPRESSE_MAX = 5 * 1024 * 1024
EXTRAIT_MAX = 240
CENTIMES = Decimal("0.01")
MOTEUR_TEXTE_PDF = "couche texte du PDF (sans OCR)"
CHAMPS = ("date_debut", "date_fin", "loyer_mensuel", "charges_mensuelles", "depot_garantie")
LIBELLES = {"date_debut": "Date de début", "date_fin": "Date de fin", "loyer_mensuel": "Loyer mensuel (€)",
            "charges_mensuelles": "Charges mensuelles (€)", "depot_garantie": "Dépôt de garantie (€)"}
CHAMPS_DATE = {"date_debut", "date_fin"}
MESSAGE_MOTEUR_ABSENT = ("Aucun moteur de reconnaissance de caractères n'est installé et ce fichier n'a pas de couche texte : la lecture automatique est "
                         "indisponible. Saisissez les valeurs à la main depuis le document ; elles seront confirmées comme les autres.")


class DepotRefuse(Exception):
    """Le message est montrable tel quel à l'utilisateur."""


@dataclass(frozen=True)
class Proposition:
    valeur: str
    page: int
    extrait: str
    confiance: str


# ------------------------------------------------------------------------------------------------------------------ contrôle du fichier
def controler_fichier(nom, octets):
    """Le format normalisé (`pdf`, `png`, `jpg`) ; `DepotRefuse` si l'extension, la signature ou la taille ne conviennent pas."""
    try:
        controler_nom(nom)
    except ValidationError as refus:
        raise DepotRefuse(refus.messages[0]) from None
    extension = Path(nom or "").suffix.lower().lstrip(".")
    format_ = EXTENSIONS.get(extension)
    if format_ is None:
        raise DepotRefuse("Format refusé : déposez un PDF, ou un scan en PNG ou JPEG.")
    if not octets:
        raise DepotRefuse("Le fichier est vide.")
    if len(octets) > settings.GED_TAILLE_MAX_OCTETS:
        raise DepotRefuse(f"Le fichier dépasse la taille maximale de {settings.GED_TAILLE_MAX_OCTETS // (1024 * 1024)} Mo.")
    try:
        controler_contenu(io.BytesIO(octets), format_)
    except ValidationError as refus:
        raise DepotRefuse(refus.messages[0]) from None
    return format_


def moteur_ocr_disponible():
    """Vrai seulement si l'OCR d'images est réellement utilisable (module Python ET programme installés)."""
    try:
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


# ------------------------------------------------------------------------------------------------------------------ couche texte d'un PDF
_FLUX = re.compile(rb"<<(?P<dico>(?:(?!stream).){0,600}?)>>\s*stream\r?\n(?P<donnees>.*?)\r?\n?endstream", re.S)
_FILTRES = re.compile(rb"/Filter\s*(\[[^\]]*\]|/\w+)")
_TEXTE = re.compile(rb"\[(?P<tableau>(?:\((?:\\.|[^\\()])*\)|[^\]\(])*)\]\s*TJ|(?P<simple>\((?:\\.|[^\\()])*\))\s*(?:Tj|'|\")|(?P<saut>\bT\*|\bTd\b|\bTD\b|\bET\b)", re.S)
_CHAINE = re.compile(rb"\((?:\\.|[^\\()])*\)", re.S)
_ECHAPPES = {ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("b"): b"\b", ord("f"): b"\f"}


def _decoder_flux(dico, donnees):
    filtres = _FILTRES.search(dico)
    noms = re.findall(rb"/(\w+)", filtres.group(1)) if filtres else []
    for nom in noms:
        if nom in (b"ASCII85Decode", b"A85"):
            donnees = base64.a85decode(donnees.strip(), adobe=True)
        elif nom in (b"FlateDecode", b"Fl"):
            decompresseur = zlib.decompressobj()
            donnees = decompresseur.decompress(donnees, DECOMPRESSE_MAX)
            if decompresseur.unconsumed_tail:
                raise ValueError("flux trop volumineux")
        else:
            raise ValueError("filtre non pris en charge")
    return donnees


def _chaine_pdf(brut):
    interieur, sortie, i = brut[1:-1], bytearray(), 0
    while i < len(interieur):
        octet = interieur[i]
        if octet != 0x5C:
            sortie.append(octet)
            i += 1
            continue
        i += 1
        if i >= len(interieur):
            break
        suivant = interieur[i]
        if 0x30 <= suivant <= 0x37:
            chiffres = interieur[i:i + 3]
            octal = re.match(rb"[0-7]{1,3}", chiffres).group(0)
            sortie.append(int(octal, 8) & 0xFF)
            i += len(octal)
        else:
            sortie += _ECHAPPES.get(suivant, bytes([suivant]))
            i += 1
    return bytes(sortie).decode("cp1252", errors="replace")


def _texte_du_flux(contenu):
    lignes, courante = [], []
    for correspondance in _TEXTE.finditer(contenu):
        if correspondance.group("saut"):
            if courante:
                lignes.append("".join(courante))
                courante = []
        elif correspondance.group("simple"):
            courante.append(_chaine_pdf(correspondance.group("simple")))
        else:
            for morceau in re.finditer(rb"\((?:\\.|[^\\()])*\)|-?\d+(?:\.\d+)?", correspondance.group("tableau")):
                valeur = morceau.group(0)
                if valeur.startswith(b"("):
                    courante.append(_chaine_pdf(valeur))
                elif float(valeur) < -200:
                    courante.append(" ")
    if courante:
        lignes.append("".join(courante))
    return "\n".join(ligne.strip() for ligne in lignes if ligne.strip())


def pages_du_pdf(octets):
    """[(numéro, texte)] des flux de contenu portant du texte, dans l'ordre du fichier (un flux = une page). Vide si le PDF n'a pas de couche texte."""
    pages = []
    for index, flux in enumerate(_FLUX.finditer(octets)):
        if index >= FLUX_MAX or len(pages) >= PAGES_MAX:
            break
        try:
            contenu = _decoder_flux(flux.group("dico"), flux.group("donnees"))
        except (ValueError, zlib.error):
            continue
        if b"BT" not in contenu or b"ET" not in contenu:
            continue
        texte = _texte_du_flux(contenu)
        if texte:
            pages.append((len(pages) + 1, texte))
    return pages


def pages_de_l_image(octets):
    """[(1, texte)] lu par Tesseract ; à n'appeler que si `moteur_ocr_disponible()`."""
    import io

    import pytesseract
    from PIL import Image
    with Image.open(io.BytesIO(octets)) as image:
        return [(1, pytesseract.image_to_string(image, lang="fra"))]


# ------------------------------------------------------------------------------------------------------------------ extraction des champs
_MOIS = "janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre"
_NUMERO_DES_MOIS = {nom: i + 1 for i, nom in enumerate(_MOIS.split("|"))}
_DATE = rf"(\d{{1,2}}\s*[/.\-]\s*\d{{1,2}}\s*[/.\-]\s*\d{{4}}|\d{{1,2}}(?:er)?\s+(?:{_MOIS})\s+\d{{4}})"
_MONTANT = r"(\d{1,3}(?:[ \u00a0.]\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:€|eur\b|euros?\b)"
MOTIFS = {
    "date_debut": rf"(?:prend effet|a compter du|date de debut|date d'effet|debut du bail|commence le|a partir du)[^0-9]{{0,40}}{_DATE}",
    "date_fin": rf"(?:se termine|prend fin|date de fin|jusqu'au|echeance du bail|expire le|fin du bail)[^0-9]{{0,40}}{_DATE}",
    "loyer_mensuel": rf"loyer(?: mensuel| hors charges)?[^0-9]{{0,40}}{_MONTANT}",
    "charges_mensuelles": rf"(?:provisions? (?:pour|sur) charges|(?<!hors )charges(?: mensuelles)?)[^0-9]{{0,40}}{_MONTANT}",
    "depot_garantie": rf"depot de garantie[^0-9]{{0,40}}{_MONTANT}",
}


def _sans_accents(texte):
    """Même longueur que `texte` : minuscules sans accents, pour que les positions restent celles du texte d'origine."""
    sortie = []
    for caractere in texte:
        base = "".join(c for c in unicodedata.normalize("NFKD", caractere) if not unicodedata.combining(c)).lower()
        sortie.append(base if len(base) == 1 else caractere.lower()[:1] or " ")
    return "".join(sortie)


def normaliser_date(texte):
    """ISO `AAAA-MM-JJ`, ou `None` si le texte n'est pas une date réelle."""
    brut = _sans_accents(texte).strip()
    try:
        iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", brut)      # la valeur proposée est déjà stockée en ISO
        if iso:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))).isoformat()
        numerique = re.fullmatch(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4})", brut)
        if numerique:
            jour, mois, annee = (int(v) for v in numerique.groups())
        else:
            litterale = re.fullmatch(rf"(\d{{1,2}})(?:er)?\s+({_MOIS})\s+(\d{{4}})", brut)
            if not litterale:
                return None
            jour, mois, annee = int(litterale.group(1)), _NUMERO_DES_MOIS[litterale.group(2)], int(litterale.group(3))
        return date(annee, mois, jour).isoformat()
    except ValueError:
        return None


def normaliser_montant(texte):
    """Montant décimal à deux décimales sous forme `1250.00`, ou `None`."""
    brut = re.sub(r"[ \u00a0]", "", str(texte).strip())
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", brut):
        brut = brut.replace(".", "")
    brut = brut.replace(",", ".")
    try:
        valeur = Decimal(brut)
    except InvalidOperation:
        return None
    if not valeur.is_finite() or valeur < 0 or valeur.as_tuple().exponent < -2 or valeur >= Decimal("100000000"):
        return None
    return f"{valeur.quantize(CENTIMES)}"


def _normaliser(champ, texte):
    return normaliser_date(texte) if champ in CHAMPS_DATE else normaliser_montant(texte)


def extraire_champs(pages):
    """{champ: Proposition} pour chaque champ trouvé ; un champ absent n'y figure pas. Plusieurs valeurs distinctes : « incertain »."""
    trouves = {champ: [] for champ in CHAMPS}
    for numero, texte in pages:
        compact = re.sub(r"[ \t\r\n\u00a0]+", " ", texte)
        pliee = _sans_accents(compact)
        for champ, motif in MOTIFS.items():
            for correspondance in re.finditer(motif, pliee):
                valeur = _normaliser(champ, correspondance.group(1))
                if valeur is None:
                    continue
                debut = max(correspondance.start() - 20, 0)
                trouves[champ].append((valeur, numero, compact[debut:correspondance.end() + 20].strip()[:EXTRAIT_MAX]))
    propositions = {}
    for champ, lignes in trouves.items():
        if not lignes:
            continue
        valeur, page, extrait = lignes[0]
        distinctes = {ligne[0] for ligne in lignes}
        propositions[champ] = Proposition(valeur, page, extrait, ChampBailExtrait.SURE if len(distinctes) == 1 else ChampBailExtrait.INCERTAIN)
    loyer, charges = propositions.get("loyer_mensuel"), propositions.get("charges_mensuelles")
    if loyer and charges and loyer.valeur == charges.valeur:      # recoupement suspect : un même chiffre pour le loyer et les charges
        for champ in ("loyer_mensuel", "charges_mensuelles"):
            ancien = propositions[champ]
            propositions[champ] = Proposition(ancien.valeur, ancien.page, ancien.extrait, ChampBailExtrait.INCERTAIN)
    debut, fin = propositions.get("date_debut"), propositions.get("date_fin")
    if debut and fin and fin.valeur < debut.valeur:
        propositions["date_fin"] = Proposition(fin.valeur, fin.page, fin.extrait, ChampBailExtrait.INCERTAIN)
    return propositions


# ------------------------------------------------------------------------------------------------------------------ dépôt et confirmation
def _exiger_ecriture(user):
    if not peut(user, DONNEES_ECRIRE):
        raise PermissionRefusee("Vous n'avez pas le droit de déposer ou de confirmer un bail.")


def _lire(octets, format_):
    """(pages, moteur, statut, message)."""
    if format_ == "pdf":
        pages = pages_du_pdf(octets)
        if pages:
            return pages, MOTEUR_TEXTE_PDF, DepotBail.ANALYSE, ""
    elif moteur_ocr_disponible():
        try:
            pages = pages_de_l_image(octets)
        except Exception as erreur:      # moteur tiers : toute panne se résume à « lecture impossible », détail non exposé
            return [], "tesseract", DepotBail.ECHEC, f"La lecture a échoué ({type(erreur).__name__}) : saisissez les valeurs à la main."
        if any(texte.strip() for _, texte in pages):
            return pages, "tesseract", DepotBail.ANALYSE, ""
    return [], "", DepotBail.MOTEUR_ABSENT, MESSAGE_MOTEUR_ABSENT


def deposer(user, bail_pk, nom, octets) -> tuple:
    """(dépôt, créé) : stocke le fichier en privé, le lit si c'est possible et crée une ligne PROPOSÉE par champ. Le bail n'est pas modifié."""
    _exiger_ecriture(user)
    try:
        bail = fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), user).get(pk=bail_pk)
    except FICHE_CONTRAT_BAIL_locat.DoesNotExist:
        raise DepotRefuse("Bail introuvable.") from None
    format_ = controler_fichier(nom, octets)
    empreinte = hashlib.sha256(octets).hexdigest()
    existant = DepotBail.objects.filter(bail=bail, empreinte=empreinte).first()
    if existant is not None:
        return existant, False
    try:
        verifier_stockage(organisation_de(user), len(octets))
    except AbonnementRefuseError as refus:
        raise DepotRefuse(str(refus)) from None
    try:
        statut_controle = antivirus.statut_du_flux(io.BytesIO(octets))
    except ValidationError as refus:
        raise DepotRefuse(refus.messages[0]) from None
    pages, moteur, statut, message = _lire(octets, format_)
    propositions = extraire_champs(pages)
    try:
        with transaction.atomic():
            depot = DepotBail(user=user, bail=bail, nom_original=Path(nom).name[:200], format=format_, taille=len(octets), empreinte=empreinte,
                              statut=statut, statut_controle=statut_controle, moteur=moteur, message=message, nombre_pages=len(pages))
            depot.fichier.save(f"bail.{format_}", ContentFile(octets), save=False)
            depot.save()
            for champ in CHAMPS:
                proposition = propositions.get(champ)
                ChampBailExtrait.objects.create(
                    depot=depot, champ=champ, valeur_proposee=proposition.valeur if proposition else "", page=proposition.page if proposition else None,
                    extrait=proposition.extrait if proposition else "", confiance=proposition.confiance if proposition else ChampBailExtrait.ABSENT)
    except IntegrityError:        # deux dépôts simultanés du même fichier : la contrainte de la base garde le premier
        return DepotBail.objects.get(bail=bail, empreinte=empreinte), False
    return depot, True


def _champ_de_l_agence(user, champ_pk):
    try:
        return (ChampBailExtrait.objects.select_related("depot__bail")
                .filter(depot__in=fiches_de_l_agence(DepotBail.objects.all(), user)).get(pk=champ_pk))
    except ChampBailExtrait.DoesNotExist:
        raise DepotRefuse("Champ introuvable.") from None


def _valeur_du_bail(bail, champ):
    valeur = getattr(bail, champ)
    return "" if valeur is None else (valeur.isoformat() if champ in CHAMPS_DATE else f"{valeur:.2f}")


def confirmer(user, champ_pk, valeur=None):
    """Confirme un champ : `valeur` (texte relu ou corrigé) ou, à défaut, la valeur proposée. Seule cette étape écrit le bail, et garde l'ancienne valeur."""
    _exiger_ecriture(user)
    champ = _champ_de_l_agence(user, champ_pk)
    saisie = (valeur if valeur is not None else champ.valeur_proposee).strip()
    if not saisie:
        raise DepotRefuse("Aucune valeur à confirmer : saisissez-la d'après le document.")
    normalisee = _normaliser(champ.champ, saisie)
    if normalisee is None:
        raise DepotRefuse("Date invalide (JJ/MM/AAAA)." if champ.champ in CHAMPS_DATE else "Montant invalide : un nombre positif à deux décimales au plus.")
    with transaction.atomic():
        verrouille = ChampBailExtrait.objects.select_for_update(of=("self",)).get(pk=champ.pk)
        bail = FICHE_CONTRAT_BAIL_locat.objects.select_for_update().get(pk=champ.depot.bail_id)
        if verrouille.statut == ChampBailExtrait.CONFIRME:
            raise DepotRefuse("Ce champ est déjà confirmé.")
        avant = _valeur_du_bail(bail, champ.champ)
        nouvelle = date.fromisoformat(normalisee) if champ.champ in CHAMPS_DATE else Decimal(normalisee)
        debut = nouvelle if champ.champ == "date_debut" else bail.date_debut
        fin = nouvelle if champ.champ == "date_fin" else bail.date_fin
        if debut is not None and fin is not None and fin < debut:
            raise DepotRefuse("La date de fin ne peut pas précéder la date de début : rien n'a été modifié.")
        setattr(bail, champ.champ, nouvelle)
        bail.save(update_fields=[champ.champ])
        verrouille.statut, verrouille.valeur_confirmee, verrouille.valeur_precedente = ChampBailExtrait.CONFIRME, normalisee, avant
        verrouille.confirme_par, verrouille.confirme_le = user, timezone.now()
        verrouille.save(update_fields=["statut", "valeur_confirmee", "valeur_precedente", "confirme_par", "confirme_le"])
    return verrouille


def rejeter(user, champ_pk):
    """Écarte une valeur proposée : le bail reste inchangé."""
    _exiger_ecriture(user)
    champ = _champ_de_l_agence(user, champ_pk)
    if champ.statut == ChampBailExtrait.CONFIRME:
        raise DepotRefuse("Ce champ est déjà confirmé : il ne se rejette plus.")
    champ.statut = ChampBailExtrait.REJETE
    champ.save(update_fields=["statut"])
    return champ
