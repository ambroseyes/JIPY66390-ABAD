"""Numéros de téléphone de l'extranet : texte au format international (+33612345678).

Saisies acceptées : international (« +33 6 12 34 56 78 »), préfixe 00 (« 0033… »), national français à 10 chiffres
(« 06 12 34 56 78 », converti en +33). Séparateurs permis : espace (y compris insécable), point, tiret. Rien d'autre n'est
deviné : un numéro sans « + » ni zéro initial (zéro perdu) est refusé et doit être ressaisi.
"""
import re

from django.core.validators import RegexValidator

INTERNATIONAL = r"\A\+[1-9][0-9]{7,14}\Z"      # 8 à 15 chiffres après le « + » (norme E.164), chiffres ASCII seulement
SEPARATEURS = re.compile(r"[ \u00a0\u202f.\-]")
NATIONAL_FRANCAIS = re.compile(r"\A0[0-9]{9}\Z")
MESSAGE = "Saisissez le numéro au format international, par exemple +33612345678 (ou national : 06 12 34 56 78)."

TELEPHONE_INTERNATIONAL = RegexValidator(INTERNATIONAL, MESSAGE)


def normaliser_telephone(saisie):
    """Texte canonique « +33612345678 » ; lève ValidationError si la saisie n'est pas un numéro exploitable."""
    texte = SEPARATEURS.sub("", saisie or "")
    if texte.startswith("00"):
        texte = "+" + texte[2:]
    elif NATIONAL_FRANCAIS.match(texte):
        texte = "+33" + texte[1:]
    TELEPHONE_INTERNATIONAL(texte)
    return texte
