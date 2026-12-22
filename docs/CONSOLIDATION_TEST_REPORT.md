# Rapport de tests de la consolidation

| Exécution | Commit | Résultat | Remarque |
|---|---|---|---|
| Suite complète | `e924999` | **3804 tests OK** | Chiffre rapporté par l'opérateur ; le journal complet n'est pas dans le dépôt. |
| Suite complète | `2c8973a` (HEAD) | **Inconnu** : exécution en cours à la rédaction | Écart avec `e924999` : le seul commit `2c8973a` (boutons fournisseurs sur les pages d'inscription, test `tests/test_inscription_federee_boutons.py`, 3 tests). |
| Recette réelle, serveur 192.168.88.148, 21/12/2026 | déployé à `2c8973a` | Trois inscriptions → connexion → espace → compte : HTTP 200 ; accueil « premiers pas » | Constat de l'opérateur, sans journal dans le dépôt. |
| PostgreSQL | — | Non exécuté | Tests sous SQLite. |
| Couverture, `scripts/ci.sh` | — | Non rapportés | — |
| Recette visuelle navigateur | — | Non faite | Voir `docs/livraison/RECETTE.md`. |

Aucun test n'a été lancé pour rédiger ce rapport. Les tests de fournisseurs d'identité utilisent un fournisseur factice signé (`tests/support_identites.py`) : ils ne prouvent rien contre les vrais Google, Microsoft, Apple.
