"""Pays proposés (code ISO 3166-1 alpha-2) et règles de code postal. Liste volontairement courte : les marchés de XXL-Lockimmo."""
import re

PAYS: tuple[tuple[str, str], ...] = (
    ("FR", "France"), ("BE", "Belgique"), ("CH", "Suisse"), ("LU", "Luxembourg"), ("MC", "Monaco"),
    ("CM", "Cameroun"), ("CI", "Côte d'Ivoire"), ("SN", "Sénégal"), ("GA", "Gabon"), ("CG", "Congo"), ("CD", "République démocratique du Congo"),
    ("TG", "Togo"), ("BJ", "Bénin"), ("ML", "Mali"), ("BF", "Burkina Faso"), ("MA", "Maroc"), ("DZ", "Algérie"), ("TN", "Tunisie"),
    ("MG", "Madagascar"), ("RE", "La Réunion"), ("GP", "Guadeloupe"), ("MQ", "Martinique"), ("GF", "Guyane"), ("NC", "Nouvelle-Calédonie"),
    ("CA", "Canada"), ("US", "États-Unis"), ("GB", "Royaume-Uni"), ("DE", "Allemagne"), ("ES", "Espagne"), ("IT", "Italie"),
    ("PT", "Portugal"), ("NL", "Pays-Bas"), ("AT", "Autriche"),
)
CODES_PAYS = frozenset(code for code, _ in PAYS)

_GENERIQUE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9 \-]{1,10}\Z")
_CINQ_CHIFFRES = re.compile(r"\A[0-9]{5}\Z")
_QUATRE_CHIFFRES = re.compile(r"\A[0-9]{4}\Z")
_CANADA = re.compile(r"\A[A-Za-z][0-9][A-Za-z] ?[0-9][A-Za-z][0-9]\Z")
REGLES_CODE_POSTAL = {
    "FR": _CINQ_CHIFFRES, "MC": _CINQ_CHIFFRES, "DE": _CINQ_CHIFFRES, "ES": _CINQ_CHIFFRES, "IT": _CINQ_CHIFFRES, "US": _CINQ_CHIFFRES,
    "BE": _QUATRE_CHIFFRES, "CH": _QUATRE_CHIFFRES, "LU": _QUATRE_CHIFFRES, "AT": _QUATRE_CHIFFRES, "CA": _CANADA,
}


def code_postal_valide(valeur: str, pays: str) -> bool:
    """Le code postal respecte la règle du pays ; pays inconnu ou sans règle : forme générique (2 à 11 caractères alphanumériques)."""
    return bool(REGLES_CODE_POSTAL.get(pays, _GENERIQUE).match(valeur))
