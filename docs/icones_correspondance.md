# Icônes XXL-Lockimmo : correspondance écran → identifiant

Source unique : `design/xxl-icons/icons.txt` → `node build.cjs` (lancé depuis `design/xxl-icons/`) génère `static/xxl-icons/{clair,sombre,mono}/`, `sprite.svg`, `catalogue.json`, `planche.svg`, `Galerie.html`.
`core/icones.py` lit les tracés des SVG `mono` : `{% icone "id" "classe" %}` et `{% include "xxl_icon.html" with icon="id" size=24 variant="mono" only %}` partagent donc les mêmes tracés.

Règles : 24 px par défaut, bouton 44 px, icône adjacente à du texte = décorative (`aria-hidden`), icône seule = `label=` (composant) ou texte masqué (barre latérale). Thème dynamique : `mono` + `currentColor` (balise `{% icone %}` ou sprite local).

| Écran / rôle / action | Ancien identifiant | Identifiant catalogue | Statut |
|---|---|---|---|
| Logo de marque (barre latérale, accès) | `marque` | — (reste distinct) | inchangé |
| Navigation : Tableau de bord | `accueil` (alias) | `tableau` | alias |
| Navigation : Location (mandats, baux, locataires) | `location` (alias) | `cles` | alias |
| Navigation : Travaux | `travaux` | `travaux` | identique |
| Navigation : Finance | `finance` (alias) | `banque` | alias |
| Navigation : Conformité et documents | `conformite` | `conformite` | identique |
| Navigation : Analyse | `analyse` | `analyse` | identique |
| Utilitaire : Mon compte | `compte` (alias) | `utilisateur` | **nouveau** |
| Utilitaire : Équipe | `equipe` | `equipe` | **nouveau** |
| Utilitaire : Aide | `aide` | `aide` | identique |
| Menu mobile | `menu` | `menu` | identique |
| Fermer le menu | `fermer` | `fermer` | identique |
| Réduire la barre latérale | `reduire` | `reduire` | **nouveau** |
| Recherche globale | `recherche` (alias) | `rechercher` | alias |
| Biens | — | `maison` | disponible |
| Baux | — | `bail` | disponible |
| Paiements / loyers / quittances / impayés | — | `paiement`, `loyer`, `quittance`, `impayes` | disponible |
| Locataires / propriétaires | — | `locataire`, `proprietaire` | disponible |
| Lieux (adresses, localisation) | — | `lieux` | **nouveau** |
| Types de travaux (référentiel) | — | `types-travaux` | **nouveau** |
| Agence (écrans rattachés à une agence) | — | `agence` | **nouveau** |
| Changer d'agence | — | `changer-agence` | **nouveau** |
| Mes agences / rejoindre une agence | — | `agence` | à poser par l'agent des écrans |
| Actions : ajouter, modifier, supprimer, valider, filtrer, télécharger, importer, voir, retour, suivant | — | `ajouter`, `modifier`, `supprimer`, `valider`, `filtre`, `telecharger`, `importer`, `voir`, `retour`, `suivant` | disponible |

Lacunes comblées : `lieux`, `types-travaux`, `utilisateur`, `equipe`, `agence`, `changer-agence`, `reduire` (famille « Organisation » pour les quatre derniers hors `reduire`, famille « Navigation » pour `reduire`).
