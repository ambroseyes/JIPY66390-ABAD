"""Icône métier de chaque indicateur du tableau de bord (clé d'indicateur → identifiant du catalogue XXL-Lockimmo)."""
from django import template

register = template.Library()

ICONES_INDICATEURS = {
    "biens_suivis": "immeuble",
    "baux_en_cours": "bail",
    "baux_a_echeance": "agenda",
    "loyers_en_retard": "impayes",
    "loyers_regles_mois": "loyer",
    "sinistres_ouverts": "travaux",
    "travaux_en_retard": "travaux",
    "anomalies_donnees": "analyse",
    "biens_sans_document": "dossier",
}
ICONE_PAR_DEFAUT = "tableau"

# Un niveau n'est jamais porté par la couleur seule : ce texte (et sa forme) le dit.
LIBELLES_NIVEAU = {"alerte": "Urgent", "attention": "À surveiller"}


@register.filter
def icone_indicateur(cle):
    return ICONES_INDICATEURS.get(cle, ICONE_PAR_DEFAUT)


@register.filter
def libelle_niveau(niveau):
    return LIBELLES_NIVEAU.get(niveau, "")
