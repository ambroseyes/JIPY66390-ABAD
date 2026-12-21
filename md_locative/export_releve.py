"""Export CSV du relevé des règlements (INV-19).

Ce module ne calcule rien : il met en forme un `Releve` déjà produit par `md_locative.reglements.releve`, donc l'export et l'écran disent
la même chose. Pas d'accès à la base ici.

Format choisi pour s'ouvrir tel quel dans Excel en français : séparateur « ; », UTF-8 avec BOM. Les montants gardent le point décimal et
deux décimales (valeur exacte du `Decimal`, sans ambiguïté de langue) ; les dates sont au format ISO.
"""
import csv
import io
from decimal import Decimal

from md_locative.reglements import Releve

SEPARATEUR = ";"
FIN_DE_LIGNE = "\r\n"
ENCODAGE = "utf-8-sig"
EN_TETE = ("Date de valeur", "Bail", "Échéance", "Sens", "Motif", "Montant (EUR)")
# Un tableur exécute une cellule de texte qui commence par l'un de ces signes : on la préfixe d'une apostrophe.
SIGNES_DE_FORMULE = ("=", "+", "-", "@", "\t", "\r")
ETIQUETTE_ENCAISSE, ETIQUETTE_ANNULE, ETIQUETTE_NET = "Total encaissé", "Total annulé", "Net"


def cellule_sure(texte) -> str:
    """Texte saisi par un utilisateur, rendu inoffensif pour un tableur."""
    valeur = str(texte)
    return f"'{valeur}" if valeur.startswith(SIGNES_DE_FORMULE) else valeur


def montant_texte(montant: Decimal) -> str:
    """Deux décimales exactes. Réservé aux `Decimal` : jamais traité comme du texte, donc jamais préfixé (un net négatif reste « -300.00 »)."""
    return f"{montant:.2f}"


def _ligne_de_mouvement(mouvement) -> list:
    return [mouvement.date_valeur.isoformat(), cellule_sure(mouvement.echeance.bail.designation), str(mouvement.echeance.numero),
            mouvement.get_sens_display(), cellule_sure(mouvement.motif), montant_texte(mouvement.montant)]


def _ligne_de_total(etiquette: str, montant: Decimal) -> list:
    return [etiquette, *[""] * (len(EN_TETE) - 2), montant_texte(montant)]


def csv_du_releve(releve: Releve) -> bytes:
    """Une ligne par mouvement du journal, puis les trois totaux du service. Octets prêts à être envoyés."""
    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=SEPARATEUR, lineterminator=FIN_DE_LIGNE)
    ecrivain.writerow(EN_TETE)
    ecrivain.writerows(_ligne_de_mouvement(mouvement) for mouvement in releve.lignes)
    ecrivain.writerow(_ligne_de_total(ETIQUETTE_ENCAISSE, releve.encaisse))
    ecrivain.writerow(_ligne_de_total(ETIQUETTE_ANNULE, releve.annule))
    ecrivain.writerow(_ligne_de_total(ETIQUETTE_NET, releve.net))
    return tampon.getvalue().encode(ENCODAGE)
