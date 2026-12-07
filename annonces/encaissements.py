"""Encaissements par mois du tableau de bord : règlements moins annulations du journal `MouvementLoyer`, par mois de valeur.

Rien n'est estimé : un mois sans mouvement vaut zéro, aucune projection, aucun delta ni objectif. Fenêtre fixe de `MOIS_AFFICHES` mois se terminant
au mois courant. Une seule requête, quel que soit le volume. Rien sans droit de lecture ni sans mouvement dans la fenêtre."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Sum, When
from django.db.models.functions import TruncMonth

from core.autorisation import peut
from core.catalogue import DONNEES_LIRE
from core.scope import utilisateurs_du_perimetre
from md_locative.models import MouvementLoyer

MOIS_AFFICHES = 6
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class LigneEncaissement:
    mois: date
    montant: Decimal
    largeur: int      # 0 à 100 : part du plus grand mois (jamais négative)


def _debut_de_fenetre(aujourd_hui: date) -> date:
    index = aujourd_hui.year * 12 + aujourd_hui.month - 1 - (MOIS_AFFICHES - 1)
    return date(index // 12, index % 12 + 1, 1)


def _mois_suivant(mois: date) -> date:
    return date(mois.year + mois.month // 12, mois.month % 12 + 1, 1)


def encaissements_par_mois(user, aujourd_hui: date, droit_de_lecture_verifie: bool = False) -> tuple[LigneEncaissement, ...]:
    """`droit_de_lecture_verifie` : l'appelant a déjà contrôlé le droit de lecture (l'accueil le fait pour ses indicateurs) ; évite une recherche de plus."""
    if not droit_de_lecture_verifie and not peut(user, DONNEES_LIRE):
        return ()
    debut = _debut_de_fenetre(aujourd_hui)
    signe = Case(When(sens=MouvementLoyer.ANNULATION, then=-F("montant")), default=F("montant"), output_field=DecimalField(max_digits=10, decimal_places=2))
    totaux = dict(MouvementLoyer.objects.filter(user__in=utilisateurs_du_perimetre(user), date_valeur__gte=debut, date_valeur__lte=aujourd_hui)
                  .annotate(mois=TruncMonth("date_valeur")).values("mois").annotate(total=Sum(signe)).values_list("mois", "total"))
    if not totaux:
        return ()
    mois, montants = debut, []
    for _ in range(MOIS_AFFICHES):
        montants.append((mois, totaux.get(mois, ZERO)))
        mois = _mois_suivant(mois)
    maximum = max((m for _, m in montants), default=ZERO)
    return tuple(LigneEncaissement(mois, montant, int(max(montant, ZERO) * 100 / maximum) if maximum > 0 else 0) for mois, montant in montants)
