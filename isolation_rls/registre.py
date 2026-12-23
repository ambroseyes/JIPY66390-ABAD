"""Tables protégées par Row-Level Security et forme de leur politique (SEC-04, volet base de données).

Deux formes, qui reproduisent EXACTEMENT la règle de l'application (`core.scope.PerimetreAgence`) :

- `AGENCE` : colonne `organisation_id` NOT NULL. Une ligne est visible et modifiable si `organisation_id` est l'agence du contexte.
- `AGENCE_OU_AUTEUR` : colonne `organisation_id` NULLABLE (fiches métier historiques). Même règle, plus : une ligne SANS agence reste
  accessible à son seul auteur (`user_id`), comme `Q(user=user, organisation__isnull=True)` dans l'application.

Dans les deux formes, le contexte « technique » (tâches asynchrones, exploitation) voit tout ; il est posé explicitement, jamais par défaut.

`LOT_1` est ce que la migration protège. `CANDIDATES` ne reçoit une politique que par `manage.py rls activer --candidates` (essais, recette) :
chaque entrée porte la raison pour laquelle elle n'est pas dans le premier lot (voir XXL-Lockimmo_Security/08_DATA_ISOLATION_RLS.md).
"""
from dataclasses import dataclass

AGENCE = "agence"
AGENCE_OU_AUTEUR = "agence_ou_auteur"


@dataclass(frozen=True)
class TableProtegee:
    table: str
    forme: str
    raison_hors_lot: str = ""


LOT_1 = (
    TableProtegee("comptes_proprieteorganisation", AGENCE),
)

CANDIDATES = (
    TableProtegee("comptes_profilprofessionnel", AGENCE, "personnel_pro crée une NOUVELLE agence puis y écrit le profil : le contexte doit basculer (contexte_agence)"),
    TableProtegee("core_reglageautonomie", AGENCE, "lu par le moteur de tâches : sans contexte, le défaut remplacerait silencieusement un réglage plus strict"),
    TableProtegee("core_tache", AGENCE, "moteur de tâches asynchrones : contexte par agence ou technique à poser dans executer_taches"),
    TableProtegee("core_evenementmetier", AGENCE, "distribuer_evenements lit toutes les agences : contexte technique à poser"),
    TableProtegee("comptes_evenementcompte", AGENCE, "le rattachement par invitation écrit pour une agence autre que l'agence active"),
    TableProtegee("abonnements_abonnement", AGENCE, "souscrire_essai à l'inscription (anonyme) et décisions de l'exploitant sur toutes les agences"),
    TableProtegee("md_cptable_ecriturecomptable", AGENCE_OU_AUTEUR, "écritures : tâches et clôtures à passer en revue (contexte technique)"),
    TableProtegee("md_locative_fiche_locataire_locat", AGENCE_OU_AUTEUR, "le portail à jeton (anonyme) lit les parties : contexte à poser depuis le jeton"),
    TableProtegee("md_locative_fiche_proprietaire_locat", AGENCE_OU_AUTEUR, "idem portail à jeton"),
    TableProtegee("md_locative_fiche_contrat_bail_locat", AGENCE_OU_AUTEUR, "idem portail à jeton ; relances et échéances par tâche"),
    TableProtegee("md_GED_fiche_document", AGENCE_OU_AUTEUR, "documents servis par le portail à jeton"),
)

TOUTES = LOT_1 + CANDIDATES


def table_connue(nom: str) -> TableProtegee:
    for entree in TOUTES:
        if entree.table == nom:
            return entree
    raise KeyError(f"table non prévue pour la protection par RLS : {nom}")


# Toute table portant une colonne d'agence DOIT figurer ici ou dans LOT_1/CANDIDATES (garde : tests/test_rls_contexte.py) : une nouvelle table
# qui oublierait la question échoue au test au lieu d'être livrée sans décision. Les raisons sont les blocages à lever avant d'ajouter la table.
_AMORCAGE = "lue pour DÉTERMINER l'agence (connexion, changement d'agence, jeton d'invitation) avant qu'un contexte existe"
_PORTAIL = "le portail à jeton (anonyme) lit ces fiches : le contexte devrait venir du jeton, après une recherche du jeton hors RLS (fonction SECURITY DEFINER à concevoir)"
_FICHE_NULLABLE = "colonne d'agence NULLABLE (fiches historiques) : forme AGENCE_OU_AUTEUR prouvée, mais tâches, exports et clôtures à passer en contexte technique avant activation"
_REFERENTIEL = "référentiel d'agence : agence NULLABLE sans colonne d'auteur ; les lignes sans agence seraient invisibles pour tous"
NON_COUVERTES = {
    "core_membre": _AMORCAGE,
    "core_invitation": _AMORCAGE,
    "core_roledefini": "agence NULLABLE : les rôles système (agence vide) sont communs à toutes les agences, une politique stricte les masquerait",
    "core_acceptationjuridique": "colonne `client_id` nullable, acceptations de documents juridiques : lues avant authentification complète (connexion)",
    "md_reg_fiche_projet_mandat": _FICHE_NULLABLE,
    "md_cptable_fiche_compte_comptable": _FICHE_NULLABLE,
    "md_cptable_fiche_classe_comptable": _FICHE_NULLABLE,
    "md_cptable_fiche_type_comptabilite": _FICHE_NULLABLE,
    "md_cptable_fiche_journal_comptable": _FICHE_NULLABLE,
    "md_cptable_fiche_paiement_carte_bancaire": _FICHE_NULLABLE,
    "md_cptable_operation_diverse": _FICHE_NULLABLE,
    "md_cptable_periodecomptable": _FICHE_NULLABLE,
    "md_etat_lieu_fiche_element": _FICHE_NULLABLE,
    "md_etat_lieu_fiche_description_location": _FICHE_NULLABLE,
    "md_etat_lieu_etatdeslieux": _FICHE_NULLABLE,
    "md_extranet_fiche_extranet": _FICHE_NULLABLE,
    "md_GED_fiche_classeur": _FICHE_NULLABLE,
    "md_finance_fiche_pret_immobilier": _FICHE_NULLABLE,
    "md_travaux_fiche_sinistre": _FICHE_NULLABLE,
    "md_travaux_fiche_ordre_service": _FICHE_NULLABLE,
    "md_travaux_fiche_dossier_travaux": _FICHE_NULLABLE,
    "md_travaux_fiche_type_travaux": _REFERENTIEL,
    "md_conformite_echeanceconformite": _FICHE_NULLABLE + " ; alertes calculées par tâche pour toutes les agences",
    "md_locative_fiche_location_locat": _REFERENTIEL + " ; " + _PORTAIL,
    "md_locative_fiche_bien_locative_locat": _REFERENTIEL + " ; " + _PORTAIL,
    "md_locative_type_bail": _REFERENTIEL,
    "md_locative_historiquebail": _REFERENTIEL,
    "md_locative_echeanceloyer": _PORTAIL + " ; relances et échéances calculées par tâche",
    "md_locative_mouvementloyer": _PORTAIL + " ; rapprochements par tâche",
    "md_locative_relanceloyer": "relances émises par tâche pour toutes les agences",
    "md_locative_depotbail": _PORTAIL,
    "md_locative_fiche_infos_proprietaire_extranet": _PORTAIL,
    "md_locative_fiche_infos_locataire_extranet": _PORTAIL,
    "md_locative_fiche_infos_contact_extranet": _PORTAIL,
    "md_locative_entreelocataire": _PORTAIL,
    "md_locative_accesexterne": "la table des jetons du portail : retrouver une ligne PAR JETON (sans agence connue) est l'objet même de la table",
}
