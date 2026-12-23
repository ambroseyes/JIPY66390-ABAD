# 21 — Historique Git et secrets (SEC-17)

Périmètre : 162 références (97 branches locales, 65 distantes), 0 tag, 0 remisage, objets inaccessibles (`git fsck`), 596 commits. Outil : `scripts/balayage_secrets.py --history` (local, sans réseau, empreintes seulement). Aucune valeur ci-dessous.

## Constats (tous introduits au commit racine f394eb6, octobre 2022 ; présents dans les 162 références)
| ID | Type | Emplacement | Empreinte | Statut |
|---|---|---|---|---|
| SEC17-01 | Clé secrète Django littérale | src/settings.py:7 (retirée en c1a954b) | 75d08595 | PARTIALLY FIXED |
| SEC17-02 | Mot de passe SMTP littéral (Gmail) | src/settings.py:53 | 493c37bd | BLOCKED |
| SEC17-02b | Mot de passe en commentaire | src/settings.py:58 | efc5c9cc | BLOCKED |
| SEC17-03 | Base SQLite suivie (12 commits) | db.sqlite3 | chemin 658d6304 | NOT VERIFIED |
| faux positif | Mot de passe fictif de fixture | tests/test_csrf.py:46 | 1118a418 | décision écrite (liste des connus) |

Pour chaque secret : environnements concernés = développement 2022 et tout déploiement ayant réutilisé la valeur ; services dépendants = signatures Django (sessions, jetons de réinitialisation) et compte SMTP d'envoi ; procédure de révocation et rotation : `runbooks/rotation_secrets.md` (rien n'a été touché en production). Base SQLite : comptage seul (1 utilisateur, quelques lignes comptables/GED), contenu non lu ; le propriétaire déclare des données d'essai (non vérifié).

Le code actuel ne contient plus ces valeurs (balayage de l'arbre : 0). Une branche `backup/avant-reecriture-historique` conserve l'ancien historique : toute purge doit la couvrir. Aucune réécriture d'historique n'a été faite.

## Prévention (SEC17-04) — FIXED AND VERIFIED
- `.githooks/pre-commit` (activation : `git config core.hooksPath .githooks`) : refusé sur une clé AWS fabriquée à l'exécution (exit 1), accepté sur un diff propre (vérifié).
- Job CI `secrets` (`.github/workflows/ci.yml`) : balayage de l'arbre et des lignes ajoutées depuis la base. Aucun seuil existant abaissé.
- Test réexécutable : `tests/test_balayage_secrets.py` (11 tests : diff indexé, URL à mot de passe, clé PEM, placeholders acceptés, secret retiré puis retrouvé dans l'historique, fichier supprimé sur autre branche, commit racine, diff contre une base, régression de faux négatifs, arbre courant propre). Aucune valeur dans la sortie (vérifié par assertion).
- RED/GREEN : le balayage a d'abord manqué la clé de settings.py (1 constat sur 6 attendus, remplissage `$b` pris pour une variable) ; test de régression `FauxNegatifsTests` échoue (RED) avec l'ancienne expression, passe (GREEN) avec la correction. Les autres tests du balayage ont été écrits après l'outil : pas de RED antérieur à eux.
