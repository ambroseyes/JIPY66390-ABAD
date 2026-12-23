# Ordre aléatoire des tests (TEST-09 / P0-08)

Question : la suite passe-t-elle quel que soit l'ordre ? Réponse mesurée le 2026-12-23 sur `livraison/v2-premium` (5628280), SQLite, sans `--parallel`, une suite à la fois.

## Graines jouées

| Graine | Avant correction | Après correction (suite complète, 3 996 tests) |
|---|---|---|
| 1 | 3 994 tests, 0 échec, 785 s | OK, 0 échec, 0 erreur, 1 133 s (machine chargée), 24 ignorés |
| 20261223 | 3 994 tests, 0 échec, 748 s | OK, 0 échec, 0 erreur, 850 s, 24 ignorés |
| 987654321 | 3 994 tests, **1 échec**, 764 s | OK, 0 échec, 0 erreur, 795 s, 24 ignorés |

## Défaut trouvé et corrigé

`tests.test_observabilite.ReadinessTests.test_not_ready_when_a_migration_is_pending` (graine 987654321) : réponse 200 au lieu de 503.

- Cause : `core/health.py` garde « toutes les migrations sont appliquées » pendant 10 s dans une variable de module (`_PRET_JUSQUA`). Un test précédent qui appelait `/readyz/` laissait cet état ; le test qui simule des migrations en attente passait alors à travers le cache. Seul l'ordre exposait le défaut (le code applicatif est correct : le cache est voulu en production).
- Correction : le lanceur de tests (`src/test_runner.py`) remet à zéro cet état avant chaque test, comme il vide déjà les caches Django. Garde : `tests/test_isolation_cache.py::SentinelleCacheDesMigrations` (échoue sans la remise à zéro). Aucune assertion affaiblie.

## Rejouer

- Rapide (~1 min, 157 tests, graine fixe 20261223) : `sh scripts/verifier_ordre_aleatoire.sh`
- Complet, trois graines (~15 min chacune) : `sh scripts/verifier_ordre_aleatoire.sh complet` ; une graine : `... complet 987654321`
- À la main : `DJANGO_DEBUG=true python manage.py test tests --shuffle <graine>` ; Django affiche « Using shuffle seed ». Pour un échec : relancer le test seul avec la même graine.

## Ce que la preuve ne couvre pas

- Trois graines sur un nombre astronomique d'ordres : une absence d'échec n'est pas une preuve d'indépendance. Rejouer d'autres graines régulièrement.
- SQLite seulement ; PostgreSQL (verrous, séquences, transactions) est à rejouer (P0-16).
- Sans `--parallel` et sans `--reverse` (non joués).
- Le mélange de Django garde les `TestCase` avant les `TransactionTestCase` : le mélange se fait dans chaque groupe, pas entre groupes.
- Le sous-ensemble rapide ne remplace pas la suite complète.
- 24 tests ignorés (`skip`) dans chaque exécution, non examinés ici.
