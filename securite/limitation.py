"""Plafond des tentatives de second facteur et de ré-authentification, par compte, COMPTÉ EN BASE.

Pourquoi la base et non le cache : sans Redis le cache est propre à chaque processus et repart à zéro au redémarrage, et un « lire puis
incrémenter » laisse passer des essais parallèles. Ici la tentative est RÉSERVÉE avant d'être vérifiée, par un UPDATE conditionnel
atomique (`nombre < MAX`) : N requêtes simultanées ne vérifient jamais plus de MAX_ECHECS codes par fenêtre. Un succès remet à zéro.

ÉCHEC FERMÉ : si la base du compteur répond par une erreur, la tentative est refusée.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from securite.models import CompteurEchecs

logger = logging.getLogger("securite.limitation")

MAX_ECHECS = 5
VERROU_SECONDES = 15 * 60


def reserver(nom: str, user_id) -> bool:
    """Réserve une tentative ; faux si le plafond est atteint dans la fenêtre courante (ou si le compteur est indisponible)."""
    maintenant = timezone.now()
    try:
        with transaction.atomic():
            ligne, _ = CompteurEchecs.objects.get_or_create(nom=nom, user_id=int(user_id), defaults={"expire_le": maintenant + timedelta(seconds=VERROU_SECONDES)})
            CompteurEchecs.objects.filter(pk=ligne.pk, expire_le__lte=maintenant).update(nombre=0, expire_le=maintenant + timedelta(seconds=VERROU_SECONDES))
            return CompteurEchecs.objects.filter(pk=ligne.pk, nombre__lt=MAX_ECHECS).update(nombre=F("nombre") + 1) == 1
    except Exception:
        logger.exception("compteur d'essais indisponible : %s refusé par prudence", nom)
        return False


def est_verrouille(nom: str, user_id) -> bool:
    try:
        return CompteurEchecs.objects.filter(nom=nom, user_id=int(user_id), nombre__gte=MAX_ECHECS, expire_le__gt=timezone.now()).exists()
    except Exception:
        logger.exception("compteur d'essais indisponible : %s considéré verrouillé", nom)
        return True


def oublier(nom: str, user_id) -> None:
    try:
        CompteurEchecs.objects.filter(nom=nom, user_id=int(user_id)).delete()
    except Exception:
        logger.exception("compteur d'essais indisponible : %s non remis à zéro", nom)
