"""Contrôles de démarrage en production (SEC-03) : refuser (fail secure) plutôt que démarrer avec une valeur d'exemple.

Aucun message ne reproduit une valeur : seulement le nom de la variable et la raison.

Seuils (documentés, vérifiés par tests/test_controles_demarrage.py) :
- clé de 50 caractères au moins et 12 caractères distincts au moins (même exigence que l'avertissement W009 de `check --deploy`) ;
- OU clé hexadécimale de 32 caractères au moins (128 bits si elle est aléatoire) avec 10 chiffres distincts au moins sur 16 : une clé
  hexadécimale aléatoire de 32 caractères a plus de 99,99 % de chances d'atteindre ce seuil, une valeur répétitive ou ordonnée non.
"""
import hashlib
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

LONGUEUR_MIN_CLE = 50
CARACTERES_DISTINCTS_MIN = 12
LONGUEUR_MIN_CLE_HEXADECIMALE = 32
CHIFFRES_DISTINCTS_MIN_HEXADECIMAL = 10
LISTE_COMPROMISES = Path(__file__).with_name("empreintes_compromises.txt")

# Mots ENTIERS d'un modèle de valeur (jamais une sous-chaîne : une clé aléatoire qui contient « test » n'est pas un modèle).
MOTS_MODELE = {"changer", "changeme", "exemple", "example", "votre", "your", "placeholder", "motdepasse", "password", "insecure"}
_MODELE_SYNTAXE = re.compile(r"<[^>]*>|\$\{|%\(|\{\{")
_ETIQUETTE = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HOTE = re.compile(rf"^{_ETIQUETTE}(?:\.{_ETIQUETTE})*$", re.IGNORECASE)
_HOTE_IPV6 = re.compile(r"^\[[0-9a-f:]+\]$", re.IGNORECASE)


def est_modele(valeur: str) -> bool:
    mots = {m for m in re.split(r"[^a-z0-9]+", valeur.lower()) if m}
    return bool(mots & MOTS_MODELE) or valeur.lower().startswith("django-insecure-") or bool(_MODELE_SYNTAXE.search(valeur))


def charger_empreintes_compromises() -> set:
    if not LISTE_COMPROMISES.is_file():
        return set()
    lignes = (ligne.split("#", 1)[0].strip().lower() for ligne in LISTE_COMPROMISES.read_text(encoding="utf-8").splitlines())
    return {ligne for ligne in lignes if ligne}


def verifier_cle_secrete(valeur: str, compromises=None) -> None:
    compromises = charger_empreintes_compromises() if compromises is None else compromises
    if hashlib.sha256(valeur.encode("utf-8")).hexdigest() in compromises:
        raise RuntimeError("DJANGO_SECRET_KEY : cette clé a été divulguée (liste des empreintes compromises) ; en générer une nouvelle.")
    if est_modele(valeur):
        raise RuntimeError("DJANGO_SECRET_KEY : valeur d'exemple ou de remplissage refusée en production.")
    hexadecimale = len(valeur) >= LONGUEUR_MIN_CLE_HEXADECIMALE and re.fullmatch(r"[0-9a-fA-F]+", valeur) is not None
    if len(valeur) < LONGUEUR_MIN_CLE and not hexadecimale:
        raise RuntimeError(f"DJANGO_SECRET_KEY : trop courte ({LONGUEUR_MIN_CLE} caractères aléatoires minimum, "
                           f"ou {LONGUEUR_MIN_CLE_HEXADECIMALE} caractères hexadécimaux).")
    minimum = CHIFFRES_DISTINCTS_MIN_HEXADECIMAL if hexadecimale and len(valeur) < LONGUEUR_MIN_CLE else CARACTERES_DISTINCTS_MIN
    if len(set(valeur.lower() if hexadecimale else valeur)) < minimum:
        raise RuntimeError(f"DJANGO_SECRET_KEY : trop peu de caractères distincts ({minimum} minimum) : valeur répétitive.")


def _verifier_hote(hote: str) -> None:
    sous_domaines = hote.startswith(".")
    nom = hote[1:] if sous_domaines else hote
    if _HOTE_IPV6.match(hote):
        return
    if "*" in hote or "://" in hote or "/" in hote or ":" in hote:
        raise RuntimeError("DJANGO_ALLOWED_HOSTS : joker, schéma, port ou chemin refusés (noms d'hôte seuls).")
    if not _HOTE.match(nom):
        raise RuntimeError("DJANGO_ALLOWED_HOSTS : nom d'hôte invalide.")
    if sous_domaines and "." not in nom:
        raise RuntimeError("DJANGO_ALLOWED_HOSTS : un domaine de premier niveau entier (« .com », « .fr ») est refusé.")


def hotes_autorises(brut) -> list:
    hotes = [h.strip() for h in (brut or "").split(",") if h.strip()]
    if not hotes:
        raise RuntimeError("DJANGO_ALLOWED_HOSTS est obligatoire en production (noms d'hôte séparés par des virgules).")
    for hote in hotes:
        _verifier_hote(hote)
    return hotes


def verifier_choix_base(environ) -> None:
    url = environ.get("DJANGO_DATABASE_URL", "").strip()
    if not (url or environ.get("DJANGO_SQLITE_PATH", "").strip()):
        raise RuntimeError("Aucune base de données choisie en production : définir DJANGO_DATABASE_URL (ou DJANGO_SQLITE_PATH, choix explicite).")
    try:
        mot_de_passe = urlsplit(url).password if url else None
    except ValueError:
        return  # URL illisible : src/dburl.py la refuse avec son propre message
    if mot_de_passe and est_modele(unquote(mot_de_passe)):
        raise RuntimeError("DJANGO_DATABASE_URL : mot de passe d'exemple ou de remplissage refusé en production.")
