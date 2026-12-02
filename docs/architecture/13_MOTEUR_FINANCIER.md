# 13 — Moteur financier (FIN-1 livré, FIN-2 à décider)

Aucune conformité réglementaire ou comptable n'est affirmée ici : plan comptable, TVA, mandats de gestion et obligations de la loi Hoguet doivent être validés par un professionnel avant tout usage comptable réel.

## Audit de l'existant (constats vérifiés dans le code)

| Sujet | État | Écart |
|---|---|---|
| Types monétaires | `DecimalField` partout ; un seul `float()` dans `core/maintenance.py` (statistique, pas un montant stocké) | aucun sur les montants |
| Loyers | échéancier généré (`md_locative/loyers.py`), contraintes en base (montant ≥ 0, pas de trop-perçu, total = détail) | — |
| Règlements | un **cumul** `montant_regle` seul, sans historique | pas de preuve, pas d'idempotence, annulation = remise à zéro |
| Écritures | `OPERATION_DIVERSE` : une ligne à sens unique (débit OU crédit), sans équilibre, sans période, sans clôture | pas de partie double |
| Prêts | `FICHE_PRET_IMMOBILIER` / `FICHE_ECHEANCE` décimaux | hors périmètre FIN-1 |
| Rapprochement bancaire, factures, devis, budgets, commissions | absents du modèle financier | à cadrer avec un besoin réel |

## FIN-1 (livré) — journal des règlements de loyer

- `MouvementLoyer` : ligne **immuable** (ni `save` après création, ni `delete`, ni `update`/`delete` en masse). Règlement (+) ou annulation (−), clé d'idempotence unique par échéance, contraintes en base (montant > 0, sens connu, seule une annulation en annule une autre).
- `md_locative/reglements.py` : `enregistrer_reglement`, `annuler_reglement`, `annuler_cumul`, `rapprocher`, `releve`. Toute écriture : transaction atomique, verrou de ligne sur l'échéance, cumul mis à jour dans la même transaction.
- Refusés avec motif, sans arrondi silencieux : flottant, texte, NaN/infini, zéro, négatif, plus de deux décimales, trop-perçu, date future, clé absente, rejeu d'une clé avec un autre montant.
- Rejeu d'une même clé et d'un même montant : renvoie le mouvement existant, ne règle pas deux fois (l'écran génère la clé à l'affichage).
- Une annulation garde la date du règlement annulé (la période reste cohérente) ; un règlement n'est annulable qu'une fois ; une annulation ne s'annule pas.
- Le **solde antérieur au journal** n'est jamais reconstitué : `rapprocher` le classe `anterieur` ; un cumul qui contredit des lignes existantes est un `ecart` à examiner. `rapprocher` ne corrige rien.
- `releve(debut, fin)` : encaissé, annulé, net, et exactement les lignes qui les composent (chaque chiffre est explicable).
- L'audit existant (`Action.REGLEMENT_LOYER`) reste ; il porte désormais l'identifiant du mouvement.

### Limites connues
- Un cumul antérieur au journal **plus** des règlements journalisés est classé `ecart` (prudent), pas `anterieur`.
- Le verrou de ligne n'est exercé que sur PostgreSQL ; le test de concurrence est ignoré sous SQLite (exécuté en CI).
- Aucun écran de relevé ni de rapprochement n'est encore branché : seuls les services existent.
- Gestion des pannes de base : `reglements.py` laisse volontairement remonter `DatabaseError` (la transaction est alors annulée, rien n'est à moitié écrit) ; la journalisation et le message à l'utilisateur sont faits à la frontière, dans les deux vues d'écriture, avec un test de panne injectée chacune. `rapprocher` et `releve` (lectures) n'ont pas encore d'appelant : l'écran qui les appellera devra reprendre le même traitement et le même test de panne. Le grand livre (`md_cptable/grand_livre.py`) et les abonnements (`abonnements/services.py`) traduisent eux-mêmes une panne de base en erreur métier lisible via `core/pannes.py` (journalisée, sans détail technique), testé dans `tests/test_pannes_services.py`.

## FIN-2 (à décider) — partie double

Proposition, non construite : `Journal`, `Periode` (ouverte/clôturée), `Ecriture` (immuable, équilibrée), `LigneEcriture` (compte, débit, crédit), correction par **extourne** (écriture inverse liée), pièce justificative, clôture qui refuse toute écriture datée dans une période close. Décisions requises : plan comptable applicable (le modèle `FICHE_COMPTE_COMPTABLE` existe, sans règle), traitement des fonds des propriétaires (compte mandant), et si les règlements FIN-1 doivent générer des écritures automatiquement (recommandé : oui, par événement, jamais par l'IA).
