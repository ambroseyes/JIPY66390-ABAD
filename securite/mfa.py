"""Second facteur TOTP : enrôlement, vérification, codes de secours, état en session, réinitialisation.

Règles : le secret n'est ni journalisé ni renvoyé hors de l'écran d'enrôlement ; un pas TOTP ne sert qu'une fois ; les codes de secours
sont à usage unique et stockés sous forme d'empreinte ; cinq échecs verrouillent le compte pour 15 minutes (échec fermé).
"""
import logging
import secrets
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from audit.models import Action, Resultat
from securite import chiffrement, limitation, totp
from securite.journal import consigner
from securite.models import AppareilTotp, CodeSecours

logger = logging.getLogger("securite.mfa")

NOM_LIMITE = "mfa"
CLE_SESSION = "securite_mfa_verifie"
NOMBRE_CODES_SECOURS = 10
SEL_CODES = "securite.codes_secours.v1"


class EnrolementImpossibleError(Exception):
    """Le compte a déjà un second facteur confirmé : il ne se remplace qu'après réinitialisation."""


def a_mfa(user) -> bool:
    return AppareilTotp.objects.filter(user=user, confirme=True).exists()


def est_privilegie(user) -> bool:
    return bool(getattr(user, "is_authenticated", False) and user.is_active and (user.is_staff or user.is_superuser))


# --- état en session -------------------------------------------------------------------------------------------------

def marquer_verifie(request) -> None:
    request.session[CLE_SESSION] = {"uid": request.user.pk, "a": int(time.time())}


def est_verifie(request) -> bool:
    """Vérification en cours de validité : même compte, et pas plus vieille que SECURITE_MFA_VALIDITE_SECONDES (12 h par défaut)."""
    etat = request.session.get(CLE_SESSION)
    if not isinstance(etat, dict) or etat.get("uid") != getattr(request.user, "pk", None):
        return False
    verifie_a = etat.get("a")
    return isinstance(verifie_a, int) and 0 <= time.time() - verifie_a <= settings.SECURITE_MFA_VALIDITE_SECONDES


def oublier_verification(request) -> None:
    request.session.pop(CLE_SESSION, None)


def _secret_ou_none(appareil):
    try:
        return chiffrement.dechiffrer(appareil.secret_chiffre)
    except chiffrement.SecretIllisibleError:
        logger.error("secret TOTP illisible (appareil %s) : refus ; réinitialiser le compte si la clé a changé", appareil.pk)
        return None


# --- enrôlement -----------------------------------------------------------------------------------------------------

def demarrer_enrolement(user) -> str:
    """Prépare (ou reprend) un appareil non confirmé et renvoie son secret, à n'afficher qu'à son propriétaire."""
    with transaction.atomic():
        appareil = AppareilTotp.objects.select_for_update().filter(user=user).first()
        if appareil is not None and appareil.confirme:
            raise EnrolementImpossibleError()
        if appareil is not None:
            secret_existant = _secret_ou_none(appareil)
            if secret_existant is not None:
                return secret_existant
            appareil.delete()                  # appareil non confirmé au secret illisible (clé changée, donnée altérée) : on repart de zéro
        secret = totp.generer_secret()
        AppareilTotp.objects.create(user=user, secret_chiffre=chiffrement.chiffrer(secret))
        return secret


def confirmer_enrolement(user, code, *, request=None):
    """Valide le premier code ; renvoie les codes de secours (montrés une seule fois) ou None si le code est refusé."""
    if not limitation.reserver(NOM_LIMITE, user.pk):
        consigner(Action.MFA_ECHEC, request=request, user=user, resultat=Resultat.REFUS, details={"etape": "enrolement", "motif": "verrouille"})
        return None
    appareil = AppareilTotp.objects.filter(user=user, confirme=False).first()
    secret = _secret_ou_none(appareil) if appareil else None
    pas = totp.verifier(secret, code) if secret else None
    if pas is None:
        consigner(Action.MFA_ECHEC, request=request, user=user, resultat=Resultat.ECHEC, details={"etape": "enrolement"})
        return None
    with transaction.atomic():
        AppareilTotp.objects.filter(pk=appareil.pk).update(confirme=True, confirme_le=timezone.now(), dernier_pas=pas)
        codes = _regenerer_codes(user)
    limitation.oublier(NOM_LIMITE, user.pk)
    consigner(Action.MFA_ACTIVE, request=request, user=user, objet_type="securite.appareiltotp", objet_id=appareil.pk)
    return codes


# --- codes de secours -----------------------------------------------------------------------------------------------

def _empreinte(code: str) -> str:
    normalise = code.strip().replace("-", "").replace(" ", "").lower()
    return salted_hmac(SEL_CODES, normalise, algorithm="sha256").hexdigest()


def _nouveau_code() -> str:
    brut = secrets.token_hex(6)            # 48 bits, présentés « xxxxxx-xxxxxx »
    return f"{brut[:6]}-{brut[6:]}"


def _regenerer_codes(user) -> list[str]:
    CodeSecours.objects.filter(user=user).delete()
    codes = [_nouveau_code() for _ in range(NOMBRE_CODES_SECOURS)]
    CodeSecours.objects.bulk_create([CodeSecours(user=user, empreinte=_empreinte(code)) for code in codes])
    return codes


def regenerer_codes_secours(user, *, request=None) -> list[str]:
    with transaction.atomic():
        codes = _regenerer_codes(user)
    consigner(Action.MFA_CODE_SECOURS, request=request, user=user, details={"operation": "regeneration"})
    return codes


def _consommer_code_secours(user, code: str) -> bool:
    """Marque le code utilisé de façon atomique (deux requêtes simultanées ne l'emploient pas deux fois)."""
    empreinte = _empreinte(code)
    candidat = CodeSecours.objects.filter(user=user, utilise_le__isnull=True).values_list("empreinte", flat=True)
    if not any(constant_time_compare(empreinte, connue) for connue in candidat):
        return False
    return CodeSecours.objects.filter(user=user, empreinte=empreinte, utilise_le__isnull=True).update(utilise_le=timezone.now()) == 1


# --- vérification ---------------------------------------------------------------------------------------------------

def verifier(user, code, *, request=None) -> bool:
    """Vérifie un code TOTP ou un code de secours ; compte les échecs, refuse le rejeu, journalise le résultat (jamais le code)."""
    if not limitation.reserver(NOM_LIMITE, user.pk):
        consigner(Action.MFA_ECHEC, request=request, user=user, resultat=Resultat.REFUS, details={"motif": "verrouille"})
        return False
    appareil = AppareilTotp.objects.filter(user=user, confirme=True).first()
    if appareil is None:
        return False
    saisi = (code or "").strip()
    if _verifier_totp(appareil, saisi):
        limitation.oublier(NOM_LIMITE, user.pk)
        consigner(Action.MFA_REUSSI, request=request, user=user, details={"methode": "totp"})
        return True
    if _consommer_code_secours(user, saisi):
        limitation.oublier(NOM_LIMITE, user.pk)
        consigner(Action.MFA_CODE_SECOURS, request=request, user=user, details={"operation": "utilisation"})
        return True
    consigner(Action.MFA_ECHEC, request=request, user=user, resultat=Resultat.ECHEC)
    return False


def _verifier_totp(appareil, saisi: str) -> bool:
    secret = _secret_ou_none(appareil)
    pas = totp.verifier(secret, saisi, apres_pas=appareil.dernier_pas) if secret else None     # secret illisible : refus (échec fermé)
    if pas is None:
        return False
    # Mise à jour conditionnelle : si une autre requête a déjà consommé ce pas, aucune ligne ne change et le code est refusé.
    pas_non_consomme = Q(dernier_pas__lt=pas) | Q(dernier_pas__isnull=True)
    return AppareilTotp.objects.filter(pk=appareil.pk).filter(pas_non_consomme).update(dernier_pas=pas) == 1


# --- récupération et contrôle ---------------------------------------------------------------------------------------

def reinitialiser(user, *, par=None) -> bool:
    """Supprime l'appareil et les codes de secours : le compte devra réenrôler. Réservé à l'opérateur (commande) ou à un superutilisateur."""
    with transaction.atomic():
        supprimes, _ = AppareilTotp.objects.filter(user=user).delete()
        CodeSecours.objects.filter(user=user).delete()
    limitation.oublier(NOM_LIMITE, user.pk)
    consigner(Action.MFA_REINITIALISE, user=par, objet_type="auth.user", objet_id=user.pk,
              details={"par_commande": par is None, "appareil_supprime": bool(supprimes)})
    return bool(supprimes)


def comptes_privilegies_sans_mfa():
    """Comptes actifs is_staff ou is_superuser sans second facteur confirmé."""
    modele = get_user_model()
    avec_mfa = AppareilTotp.objects.filter(confirme=True).values("user_id")
    privilegies = modele.objects.filter(is_active=True).filter(Q(is_staff=True) | Q(is_superuser=True))
    return privilegies.exclude(pk__in=avec_mfa).order_by("pk")
