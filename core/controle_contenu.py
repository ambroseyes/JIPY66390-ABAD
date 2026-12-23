"""Contrôle du CONTENU d'un fichier envoyé (SEC-11) : les premiers octets doivent correspondre à l'extension annoncée.

Sans dépendance : signatures écrites ici. Lecture bornée (`OCTETS_LUS`), jamais le fichier entier en mémoire ; le curseur est remis à 0.
Les formats Office/ODF sont des archives zip : seul le répertoire central est lu (entrées et `mimetype`), rien n'est décompressé.
Hors périmètre : analyse antivirale (aucun moteur disponible ; voir `core/antivirus.py`).

SEC-12 : en plus de la signature, refus (fail secure) des images dont la taille déclarée dépasse `PIXELS_MAX` ou qui ne s'ouvrent pas, des archives
dont la taille décompressée DÉCLARÉE ou le taux de compression sont excessifs ou qui ont des entrées chiffrées, des macros Office/ODF, des PDF avec
JavaScript, lancement, fichiers incorporés, actions automatiques ou chiffrement (impossibles à analyser). Aucune archive n'est décompressée ici.
"""
import codecs
import re
import zipfile

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

MESSAGE_CONTENU = "Le contenu du fichier ne correspond pas à son extension."
MESSAGE_VIDE = "Le fichier est vide."
OCTETS_LUS = 8192
ENTREES_ZIP_MAX = 5000
TAILLE_MIMETYPE_MAX = 100
PIXELS_MAX = 40_000_000                    # ~ 6300 x 6300 : un scan A4 à 600 ppp en fait 35 millions
ZIP_DECOMPRESSE_MAX = 100 * 1024 * 1024    # somme des tailles DÉCLARÉES après décompression
ZIP_TAUX_MAX = 200                         # taille déclarée / taille compressée, au-delà d'1 Mo décompressé
ZIP_TAUX_SEUIL = 1024 * 1024
SCAN_ACTIF_MAX = 32 * 1024 * 1024          # octets lus pour chercher un contenu actif (les envois sont limités à 10 Mo)
Image.MAX_IMAGE_PIXELS = PIXELS_MAX         # Pillow refuse (DecompressionBombError) au-delà du double ; nous refusons dès PIXELS_MAX
MACROS_FICHIERS = ("vbaproject.bin", "vbadata.xml")
MACROS_OOXML_DOSSIERS = ("activex/", "macrosheets/")
MACROS_ODF = ("basic/", "scripts/", "macros/")
MARQUEURS_PDF_ACTIFS = (b"/javascript", b"/js", b"/launch", b"/embeddedfile", b"/richmedia", b"/aa", b"/encrypt", b"/submitform", b"/importdata")
MARQUEURS_OLE_MACRO = (b"_VBA_PROJECT", b"VBA/", "VBA".encode("utf-16-le"), "Macros".encode("utf-16-le"))
CARACTERES_NOM_INTERDITS = frozenset(range(0, 32)) | {127, ord("\\")}
MESSAGE_NOM = "Le nom du fichier contient des caractères non autorisés."

SIGNATURES = {
    "pdf": (b"%PDF-",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    "xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}
OOXML = {"docx": "word/", "xlsx": "xl/"}
ODF = {"odt": b"application/vnd.oasis.opendocument.text", "ods": b"application/vnd.oasis.opendocument.spreadsheet"}
TEXTE = ("txt", "csv")
CONTROLES_TEXTE_INTERDITS = frozenset(range(0, 32)) - {9, 10, 12, 13}


def _refus():
    return ValidationError(MESSAGE_CONTENU)


def _entete(flux):
    """Les `OCTETS_LUS` premiers octets ; le curseur est restitué à 0 quoi qu'il arrive."""
    try:
        flux.seek(0)
        return flux.read(OCTETS_LUS)
    finally:
        flux.seek(0)


def _est_texte(entete):
    if any(octet in CONTROLES_TEXTE_INTERDITS for octet in entete):
        return False
    try:
        codecs.getincrementaldecoder("utf-8")().decode(entete, final=False)
        return True
    except UnicodeDecodeError:
        pass
    try:
        entete.decode("cp1252")
        return True
    except UnicodeDecodeError:
        return False


def _zip_valide(flux, controle):
    try:
        flux.seek(0)
        with zipfile.ZipFile(flux) as archive:
            infos = archive.infolist()
            if not infos or len(infos) > ENTREES_ZIP_MAX:
                return False
            noms = [info.filename for info in infos]
            if any(nom.startswith(("/", "\\")) or ".." in nom.split("/") for nom in noms):
                return False
            if not _archive_raisonnable(infos) or _macro_presente(noms):
                return False
            return controle(archive, noms)
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        return False
    finally:
        flux.seek(0)


def _archive_raisonnable(infos):
    """Taille décompressée totale et taux de compression bornés (déclarés par le répertoire central) ; une entrée chiffrée ne peut pas être analysée."""
    total = 0
    for info in infos:
        if info.flag_bits & 0x1:
            return False
        total += info.file_size
        if total > ZIP_DECOMPRESSE_MAX:
            return False
        if info.file_size > ZIP_TAUX_SEUIL and info.file_size > ZIP_TAUX_MAX * max(info.compress_size, 1):
            return False
    return True


def _macro_presente(noms):
    """Projet VBA ou ActiveX (OOXML), feuilles de macros Excel 4, Basic/Scripts/Macros (ODF) : un document sans macro n'en contient pas."""
    for nom in (n.lower() for n in noms):
        if nom.endswith(MACROS_FICHIERS) or nom.startswith(MACROS_ODF) or any(f"/{partie}" in f"/{nom}" for partie in MACROS_OOXML_DOSSIERS):
            return True
    return False


def _ooxml_conforme(prefixe):
    def controle(_archive, noms):
        return "[Content_Types].xml" in noms and any(nom.startswith(prefixe) for nom in noms)
    return controle


def _odf_conforme(mimetype):
    def controle(archive, noms):
        if not noms or noms[0] != "mimetype":
            return False
        with archive.open("mimetype") as entree:
            return entree.read(TAILLE_MIMETYPE_MAX + 1).strip() == mimetype
    return controle


def _image_raisonnable(flux):
    """L'image s'ouvre (en-tête seulement, aucun pixel décodé) et sa taille déclarée reste bornée."""
    try:
        flux.seek(0)
        with Image.open(flux) as image:
            largeur, hauteur = image.size
            return 0 < largeur * hauteur <= PIXELS_MAX
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError, OverflowError):
        return False
    finally:
        flux.seek(0)


def _lire_tout_borne(flux):
    try:
        flux.seek(0)
        return flux.read(SCAN_ACTIF_MAX + 1)
    finally:
        flux.seek(0)


def _decoder_noms_pdf(octets):
    """`/J#61vaScript` == `/JavaScript` : les échappements `#xx` des noms PDF sont résolus avant la recherche."""
    return re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), octets).lower()


def _pdf_sans_contenu_actif(flux):
    octets = _lire_tout_borne(flux)
    if len(octets) > SCAN_ACTIF_MAX:
        return False
    texte = _decoder_noms_pdf(octets)
    for marqueur in MARQUEURS_PDF_ACTIFS:
        position = texte.find(marqueur)
        while position != -1:
            suite = texte[position + len(marqueur):position + len(marqueur) + 1]
            if not (suite[:1].isalnum()):     # `/JS` ne doit pas matcher `/JSomething` ; `/AA` ne doit pas matcher `/AAx`
                return False
            position = texte.find(marqueur, position + 1)
    return True


def _ole_sans_macro(flux):
    octets = _lire_tout_borne(flux)
    return len(octets) <= SCAN_ACTIF_MAX and not any(marqueur in octets for marqueur in MARQUEURS_OLE_MACRO)


def controler_nom(nom):
    """Refuse un nom envoyé qui contient un caractère de contrôle (dont NUL) ou une barre oblique inverse. Le nom n'est de toute façon jamais utilisé comme chemin."""
    if any(ord(caractere) in CARACTERES_NOM_INTERDITS for caractere in nom or ""):
        raise ValidationError(MESSAGE_NOM)


def controler_contenu(flux, extension):
    """Lève `ValidationError` si les octets du fichier ne correspondent pas à `extension` (sans point, en minuscules)."""
    entete = _entete(flux)
    if not entete:
        raise ValidationError(MESSAGE_VIDE)
    if extension in SIGNATURES:
        conforme = any(entete.startswith(signature) for signature in SIGNATURES[extension])
        if conforme and extension in ("png", "jpg", "jpeg"):
            conforme = _image_raisonnable(flux)
        elif conforme and extension == "pdf":
            conforme = _pdf_sans_contenu_actif(flux)
        elif conforme and extension in ("doc", "xls"):
            conforme = _ole_sans_macro(flux)
    elif extension in OOXML:
        conforme = entete.startswith(b"PK") and _zip_valide(flux, _ooxml_conforme(OOXML[extension]))
    elif extension in ODF:
        conforme = entete.startswith(b"PK") and _zip_valide(flux, _odf_conforme(ODF[extension]))
    elif extension in TEXTE:
        conforme = _est_texte(entete)
    else:
        conforme = False
    if not conforme:
        raise _refus()
