"""Navigation organisée autour des activités de l'utilisateur, pas autour des modèles de données (UI-1).

Six groupes d'activité et trois liens d'usage (compte, équipe pour le gérant, aide). Les écrans du groupe actif s'imbriquent sous lui dans la barre
latérale quand il en compte plusieurs. La structure est une donnée : elle se teste, et `CLES_CONNUES` permet de vérifier qu'aucun écran n'utilise une clé de menu
qui n'existe pas (un tel écran n'aurait aucun repère actif).
"""
from dataclasses import dataclass

from core.autorisation import peut
from core.catalogue import EQUIPE_GERER


@dataclass(frozen=True)
class Entree:
    cle: str
    libelle: str
    url_name: str
    icone: str = ""         # identifiant Façades 2.0 (static/xxl-icons) de l'écran, affiché dans le sous-menu du groupe actif


@dataclass(frozen=True)
class Groupe:
    cle: str
    libelle: str
    url_name: str
    entrees: tuple = ()
    icone: str = ""


GROUPES = (
    Groupe("accueil", "Tableau de bord", "index_annones", icone="tableau"),
    Groupe("location", "Location", "index_reg", (
        Entree("mandats", "Mandats", "index_reg", "signature"), Entree("baux", "Baux", "liste_baux", "bail"),
        Entree("locataires", "Locataires", "liste_locataires", "locataire"), Entree("biens", "Biens", "liste_biens", "maison"), Entree("types_bail", "Types de bail", "liste_types_bail", "reglages"), Entree("lieux", "Lieux", "liste_lieux", "carte"), Entree("tresorerie_location", "Trésorerie prévisionnelle", "tresorerie_previsionnelle", "loyer"), Entree("relances", "Relances de loyers", "liste_relances", "impayes"), Entree("proprietaires", "Espace propriétaires", "index_EXTRANET", "extranet")), icone="cles"),
    Groupe("travaux", "Travaux", "index_TRAVAUX", (Entree("travaux", "Travaux", "index_TRAVAUX", "travaux"), Entree("types_travaux", "Types de travaux", "liste_types_travaux", "types-travaux")), icone="travaux"),
    Groupe("finance", "Finance", "list_prets", (Entree("prets", "Prêts", "list_prets", "banque"), Entree("comptabilite", "Comptabilité", "index_md_comptable", "comptabilite"), Entree("tresorerie", "Trésorerie prévisionnelle", "tresorerie_previsionnelle", "loyer"), Entree("reglements", "Relevé des règlements", "releve_reglements", "paiement"), Entree("rapprochement", "Rapprochement", "rapprochement_reglements", "rapprochement"), Entree("rentabilite", "Variation de rentabilité", "variation_rentabilite", "loyer"), Entree("simulation_portefeuille", "Simuler un portefeuille", "simulation_portefeuille", "banque")), icone="banque"),
    Groupe("conformite_documents", "Conformité et documents", "liste_echeances_conformite", (
        Entree("conformite", "Conformité", "liste_echeances_conformite", "conformite"), Entree("documents", "Documents", "index_GED", "dossier")), icone="conformite"),
    Groupe("analyse", "Analyse", "graphe_recherche", (
        Entree("recherche", "Recherche", "graphe_recherche", "rechercher"), Entree("qualite", "Qualité des données", "graphe_qualite", "valider"),
        Entree("contexte", "Recherches ciblées", "graphe_contexte", "filtre"), Entree("maintenance", "Maintenance", "maintenance_tableau", "historique"), Entree("taches", "Tâches", "taches_liste", "automatisation")), icone="analyse"),
)
UTILITAIRES = (Entree("compte", "Mon compte", "accounts_mon_compte", "utilisateur"), Entree("equipe", "Équipe", "equipe_membres", "equipe"),
               Entree("aide", "Aide", "aide", "aide"))
CLES_CONNUES = frozenset({"accueil"} | {entree.cle for groupe in GROUPES for entree in groupe.entrees} | {utilitaire.cle for utilitaire in UTILITAIRES})


@dataclass(frozen=True)
class Navigation:
    groupes: tuple          # ((groupe, actif), …)
    utilitaires: tuple      # ((entrée, actif), …), l'équipe seulement pour qui peut la gérer
    secondaire: tuple       # ((entrée, active), …) du groupe actif, vide s'il n'a qu'un écran
    groupe_actif: object
    entree_active: object
    agence: str = ""        # nom de l'agence du membre (vide s'il n'en a pas)


def _groupe_de(cle):
    for groupe in GROUPES:
        if groupe.cle == cle or any(entree.cle == cle for entree in groupe.entrees):
            return groupe
    return None


def construire_navigation(user, nav_actif):
    """La navigation de `user` avec l'écran `nav_actif` repéré. Aucun repère actif si la clé est absente ou inconnue."""
    groupe_actif = _groupe_de(nav_actif)
    entree_active = next((entree for entree in groupe_actif.entrees if entree.cle == nav_actif), None) if groupe_actif else None
    utilitaires = tuple((utilitaire, utilitaire.cle == nav_actif) for utilitaire in UTILITAIRES if utilitaire.cle != "equipe" or peut(user, EQUIPE_GERER))
    secondaire = tuple((entree, entree == entree_active) for entree in groupe_actif.entrees) if groupe_actif and len(groupe_actif.entrees) > 1 else ()
    membre = getattr(user, "membre", None)
    agence = membre.organisation.nom if membre is not None and membre.organisation_id else ""
    return Navigation(groupes=tuple((groupe, groupe == groupe_actif) for groupe in GROUPES), utilitaires=utilitaires, secondaire=secondaire,
                      groupe_actif=groupe_actif, entree_active=entree_active, agence=agence)


@dataclass(frozen=True)
class NavigationLocale:
    """Barre de navigation d'un module, affichée dans la page (balise `{% navigation_locale %}`). Donnée : elle se teste comme la navigation principale."""
    cle: str
    libelle: str            # nom accessible de la barre (aria-label)
    entrees: tuple          # Entree(cle de l'écran, libellé, nom de l'URL sans argument)


NAVIGATIONS_LOCALES = {
    "comptabilite": NavigationLocale("comptabilite", "Comptabilité : écrans", (
        Entree("classes", "Classes comptables", "list_classe_comptable"), Entree("comptes", "Comptes comptables", "list_cpt_comptable"),
        Entree("types", "Types de comptabilité", "list_typCpt_comptable"), Entree("journaux", "Journaux comptables", "list_journalCpt_comptable"),
        Entree("od", "Opérations diverses", "list_ODCpt_comptable"), Entree("api", "APIs de paiement bancaire", "list_APIs"))),
    "extranet": NavigationLocale("extranet", "Espace propriétaires : écrans", (
        Entree("extranets", "Extranets", "list_extranet"), Entree("inscriptions", "Inscriptions des propriétaires", "inscription_extranet"))),
}

