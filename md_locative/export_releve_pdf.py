"""Export PDF du relevé des règlements (INV-19). Ne calcule rien : met en forme le `Releve` de la requête métier, comme l'écran, le CSV et le XLSX.

Montants en texte à deux décimales exactes (valeur du `Decimal`), totaux par devise issus de `md_locative.releve_devises`. Caractères hors police : remplacés par « ? »
et comptés dans une mention en tête de document (jamais en silence). `comprime=False` laisse le texte lisible dans le fichier : il sert aux tests de parité.
"""
import io

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from md_locative.export_releve import lignes_de_totaux, montant_texte
from md_locative.releve_devises import devise_du_mouvement
from md_locative.reglements import Releve

MARGE, INTERLIGNE = 40, 14
HAUTEUR_PAGE = A4[1]
POLICE, POLICE_GRASSE, TAILLE = "Helvetica", "Helvetica-Bold", 9
LIGNES_PAR_PAGE = int((HAUTEUR_PAGE - 2 * MARGE) // INTERLIGNE)
LARGEUR_MAX = 95


def _dessinable(texte: str):
    """(texte sûr pour la police standard, nombre de caractères remplacés)."""
    sur = texte.encode("latin-1", "replace").decode("latin-1")
    return sur, sum(1 for a, b in zip(texte, sur) if a != b)


def _ligne(mouvement) -> str:
    texte = (f"{mouvement.date_valeur.isoformat()} | {mouvement.echeance.bail.designation} | éch. {mouvement.echeance.numero} | "
             f"{mouvement.get_sens_display()} | {devise_du_mouvement(mouvement)} {montant_texte(mouvement.montant)}")
    return texte if len(texte) <= LARGEUR_MAX else texte[:LARGEUR_MAX - 1] + "…"


def blocs(releve: Releve, titre: str) -> list:
    """Lignes `(gras, texte)` du document : titre, une ligne par mouvement, totaux par devise."""
    lignes = [(True, titre), (False, f"{len(releve.lignes)} mouvement(s)")]
    lignes += [(False, _ligne(m)) for m in releve.lignes]
    lignes += [(True, f"{etiquette} : {devise} {montant_texte(montant)}") for etiquette, devise, montant in lignes_de_totaux(releve)]
    return lignes


def pdf_du_releve(releve: Releve, titre: str = "Relevé des règlements", comprime: bool = True) -> bytes:
    """Le PDF (octets). Les lignes ne sont jamais tronquées silencieusement : au-delà de la place, de nouvelles pages sont ajoutées."""
    contenu, remplaces = [], 0
    for gras, texte in blocs(releve, titre):
        sur, nb = _dessinable(texte)
        contenu.append((gras, sur))
        remplaces += nb
    if remplaces:
        contenu.insert(2, (True, f"[{remplaces} caractère(s) que la police du PDF ne sait pas dessiner ont été remplacés par « ? »]"))
    tampon = io.BytesIO()
    toile = canvas.Canvas(tampon, pagesize=A4, pageCompression=1 if comprime else 0)
    toile.setTitle(titre)
    toile.setAuthor("")
    pages = [contenu[i:i + LIGNES_PAR_PAGE] for i in range(0, len(contenu), LIGNES_PAR_PAGE)] or [[]]
    for numero, page in enumerate(pages, start=1):
        y = HAUTEUR_PAGE - MARGE
        for gras, texte in page:
            toile.setFont(POLICE_GRASSE if gras else POLICE, TAILLE)
            toile.drawString(MARGE, y, texte)
            y -= INTERLIGNE
        toile.setFont(POLICE, 7)
        toile.drawString(MARGE, MARGE / 2, f"Page {numero} / {len(pages)}")
        toile.showPage()
    toile.save()
    return tampon.getvalue()
