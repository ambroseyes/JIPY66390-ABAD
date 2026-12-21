# Rapport de consolidation

Dépôt `JIPY66390-ABAD`, branche `livraison/v2-premium`, HEAD `2c8973a`.

## Constat

Un répertoire local `abad-staging-v3` (aujourd'hui supprimé) a été comparé **fichier par fichier** à `git archive` du commit `a909aa0`. Résultat : **0 différence de contenu**. Les seules différences étaient des fichiers macOS (`.DS_Store` et `._*`).

Conclusion : ce répertoire n'était **pas une seconde application**, mais un export de transfert du même dépôt. Il n'y avait **rien à fusionner**, et rien n'a été fusionné.

Limite : cette comparaison a été faite par l'opérateur avant la rédaction de ce document. Elle n'a pas été rejouée ici (le répertoire n'existe plus).

## Application unique

- Une seule application Django : `src/settings.py`, `manage.py`, un seul `INSTALLED_APPS`.
- Aucun doublon de modèle d'utilisateur ni d'authentification : voir `docs/ARCHITECTURE_REFERENCE.md`.

## Références restantes à `abad-staging`

Recherche : `grep -rniE "abad.?staging|staging-v3|staging_v3" .` hors `.git`, `.venv`, `node_modules`, fichiers binaires exclus (`-I`). **Résultat : aucune occurrence** (21/12/2026, HEAD `2c8973a`). Il n'y a donc aucune référence à nettoyer.

## Fichiers non suivis

`git status` montre des fichiers non suivis à la racine (images, PDF, archives ZIP du kit de conception). Ils ne sont pas dans l'historique ; ce rapport ne les traite pas (commit `9247660` : « stop tracking working documents and archives accidentally added at the repository root »).

## Ce qui n'a pas été fait

Aucune fusion, aucune suppression de code, aucun déplacement de fichier.
