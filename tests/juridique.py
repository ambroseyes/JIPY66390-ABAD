"""Aides de test pour les documents juridiques : une CGU publiée propre, et les champs d'acceptation d'un formulaire d'inscription."""
from core.models import DocumentJuridique

TEXTE_PROPRE = "## Objet\n\nTexte définitif des conditions générales d'utilisation de test.\n"


def cgu_publiee(version="1.0", contenu=TEXTE_PROPRE, **champs):
    """Une CGU sans marque de brouillon, publiée et en vigueur."""
    document = DocumentJuridique.objects.create(type="cgu", version=version, langue="fr", titre="Conditions générales d'utilisation", contenu=contenu, **champs)
    document.publier()
    return document


def donnees_acceptation(document, **surcharges):
    """Les champs que le formulaire d'inscription envoie pour accepter `document` (case cochée, version et empreinte présentées)."""
    return {"accepte_cgu": "on", "version_cgu": str(document.pk), "empreinte_cgu": document.empreinte, **surcharges}
