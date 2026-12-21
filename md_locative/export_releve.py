"""Exports CSV et Excel du relevé des règlements (INV-19).

Ce module ne calcule rien : il met en forme un `Releve` déjà produit par `md_locative.reglements.releve`, donc l'export et l'écran disent
la même chose. Pas d'accès à la base ici.

CSV : s'ouvre tel quel dans Excel en français (séparateur « ; », UTF-8 avec BOM). Les montants gardent le point décimal et deux décimales
(valeur exacte du `Decimal`, sans ambiguïté de langue) ; les dates sont au format ISO.
Excel (.xlsx) : montants en vrais nombres, dates en vraies dates ; les textes restent du texte (jamais une formule).
"""
import csv
import io
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Font

from md_locative.releve_devises import devise_du_mouvement, est_mono_euro, totaux_par_devise
from md_locative.reglements import Releve

SEPARATEUR = ";"
FIN_DE_LIGNE = "\r\n"
ENCODAGE = "utf-8-sig"
COLONNES = ("Date de valeur", "Bail", "Échéance", "Sens", "Motif", "Devise", "Montant")
INDEX_MONTANT = len(COLONNES) - 1
EN_TETE = COLONNES        # compatibilité : l'en-tête effectif dépend des devises, voir `en_tete`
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


def en_tete(releve: Releve) -> tuple:
    """Un relevé entièrement en euros garde « Montant (EUR) » ; sinon « Montant » et la devise de chaque ligne fait foi."""
    titre = "Montant (EUR)" if est_mono_euro(totaux_par_devise(releve)) else "Montant"
    return (*COLONNES[:-1], titre)


def lignes_de_totaux(releve: Releve) -> list:
    """`(étiquette, devise, montant)` : trois totaux par devise, jamais additionnés entre devises ; le suffixe de devise n'apparaît qu'en cas de plusieurs devises."""
    totaux = totaux_par_devise(releve)
    suffixe = (lambda devise: "") if est_mono_euro(totaux) else (lambda devise: f" ({devise})")
    return [(f"{etiquette}{suffixe(t.devise)}", t.devise, montant)
            for t in totaux for etiquette, montant in ((ETIQUETTE_ENCAISSE, t.encaisse), (ETIQUETTE_ANNULE, t.annule), (ETIQUETTE_NET, t.net))]


def _ligne_de_mouvement(mouvement) -> list:
    return [mouvement.date_valeur.isoformat(), cellule_sure(mouvement.echeance.bail.designation), str(mouvement.echeance.numero),
            mouvement.get_sens_display(), cellule_sure(mouvement.motif), devise_du_mouvement(mouvement), montant_texte(mouvement.montant)]


def _ligne_de_total(etiquette: str, devise: str, montant: Decimal) -> list:
    return [etiquette, *[""] * (len(COLONNES) - 3), devise, montant_texte(montant)]


def csv_du_releve(releve: Releve) -> bytes:
    """Une ligne par mouvement du journal, puis les trois totaux du service. Octets prêts à être envoyés."""
    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=SEPARATEUR, lineterminator=FIN_DE_LIGNE)
    ecrivain.writerow(en_tete(releve))
    ecrivain.writerows(_ligne_de_mouvement(mouvement) for mouvement in releve.lignes)
    ecrivain.writerows(_ligne_de_total(etiquette, devise, montant) for etiquette, devise, montant in lignes_de_totaux(releve))
    return tampon.getvalue().encode(ENCODAGE)


FORMAT_MONTANT_XLSX = "#,##0.00"
FORMAT_DATE_XLSX = "yyyy-mm-dd"
TITRE_FEUILLE = "Relevé des règlements"
LARGEURS_XLSX = (16, 34, 11, 13, 40, 9, 16)


def _ecrire_texte(feuille, ligne: int, colonne: int, texte) -> None:
    """Une cellule de TEXTE, même si elle commence par « = » : openpyxl en ferait une formule, Excel l'exécuterait."""
    cellule = feuille.cell(row=ligne, column=colonne, value=str(texte))
    cellule.data_type = "s"


def _ecrire_montant(feuille, ligne: int, montant: Decimal) -> None:
    cellule = feuille.cell(row=ligne, column=len(COLONNES), value=montant)
    cellule.number_format = FORMAT_MONTANT_XLSX


def xlsx_du_releve(releve: Releve) -> bytes:
    """Le même contenu que le CSV, dans un classeur Excel. Lève `IllegalCharacterError` si une valeur contient un caractère interdit en XML."""
    classeur = Workbook()
    feuille = classeur.active
    feuille.title = TITRE_FEUILLE
    for colonne, titre in enumerate(en_tete(releve), start=1):
        _ecrire_texte(feuille, 1, colonne, titre)
        feuille.cell(row=1, column=colonne).font = Font(bold=True)
    ligne = 1
    for mouvement in releve.lignes:
        ligne += 1
        date_valeur = feuille.cell(row=ligne, column=1, value=mouvement.date_valeur)
        date_valeur.number_format = FORMAT_DATE_XLSX
        _ecrire_texte(feuille, ligne, 2, mouvement.echeance.bail.designation)
        feuille.cell(row=ligne, column=3, value=mouvement.echeance.numero)
        _ecrire_texte(feuille, ligne, 4, mouvement.get_sens_display())
        _ecrire_texte(feuille, ligne, 5, mouvement.motif)
        _ecrire_texte(feuille, ligne, 6, devise_du_mouvement(mouvement))
        _ecrire_montant(feuille, ligne, mouvement.montant)
    for etiquette, devise, montant in lignes_de_totaux(releve):
        ligne += 1
        _ecrire_texte(feuille, ligne, 1, etiquette)
        _ecrire_texte(feuille, ligne, 6, devise)
        _ecrire_montant(feuille, ligne, montant)
        feuille.cell(row=ligne, column=1).font = Font(bold=True)
    for colonne, largeur in enumerate(LARGEURS_XLSX, start=1):
        feuille.column_dimensions[feuille.cell(row=1, column=colonne).column_letter].width = largeur
    feuille.freeze_panes = "A2"
    tampon = io.BytesIO()
    classeur.save(tampon)
    classeur.close()
    return tampon.getvalue()
