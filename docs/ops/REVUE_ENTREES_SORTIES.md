# Revue consolidée des entrées-sorties et de leur gestion d'erreur (2026-12-01)

Périmètre : le code livré ajouté ou modifié pendant cette série d'incréments (`core/`, `md_conformite/`, `annonces/`, `scripts/ci.sh`). Preuves : **[V]** exécuté (test ou analyse) ; **[R]** relevé par lecture seule.

## 1. Constat d'ensemble

Le code Python livré ne fait **aucune entrée-sortie de fichier, de réseau ni de sous-processus** et n'utilise ni `eval`, ni `exec`, ni `|safe` [V : analyse de 39 fichiers de production, puis de 713 fichiers du dépôt pour les secrets]. Son seul accès extérieur est la **base de données**. Deux blocs `except Exception` seulement, tous deux voulus, commentés et annotés pour le lint.

## 2. Écritures en base

| Code | Si la base échoue | Preuve |
|---|---|---|
| publication d'un événement (`core/evenements.publier`) | refus hors transaction ; une transaction annulée ne laisse aucun événement | `test_evenements`, `test_pannes_base` |
| livraison aux abonnés (`distribuer`) | un abonné en échec est isolé, ses écritures annulées, seule la classe de l'erreur est notée, jamais son message | `test_evenements`, `test_pannes_base` (faute SQL réelle) |
| transition d'état (`core/machine.effectuer_transition`) | verrou, état et événement dans une seule transaction : tout ou rien ; une panne au verrou ou à l'enregistrement ne change rien et ne publie rien | `test_machine_etats`, `test_pannes_base` |
| réglage d'autonomie (`regler_niveau`) | réglage et entrée de journal ensemble, ou aucun | `test_autonomie_politique`, `test_pannes_base` |
| création et exécution des tâches (`core/taches`) | création idempotente ; panne à la clôture : tâche restée « en cours », récupérée puis rejouée (au moins une fois) | `test_taches`, `test_pannes_base` |
| annonce des échéances (`detecter_echeances`) | aucune annonce partielle ; la reprise rattrape sans doublon | `test_pannes_base` |
| trois commandes de gestion | l'erreur de base remonte, sortie non nulle, volontairement | `test_pannes_base` |
| synchronisation du catalogue de permissions | sans effet tant que les tables n'existent pas (retour arrière de migration) | `test_permissions_iam` |

## 3. Lectures en base

| Code | Comportement | Preuve |
|---|---|---|
| 14 services de lecture (graphe, recherche, qualité, maintenance, relations) | une panne remonte ; **jamais transformée en résultat vide ou rassurant** | `test_pannes_lectures` |
| quatre écrans du graphe | page d'erreur 500 du projet, sans détail technique | `test_pannes_lectures` |
| accueil, aperçu chiffré | l'aperçu se dégrade (message visible, erreur journalisée) sans priver l'accueil de ses actions urgentes ; seule une erreur de base est absorbée, un défaut de programmation remonte | `test_pannes_ui` |
| menu | panne = page d'erreur 500 sans détail ; un visiteur ne déclenche aucune lecture | `test_pannes_ui` |

## 4. Script de CI (`scripts/ci.sh`)

Création du dossier de rapports : échec nommé avec le dossier et la variable à changer. Seuil de couverture et production des rapports : deux échecs distincts, jamais confondus, code de sortie du seuil conservé. Prouvé par l'exécution du vrai script avec un interpréteur factice [V : `tests/test_ci_contract.py`].

## 5. Limites connues (non éprouvées)

- **Aucune panne réelle de PostgreSQL** : toutes les fautes sont injectées sur SQLite.
- Une action à effet externe peut être **jouée deux fois** après une panne à la clôture : elle doit être idempotente.
- Le journal du serveur peut contenir le texte d'une erreur de base ; il n'atteint jamais une page.
- Les secrets de l'historique Git ne sont pas révoqués (REQ-DEC-18) : l'analyse des secrets porte sur l'arbre de travail, pas sur l'historique.

## 6. Historique de méthode

Des scripts de contrôle jetables (hors dépôt, supprimés) ont temporairement modifié des fichiers sources pour vérifier que les tests détectent les défauts. La première version n'avait pas de contrôle préalable et a laissé quatre fichiers modifiés ; l'incident a été signalé et réparé, et les versions suivantes vérifiaient des sommes de contrôle et restauraient dans un bloc `finally`. Ces scripts n'existent plus. L'état du dépôt est établi par la suite de tests complète et par un manifeste d'empreintes des fichiers modifiés.
