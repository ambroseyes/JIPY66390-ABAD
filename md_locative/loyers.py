"""Génération de l'échéancier de loyers d'un bail."""
import calendar
import datetime

from django.utils import timezone

from md_locative.models import EcheanceLoyer

MAX_ECHEANCES = 360          # 30 ans de loyers mensuels : borne qui évite d'inonder la base avec une date absurde
MOIS_D_AVANCE_SANS_FIN = 12  # bail à durée indéterminée : on génère jusqu'à douze mois après aujourd'hui


def ajouter_mois(depart, mois):
    """`depart` + `mois` mois, au même jour, ou au dernier jour du mois s'il n'existe pas (31 janvier → 28 février)."""
    index = depart.year * 12 + (depart.month - 1) + mois
    annee, mois_index = divmod(index, 12)
    numero_du_mois = mois_index + 1
    dernier_jour = calendar.monthrange(annee, numero_du_mois)[1]
    return datetime.date(annee, numero_du_mois, min(depart.day, dernier_jour))


def generer_echeances(bail, aujourd_hui=None):
    """Crée les échéances mensuelles manquantes du bail ; renvoie le nombre d'échéances AJOUTÉES à l'échéancier. Ne modifie jamais une échéance existante.

    Le jour est celui du début du bail ; la dernière échéance ne dépasse pas la date de fin (comprise).
    Montant = loyer + charges au moment de la génération : une révision du loyer n'altère pas les mois déjà créés.
    Un conflit d'écriture est ignoré par la base (`ignore_conflicts`) : une date déjà portée par une échéance du bail
    (début avancé après coup) ou une génération simultanée ne produisent ni doublon ni erreur.
    """
    if bail.date_debut is None:
        return 0
    aujourd_hui = aujourd_hui or timezone.localdate()
    horizon = bail.date_fin or ajouter_mois(aujourd_hui, MOIS_D_AVANCE_SANS_FIN)
    avant = bail.echeances_loyer.count()
    numeros_pris = set(bail.echeances_loyer.values_list("numero", flat=True))
    loyer, charges = bail.loyer_mensuel, bail.charges_mensuelles
    manquantes = []
    for rang in range(MAX_ECHEANCES):
        try:
            date_echeance = ajouter_mois(bail.date_debut, rang)
        except (ValueError, OverflowError):  # au-delà de l'an 9999 : plus de date valide, on s'arrête
            break
        if date_echeance > horizon:
            break
        if rang + 1 not in numeros_pris:
            manquantes.append(EcheanceLoyer(user=bail.user, organisation_id=bail.organisation_id, bail=bail, numero=rang + 1,
                                            date_echeance=date_echeance, montant=loyer + charges,
                                            loyer=loyer, charges=charges))
    EcheanceLoyer.objects.bulk_create(manquantes, ignore_conflicts=True)
    return bail.echeances_loyer.count() - avant
