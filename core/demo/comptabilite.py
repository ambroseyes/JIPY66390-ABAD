"""Données de démo de la comptabilité et des prêts."""
import datetime
import secrets
from decimal import Decimal

from core.demo.outils import aujourdhui, dans, obtenir
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER

CLASSES = ("Classe 1 – Comptes de capitaux", "Classe 2 – Immobilisations", "Classe 4 – Comptes de tiers",
           "Classe 5 – Comptes financiers", "Classe 6 – Charges", "Classe 7 – Produits")
TYPES = ("Comptabilité générale (démo)", "Comptabilité auxiliaire (démo)")
COMPTES = (  # (rang de la classe, code, désignation)
    (0, 101000, "Capital"), (1, 213000, "Constructions"), (2, 401000, "Fournisseurs"), (2, 411000, "Clients"),
    (2, 467000, "Propriétaires – comptes courants"), (3, 512000, "Banque"), (4, 613200, "Locations"),
    (4, 616000, "Primes d'assurance"), (4, 661100, "Intérêts des emprunts"), (5, 706000, "Honoraires de gestion"),
    (5, 708000, "Produits annexes"),
)
JOURNAUX = ((1, "Achats"), (2, "Ventes"), (3, "Banque"), (4, "Opérations diverses"))
JOURS_ENTRE_ECHEANCES = 30
ANCIENNETE_DU_PREMIER_PRET = 210  # jours : met 5 échéances réglées, 1 en retard, les autres à venir


def comptabilite(responsable, proprietaires_, complet):
    classes = [obtenir(FICHE_CLASSE_COMPTABLE, {"user": responsable, "designation": nom}) for nom in CLASSES]
    for nom in TYPES[: len(TYPES) if complet else 1]:
        obtenir(FICHE_TYPE_COMPTABILITE, {"user": responsable, "designation": nom})
    journaux = [obtenir(FICHE_JOURNAL_COMPTABLE, {"user": responsable, "code": code}, designation=nom)
                for code, nom in JOURNAUX[: len(JOURNAUX) if complet else 2]]
    comptes = {}
    for rang_classe, code, nom in (COMPTES if complet else COMPTES[:4]):
        # Le propriétaire du compte est recopié de la classe par le modèle : on ne le fournit pas.
        comptes[code] = obtenir(FICHE_COMPTE_COMPTABLE, {"classe_comptable": classes[rang_classe], "code": code},
                                designation=nom)
    if complet:
        operations(responsable, comptes, journaux, proprietaires_)
        # Clé de démonstration manifestement fausse, tirée au hasard à la création et jamais affichée par l'application.
        obtenir(FICHE_PAIEMENT_CARTE_BANCAIRE, {"user": responsable, "cle_public": "pk_demo_fictive"},
                cle_privee="sk_demo_" + secrets.token_hex(8))
    return comptes


def operations(responsable, comptes, journaux, proprietaires_):
    plan = [("OD-DEMO-01", "Honoraires de gestion – SCI Les Tilleuls", 706000, 0, None, Decimal("420.00"), -20),
            ("OD-DEMO-02", "Quittance de loyer – M. Alain Exemple", 411000, 1, Decimal("850.00"), None, -12),
            ("OD-DEMO-03", "Prime d'assurance immeuble", 616000, 3, Decimal("310.00"), None, -5)]
    for reference, libelle, code, rang, debit, credit, jours in plan:
        obtenir(OPERATION_DIVERSE, {"user": responsable, "ref_piece": reference},
                compte_cptable=comptes[code], proprio=proprietaires_[rang % len(proprietaires_)],
                journal=journaux[rang % len(journaux)], libelle=libelle, debit=debit, credit=credit,
                date_op=dans(jours))


def prets(responsable, proprietaires_, comptes, complet):
    """Deux prêts : un avec un historique (réglées, une en retard, à venir), un récent. Les échéances ne se
    modifient jamais une fois créées."""
    if not complet or not comptes:
        return
    liens = {"cpt_comptable_capital": comptes[512000], "cpt_comptable_interet": comptes[661100],
             "cpt_comptable_frais": comptes[613200], "cpt_comptable_assur_empr": comptes[616000]}
    plan = [("PRET-DEMO-01", "Emprunt immeuble Les Tilleuls (démo)", Decimal("180000.00"), "2.1", "240",
             ANCIENNETE_DU_PREMIER_PRET, 12, 0),
            ("PRET-DEMO-02", "Prêt travaux toiture (démo)", Decimal("40000.00"), "3.4", "84", 20, 6, 1)]
    for code, designation, montant, taux, duree, anciennete, nombre, rang in plan:
        debut = aujourdhui() - datetime.timedelta(days=anciennete)
        pret = obtenir(FICHE_PRET_IMMOBILIER, {"user": responsable, "code": code}, designation=designation,
                       proprio=proprietaires_[rang % len(proprietaires_)], montant=montant, date_pret=debut,
                       taux_interet=taux, duree_pret=duree, **liens)
        echeances(pret, montant, debut, nombre)


def echeances(pret, montant, debut, nombre):
    restant = montant
    for numero in range(1, nombre + 1):
        date = debut + datetime.timedelta(days=JOURS_ENTRE_ECHEANCES * numero)
        capital = Decimal("700.000") + Decimal(numero) * Decimal("2.500")
        restant -= capital
        obtenir(FICHE_ECHEANCE, {"pret_immo": pret, "numero_echeance": numero}, date_echeance=date, capital=capital,
                interet=Decimal("315.000") - Decimal(numero) * Decimal("1.200"), assurance=25, echeance=1040,
                capital_restant=restant, is_regle=date <= aujourdhui() - datetime.timedelta(days=45))
