# Fiche de validation pour l'expert-comptable (D-FIN-1, D-FIN-2, D-FIN-4, D-FIN-5)

Cette fiche **n'affirme aucune conformité**. Elle expose ce que le logiciel fait aujourd'hui et pose les questions auxquelles seul un professionnel peut répondre. Le moteur financier est décrit dans `docs/architecture/13_MOTEUR_FINANCIER.md`.

## 1. Ce que fait le logiciel (vérifiable)

- **Partie double** : une écriture est refusée si débit et crédit ne s'égalent pas ; la balance affiche si elle est équilibrée.
- **Journaux et périodes** : on passe une écriture dans un journal, dans une période **ouverte**. Une période clôturée refuse toute nouvelle écriture.
- **Immuabilité** : une écriture passée ne se modifie ni ne se supprime. On corrige par **extourne** (écriture inverse, liée à l'originale, avec motif), passée dans une période ouverte.
- **Idempotence** : un même règlement de loyer n'est pas journalisé deux fois.
- **Isolement** : une agence ne voit jamais le grand livre d'une autre.
- **Droits** : lire, écrire et clôturer sont des permissions distinctes.

## 2. Questions pour l'expert-comptable

| N° | Question | Proposition de travail (à confirmer ou corriger) |
|---|---|---|
| D-FIN-1 | Le plan comptable livré convient-il à une agence immobilière (gestion locative, syndic, transaction) ? Les règles de clôture sont-elles suffisantes ? | Partir du plan comptable général, avec les comptes de tiers propres au métier ; validation d'une liste de comptes par type d'activité |
| D-FIN-2 | Comment traiter les fonds des propriétaires encaissés par l'agence ? | Un compte de tiers distinct **par mandant**, jamais mélangé au compte de l'agence ; état de rapprochement avec le compte bancaire dédié |
| D-FIN-4 | Quand une période clôturée peut-elle être rouverte ? | **Jamais en principe** : correction par extourne dans la période ouverte. Exception à valider : réouverture par le gérant, motif obligatoire, tracée au journal d'audit, **tant que l'exercice n'est pas déposé**. Le logiciel ne rouvre aujourd'hui **aucune** période |
| D-FIN-5 | Un justificatif doit-il être obligatoire ? | Avertir d'abord sans bloquer (liste des écritures sans pièce). Rendre obligatoire au-dessus d'un seuil ou pour les achats et travaux, **seuil à fixer**. Aujourd'hui : une référence texte facultative |
| D-FIN-8 | Reprise d'ouverture : comment reprendre les cumuls antérieurs au journal ? | Une écriture d'à-nouveaux par compte, validée par l'expert ; en attendant, tout cumul antérieur est classé « écart » (prudence) |

## 3. Ce que la validation débloque

D-FIN-3 (écritures automatiques depuis les règlements de loyer) ne sera construite **qu'après** les réponses aux questions D-FIN-1 et D-FIN-2. D-FIN-7 (rapprochement bancaire, factures, devis, budgets, commissions, dépôts de garantie) demande d'abord de parler à deux ou trois agences réelles pour cadrer le besoin.

## 4. Validation

| Nom, qualité | Date | Réponses (réf. de la note) | Signature |
|---|---|---|---|
|  |  |  |  |
