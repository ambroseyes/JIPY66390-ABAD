"""Jeu de données SYNTHÉTIQUE pour l'exercice de sauvegarde/restauration (aucune donnée réelle, aucune copie de serveur).

    DJANGO_DATABASE_URL=postgresql://... python scripts/jeu_synthetique.py

Crée des agences, des baux, des échéances, des écritures comptables et des événements d'audit fictifs
(adresses en @exemple.test), sur une base DÉJÀ migrée. À ne lancer que sur une base jetable.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.settings")
os.environ.setdefault("DJANGO_DEBUG", "true")

import django  # noqa: E402

django.setup()

import datetime  # noqa: E402
import decimal  # noqa: E402

from django.contrib.auth.models import User  # noqa: E402

from audit.models import Action  # noqa: E402
from audit.services import record  # noqa: E402
from md_cptable.models import (  # noqa: E402
    EcritureComptable, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, LigneEcriture, PeriodeComptable,
)
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat  # noqa: E402
from tests.factories import make  # noqa: E402


def peupler(agences=3, baux=2, echeances=4):
    for i in range(agences):
        gerant = User.objects.create_user(f"synth{i}", f"synth{i}@exemple.test")
        periode = make(PeriodeComptable, gerant)
        journal = make(FICHE_JOURNAL_COMPTABLE, gerant)
        compte = make(FICHE_COMPTE_COMPTABLE, gerant)
        for b in range(baux):
            bail = make(FICHE_CONTRAT_BAIL_locat, gerant, designation=f"BAIL-{i}-{b}",
                        loyer_mensuel=decimal.Decimal("650.00") + b)
            for n in range(1, echeances + 1):
                du = decimal.Decimal("700.00")
                make(EcheanceLoyer, gerant, bail=bail, numero=n, montant=du, loyer=decimal.Decimal("650.00"),
                     charges=decimal.Decimal("50.00"), montant_regle=du if n % 2 else decimal.Decimal("0"),
                     date_echeance=datetime.date(2026, n, 5))
        for n in range(1, 4):
            ecriture = make(EcritureComptable, gerant, journal=journal, periode=periode, numero=n,
                            date_ecriture=datetime.date(2026, 1, n), libelle=f"Écriture synthétique {n}",
                            saisi_par=gerant)
            make(LigneEcriture, gerant, ecriture=ecriture, compte=compte, debit=decimal.Decimal("10.00") * n)
            make(LigneEcriture, gerant, ecriture=ecriture, compte=compte, debit=decimal.Decimal("0"),
                 credit=decimal.Decimal("10.00") * n)
        record(Action.CONNEXION, user=gerant)


if __name__ == "__main__":
    peupler()
    print("Jeu synthétique créé.")
