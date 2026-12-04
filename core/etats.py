"""Niveau d'un état affiché en badge (`{% badge_etat %}`, phase C, lot C5).

Le texte de l'état est TOUJOURS affiché (une couleur seule ne dit rien à tout le monde) ; le niveau ne choisit que le style :
succes (réglé, fait, terminé), attention (partiel, en attente, à compléter), danger (en retard, expiré), info (en cours), neutre (à venir, prévision).
Un état inconnu reste neutre plutôt que d'être deviné ; tests/test_badges_etat.py échoue si un état d'un modèle n'a pas de niveau déclaré.
"""
NIVEAUX = ("succes", "attention", "danger", "info", "neutre")
NIVEAU_PAR_DEFAUT = "neutre"

NIVEAU_DES_ETATS = {
    # prêts, loyers, conformité : réglé / fait
    "Réglée": "succes", "Réglé": "succes", "Fait": "succes",
    "Partiel": "attention",
    "En retard": "danger", "Expiré": "danger",
    "À venir": "neutre",
    # baux
    "En cours": "info", "Terminé": "neutre", "À compléter": "attention",
    # dossiers de travaux
    "Prévision": "neutre", "En attente": "attention", "Terminée": "succes",
}


def niveau_de(libelle: str) -> str:
    return NIVEAU_DES_ETATS.get(libelle, NIVEAU_PAR_DEFAUT)
