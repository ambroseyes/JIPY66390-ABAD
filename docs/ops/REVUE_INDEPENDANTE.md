# Revue indépendante du chantier (finance, SaaS, performance)

**Relecteur :** un agent distinct de celui qui a écrit le code, en lecture seule (il n'a modifié aucun fichier). Périmètre : tout ce qui a changé depuis `215e9c2`, la sécurité d'abord.
**Verdict global : PASS WITH WARNINGS.** Aucun problème critique ni élevé. Le relecteur a lancé les tests des modules nouveaux (91 tests, OK) et le contrôle des migrations ; la CI complète a été relancée après les corrections (voir la fin).

## Verdict par domaine

| Domaine | Verdict |
|---|---|
| `core/scope.py` (périmètre d'agence en sous-requête) | **PASS** — SQL examinée : un utilisateur sans agence ne voit que lui, un anonyme rien, aucun doublon (`Membre.user` est un OneToOne), aucune fuite entre agences |
| Grand livre (`md_cptable`) | PASS WITH WARNINGS |
| Règlements de loyer | PASS WITH WARNINGS |
| Abonnements, politiques, invitations | PASS WITH WARNINGS |
| Santé, journaux, métriques, observabilité | PASS WITH WARNINGS |
| `core/immuable.py` | **PASS** — `update`, `delete`, `save` sur une ligne existante et les opérations en masse sont refusés |
| Réparation de la fusion | PASS WITH WARNINGS (un test affaibli, rétabli) |

## Constats et suites

| # | Gravité | Constat | Suite |
|---|---|---|---|
| 1 | MOYEN | `extourner` ne verrouillait pas le journal : deux extournes simultanées pouvaient calculer le même numéro | **Corrigé** : même verrou que `passer_ecriture` ; test de continuité de numérotation |
| 2 | MOYEN | Le rejeu d'une écriture comparait seulement le total des débits | **Corrigé** : comparaison ligne par ligne (comptes, montants, libellé) ; tests |
| 3 | MOYEN | La vue répondait « déjà enregistré » à une clé rejouée avec un autre montant (faux succès) ; clé client non bornée | **Corrigé** : rejeu accepté seulement à montant identique, sinon erreur ; clé démesurée remplacée ; tests |
| 4 | MOYEN | La réparation de fusion avait affaibli un test (nettoyage des caractères de contrôle) | **Corrigé** : les quatre assertions sont rétablies et passent (le nettoyage fonctionne réellement) |
| 5 | MOYEN | Quota non verrouillé : deux invitations simultanées à la limite peuvent passer ; l'ordre quota/révocation refuse à tort une ré-invitation à la limite | Dette **D-SAAS-10** |
| 6 | MOYEN | Le grand livre n'est branché à aucun écran, ni aux règlements | Connu : **D-FIN-3** et **D-FIN-6** |
| 7 | BAS | `annuler_reglement`, `enregistrer_reglement`, `annuler_cumul` faisaient confiance à l'appelant pour le périmètre d'agence | **Corrigé** : les services vérifient le périmètre de l'auteur (« introuvable » sinon) ; test inter-agences |
| 8 | BAS | `ouvrir_periode` : chevauchement vérifié sans verrou | Dette **D-FIN-9** |
| 9 | BAS | `/readyz/` recalcule le plan de migrations à chaque appel anonyme | Dette **D-SAAS-11** (mise en cache de quelques secondes) |
| 10 | BAS | Masquage des secrets dans les journaux par nom de champ de premier niveau seulement | Dette **D-SAAS-12** (la structure JSON empêche déjà l'injection de journal) |
| 11 | BAS | `makemigrations --check` signale une migration du paquet Django `auth` | Sans lien avec le projet (version de Django) |
| 12 | BAS | Un abonnement résilié bloque aussi les écrans `core.*` en lecture, donc un futur export | Voulu ; l'export avant suppression est la dette **D-SAAS-6** |

Les constats 1, 2 et 5 viennent de la lecture du code et n'ont pas été reproduits par exécution (SQLite ne montre pas les verrous) : la correction du constat 1 est vérifiée seulement par la continuité de la numérotation ; la preuve de concurrence demande PostgreSQL (**D-QA-2**).
