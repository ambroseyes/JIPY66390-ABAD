# Plan de rotation des secrets exposés dans l'historique (préparé, non exécuté)

Aucune action de production n'a été faite. Chaque étape demande une autorisation et des comptes que l'agent n'a pas. Ne jamais écrire de valeur dans un ticket, un journal ou ce fichier. Complète `docs/ops/ROTATION_SECRETS.md`.

| Ordre | Secret (empreinte) | Service dépendant | Révocation | Rotation | Impact | Autorisation requise |
|---|---|---|---|---|---|---|
| 1 | Mot de passe SMTP (deux occurrences ; empreinte à conserver hors dépôt par le propriétaire) | envoi d'e-mails (invitations, réinitialisation) | révoquer le mot de passe / mot de passe d'application chez le fournisseur ; contrôler le journal de connexions | nouveau mot de passe d'application, uniquement dans l'environnement de l'hébergeur | e-mails interrompus entre révocation et déploiement | propriétaire du compte |
| 2 | Clé secrète Django (empreinte à conserver hors dépôt par le propriétaire ; déjà refusée au démarrage via `src/empreintes_compromises.txt`) | sessions, jetons de réinitialisation, liens signés | n/a (invalidation par changement) | `python -c "import secrets; print(secrets.token_urlsafe(64))"` en local, stockée dans le gestionnaire de secrets ; ≥ 50 caractères exigés au démarrage | tous les utilisateurs sont déconnectés ; jetons en cours invalidés | propriétaire, fenêtre de déploiement |
| 3 | Base SQLite historique (db.sqlite3) | aucun (non utilisée) | vérifier que les comptes d'essai n'existent pas ailleurs | changer tout mot de passe réutilisé | nul | propriétaire |
| 4 | Purge de l'historique | toutes les copies | aucune | `git filter-repo` sur toutes les références, y compris `backup/avant-reecriture-historique`, après 1 à 3 | force push, reclonage obligatoire | **décision écrite du propriétaire** ; sauvegarde préalable |

Contrôles de fin : ancien mot de passe SMTP refusé ; nouvelle clé absente de tout fichier suivi (`scripts/balayage_secrets.py --tree`) ; `--history` relancé après purge : 0 constat ; démarrage de production réussi avec les nouvelles valeurs.
