"""Contrôle du CONTENU d'un fichier envoyé (SEC-11) : les premiers octets doivent correspondre à l'extension annoncée.

Sans dépendance : signatures écrites ici. Lecture bornée (`OCTETS_LUS`), jamais le fichier entier en mémoire ; le curseur est remis à 0.
Les formats Office/ODF sont des archives zip : seul le répertoire central est lu (entrées et `mimetype`), rien n'est décompressé.
Hors périmètre : analyse antivirale (aucun moteur disponible).
"""
import codecs
import zipfile

from django.core.exceptions import ValidationError

MESSAGE_CONTENU = "Le contenu du fichier ne correspond pas à son extension."
MESSAGE_VIDE = "Le fichier est vide."
OCTETS_LUS = 8192
ENTREES_ZIP_MAX = 5000
TAILLE_MIMETYPE_MAX = 100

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
            return controle(archive, noms)
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        return False
    finally:
        flux.seek(0)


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


def controler_contenu(flux, extension):
    """Lève `ValidationError` si les octets du fichier ne correspondent pas à `extension` (sans point, en minuscules)."""
    entete = _entete(flux)
    if not entete:
        raise ValidationError(MESSAGE_VIDE)
    if extension in SIGNATURES:
        conforme = any(entete.startswith(signature) for signature in SIGNATURES[extension])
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
