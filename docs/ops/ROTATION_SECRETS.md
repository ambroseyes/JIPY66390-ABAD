# SEC-04 : renouveler les secrets exposés dans l'historique Git

**Action humaine.** Elle ne peut pas être faite par l'assistant : elle demande vos comptes (messagerie, hébergeur, GitHub). Ce document donne l'ordre et les contrôles. Il ne contient **aucune valeur de secret** et ne doit jamais en contenir.

## Ce qui est exposé (vérifié sur le dépôt, valeurs non affichées)

| Élément | Où | Constat |
|---|---|---|
| Clé secrète Django | historique, `src/settings.py` (commits `f394eb6` à `33fad8e`, octobre 2022) | présente dans d'anciens commits ; le code actuel la lit dans `DJANGO_SECRET_KEY` (obligatoire hors développement) |
| Mot de passe du compte d'envoi d'e-mails | historique, mêmes fichiers | le code actuel lit `EMAIL_HOST_USER` et `EMAIL_HOST_PASSWORD` dans l'environnement |
| **Base de données SQLite** | ajoutée au commit `f394eb6`, retirée au suivi par `c1a954b` | **le fichier existe encore dans l'historique** ; il peut contenir des comptes (mots de passe hachés), des propriétaires, des documents : à traiter comme **données personnelles potentiellement réelles** |
| Dépôt | GitHub, **privé** | branches distantes : `master`, `chore/security-and-deps`, `security/phase1-isolation` ; retirer le secret du code ne le retire **pas** de l'historique |

Conséquence : tant que ces valeurs sont actives, quiconque obtient le dépôt (collaborateur, copie, sauvegarde, futur dépôt public) les obtient. La rotation les rend inutiles ; elle est préalable à toute démo ouverte à des tiers.

## Ordre à suivre

1. **Mot de passe de la messagerie (le plus exposé).** Dans le fournisseur du compte d'envoi : révoquer l'ancien mot de passe ou « mot de passe d'application », en créer un nouveau, vérifier dans le journal de connexions du compte qu'aucun accès inconnu n'a eu lieu. Si le même mot de passe sert ailleurs : le changer partout.
2. **Clé secrète Django.** En générer une nouvelle (50 caractères aléatoires minimum) avec un générateur local, la placer **uniquement** dans le gestionnaire de secrets ou l'environnement de l'hébergeur (`DJANGO_SECRET_KEY`), jamais dans un fichier suivi. Effet à annoncer : les sessions ouvertes, les jetons de réinitialisation de mot de passe et les liens signés en cours sont invalidés (tout le monde doit se reconnecter). Les invitations de l'application utilisent des jetons hachés en base : elles ne dépendent pas de cette clé.
3. **Comptes de la base SQLite historique.** **Réponse du propriétaire le 2026-11-24 : ce fichier ne contient que des données d'essai** (déclaré, non vérifié par l'assistant). Aucune information de personnes à faire. Si un mot de passe d'essai y sert aussi ailleurs, le changer ailleurs. Si une vraie donnée y apparaît un jour, reprendre cette étape.
4. **Clé de paiement conservée pour la démo (D8).** Elle est stockée en clair en base (SEC-06 partiel). Si c'est une vraie clé : la révoquer chez le prestataire de paiement et en créer une autre ; la démo n'utilise qu'une fausse clé.
5. **Purger l'historique (après 1 à 4, pas avant).** Réécrire l'historique (par exemple avec `git filter-repo`) pour retirer la base SQLite et les anciennes versions de `settings.py`, sur **toutes** les branches, puis pousser en forçant et demander à chaque collaborateur de recloner. La purge ne remplace pas la rotation : les copies existantes gardent les anciennes valeurs. **Ne rien forcer sans votre accord explicite** ; sauvegarder le dépôt avant.
6. **Rechercher d'autres secrets.** Lancer un détecteur sur tout l'historique (par exemple `gitleaks detect` ou `trufflehog git file://.`) et traiter chaque trouvaille comme ci-dessus.
7. **Prévenir la récidive.** Garder la règle de la CI (détection de secrets dans les nouvelles modifications), ne jamais coller de valeur dans un message de commit, un ticket ou une conversation.

## Contrôle de fin (à cocher par vous)

- [ ] Ancien mot de passe de messagerie refusé à la connexion
- [ ] Nouvelle clé Django en place sur la plateforme de démo, absente de tout fichier suivi
- [ ] Journal de connexions de la messagerie sans accès inconnu
- [x] Décision prise sur la base SQLite historique : données d'essai (déclaré le 2026-11-24)
- [ ] Historique purgé et recloné, ou décision écrite de ne pas purger
- [ ] Détecteur de secrets : zéro résultat actif

Tant que les cases ne sont pas cochées, SEC-04 reste **ouvert** dans `docs/audit/03_SECURITY_AUDIT.md` et la démo reste réservée à l'équipe.
