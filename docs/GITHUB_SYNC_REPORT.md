# Synchronisation GitHub

Dépôt distant : `https://github.com/ambroseyes/JIPY66390-ABAD.git` (`origin`). Constats par `git ls-remote --heads origin` et `gh`, 21/12/2026.

## Branches poussées

| Branche distante | Commit distant | Constat |
|---|---|---|
| `livraison/v2-premium` | `2c8973a` | Égal au HEAD local |
| `fix/login-button-and-lint` | `2c8973a` | Égal au HEAD local |

Rapporté par l'opérateur : poussées le 21/12/2026 en simple avance (`ff6236d..2c8973a`), sans force. `ff6236d` est ancêtre de HEAD (vérifié). Que le push ait été sans force n'est pas lisible dans l'état actuel : seule l'ascendance de `ff6236d` l'est.

## Branche par défaut

La branche par défaut est **`master`**, il n'existe pas de branche `main` (`gh repo view` : `defaultBranchRef = master`). `master` est à `bffdef4`, « Merge pull request #89 from ambroseyes/livraison/v2-premium » (17:21 +0100 le 21/12/2026), dont la tête est `ff6236d`.

- `master` **n'a pas reçu `2c8973a`** : 30 commits de HEAD ne sont pas dans `master`, `master` a 1 commit absent de HEAD (le merge).
- L'affirmation « `main` non touché » est exacte au sens littéral (aucune branche `main`), mais la branche par défaut `master` a bien été modifiée par le merge de la PR #89 **avant** le push de `2c8973a`. Ce rapport ne dit pas qui a fusionné ni sous quelle décision.

## Pull requests

`gh pr list --state open` : liste vide (**aucune PR ouverte**). La PR #89 est `MERGED` (`mergedAt 2026-12-21T16:21:27Z`, tête `ff6236d`, base `master`). Le dépôt compte 88 références `refs/pull/*/head` (PR passées).

## Fichiers volumineux et secrets

Vérifié par `git ls-files` (1443 fichiers suivis) :

- Aucun fichier suivi de plus de 5 Mo.
- Aucun `.DS_Store` ni `._*` suivi.
- Aucun nom de fichier du type `.env`, `*.pem`, `*.key`, `id_rsa`, `credentials`. Correspondances du motif `secret` : `docs/ops/ROTATION_SECRETS.md` (documentation) ; `.env.example` est suivi et ne contient que des variables vides ou des exemples (lecture rapide des valeurs de 12 caractères ou plus, aucune clé réelle repérée).
- **Limite** : ce contrôle porte sur les **noms** de fichiers et leur taille, pas sur une recherche de secrets dans le contenu ni dans l'historique. `docs/ops/DEMO_DEPLOIEMENT.md` indique d'ailleurs que d'anciens secrets sont dans l'historique (SEC-04, rotation ouverte). Aucun scan d'historique n'a été fait ici.

## Non synchronisé

Fichiers non suivis à la racine (images, PDF, ZIP) : non poussés, volontairement. Aucune autre synchronisation n'est revendiquée.
