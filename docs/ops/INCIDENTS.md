# Procédures d'incident (projet, à valider par l'exploitant : D-SAAS-5)

Brouillon rédigé à partir de ce que le code fait réellement. **L'exploitant doit le relire, l'amender et le valider** : tant qu'il ne l'a pas fait, ce n'est pas une procédure officielle.
Principe commun : isoler, **conserver les journaux** (corrélés par `requete_id`), prévenir le responsable, restaurer si nécessaire, rédiger un compte rendu **sans reproche** (qu'a-t-on appris, pas qui a fait quoi).

## Gravités

| Gravité | Exemple | Délai de réaction proposé |
|---|---|---|
| 1 | Indisponibilité totale, fuite ou soupçon de fuite de données | immédiat |
| 2 | Une fonction majeure en panne (écrans financiers, connexion), données incorrectes | 1 heure ouvrée |
| 3 | Dégradation partielle, contournement possible | jour ouvré suivant |

## Première minute (toujours)

1. Noter l'heure et ce qui est vu (capture, `requete_id` de la page d'erreur si affiché).
2. `sh scripts/local.sh etat` : état des services et de `/readyz/`.
3. `sh scripts/local.sh logs app` puis `logs db` et `logs cache` : chercher `ERROR`. Les journaux ne contiennent ni mot de passe ni adresse de base (masquage vérifié par test).

## Pannes courantes et ce que l'application fait seule

| Symptôme | Ce que voit l'utilisateur | Cause probable | Action |
|---|---|---|---|
| Écrans en « momentanément indisponible » (503) | message lisible, `Retry-After: 30` | **PostgreSQL** injoignable | `logs db` ; redémarrer `db` ; rien n'a été modifié, les écritures refusées ne sont pas perdues à moitié |
| Même message, base saine | idem | **Redis** (sessions) injoignable | `logs cache` ; redémarrer `cache` ; `/readyz/` est à 503 tant qu'il ne répond pas |
| Page 500 générique | page du projet, sans trace | erreur applicative | relever le `requete_id`, `logs app`, ouvrir un correctif |
| Accès fermé (402) pour une agence | message sur l'essai terminé ou l'abonnement résilié | essai de 45 jours écoulé, ou résiliation | vérifier l'abonnement ; réactiver (`attribuer_abonnement` ou statut) si c'est une erreur |
| Paiement reçu, agence toujours fermée | idem | notification refusée (signature) ou statut suspendu/résilié | `logs app` : « notification de paiement refusée » ; un paiement ne rouvre pas une suspension : décision de l'exploitant |

## Fuite ou soupçon de fuite (gravité 1)

1. **Ne rien supprimer.** Conserver journaux, sauvegardes, conteneurs.
2. Couper l'accès si nécessaire : `sh scripts/local.sh arreter` (les données sont conservées).
3. Renouveler les secrets concernés (`docs/ops/ROTATION_SECRETS.md`) : secret Django, mots de passe de base, jeton de métriques, secret de notification de paiement, mot de passe Redis.
4. Déterminer le périmètre à partir du journal d'audit (qui, quoi, quand, agence).
5. Prévenir les personnes concernées et l'autorité compétente **dans les délais légaux** (RGPD : 72 h) : décision et rédaction à valider par un juriste.

## Restauration

Voir `docs/ops/SAUVEGARDE.md`. Restaurer dans une base **vide**, vérifier les comptages avant de basculer.

## Compte rendu (sans reproche)

Chronologie, impact (agences, données), cause, ce qui a bien fonctionné, ce qu'on change (test, alerte, procédure). Archiver avec les journaux.
