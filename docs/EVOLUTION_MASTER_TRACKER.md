# Suivi du programme d'évolution (MASTER PROMPT)

Dernière mise à jour : 2026-12-21. Source de départ : `ch17_ecarts_risques/carte_ecarts.md` de la documentation technique, établie au commit `c0cb4cc` (avant IAM-3, D-IAM-8 et la refonte d'interface).

**Niveau de preuve.** `V` = revérifié dans le code actuel le 2026-12-21 (fichier ouvert ou recherche exécutée). `D` = repris de la carte d'écarts sans revérification : à confirmer avant de s'en servir. Aucune ligne n'est `DONE` sans test exécuté.

Statuts : TODO · IN_PROGRESS · BLOCKED · IMPLEMENTED · VERIFIED · DONE · DEFERRED.

## Ordre de développement et raisons

1. INV-19 exports CSV et Excel : petit, sans dépendance, et il impose très tôt le test de parité des montants entre formats dont INV-02 et INV-14 auront besoin.
2. INV-02 analyse du patrimoine : lit les loyers, règlements, charges et travaux déjà en base ; s'appuie sur les exports.
3. INV-06 cycle de vie du bail : socle d'INV-07 (entrée du locataire), d'INV-11 (état des lieux de sortie) et de la restitution du dépôt. Modifie le modèle : migration prudente, car la base déployée est peuplée.
4. INV-11 état des lieux : dépend de la sortie de bail d'INV-06.
5. INV-07 workflows d'entrée du locataire : réutilise `core/machine.py` et INV-06.
6. INV-16 portails propriétaire, locataire et prestataire : gros chantier de permissions, après les données qu'ils afficheront.
7. INV-18 simulateur de portefeuille, INV-13 connecteurs, INV-14 assistant : après INV-02 et INV-19, dont ils consomment les services.
8. Lot 3 (INV-09, 10, 12, 17, 20) : à n'engager que sur usage confirmé.

Contrainte transverse : un module doit être utilisable avant de passer au suivant ; une migration à la fois, vérifiée sur une base peuplée.

## Tableau de suivi

| ID | Fonctionnalité | État initial | Statut actuel | Preuve | Blocage |
|---|---|---|---|---|---|
| INV-19 | Exports PDF, Excel, CSV | PDF seul (quittances, relances) ; aucun CSV ni Excel `V` | IN_PROGRESS | CSV du relevé des règlements VERIFIED : `tests/test_export_releve_csv.py` (18 tests : accès, parité des totaux avec le service, isolation d'agence, neutralisation des formules, erreurs 400/503) ; suite complète 3083 OK. Excel du relevé VERIFIED (`tests/test_export_releve_xlsx.py`, 15 tests ; `openpyxl` 3.1.5 ajouté, `requirements.txt` régénéré). Reste : PDF du relevé, autres jeux (échéances, impayés) | Traçabilité des exports dans le journal d'audit : à décider (migration des actions d'audit) |
| INV-02 | Analyse de rentabilité du patrimoine | Absente `V` | TODO | `V` aucune occurrence de « rentabilité » dans le code applicatif | Dépend d'INV-19 pour l'export |
| INV-06 | Cycle de vie du bail | Statut calculé par dates ; pas de transitions `V` | TODO | `V` aucun avenant, renouvellement ni restitution hors données de démonstration | Migration sur base peuplée |
| INV-11 | État des lieux numérique | Application squelette `V` | TODO | `V` `md_etat_lieu` sans `urls.py` ni champ photo ; non routée | INV-06 (sortie) |
| INV-07 | Workflows métier | Machine d'états réutilisable `D` | TODO | `D` `core/machine.py` | INV-06 |
| INV-16 | Portails par rôle | Annuaire de prestataires seulement `V` | TODO | `V` `md_extranet` : annuaire et inscription | Gros chantier de permissions |
| INV-13 | Connecteurs | Contrat de paiement seul `D` | TODO | `D` `abonnements/paiement.py` | Fournisseurs réels : décision et coût externes |
| INV-14 | Assistant en langage naturel | Absent `D` | TODO | `D` ADR-0012 : passerelle IA différée | INV-02, INV-19 ; décision sur le fournisseur de modèle |
| INV-18 | Simulateur de portefeuille | Simulateur de prêt seul `D` | TODO | `D` `md_finance/simulation.py` | INV-02 |
| INV-09 | Maintenance avancée | Partielle `D` | DEFERRED | `D` `core/maintenance.py` | Usage à confirmer |
| INV-10 | Jumeau immobilier | Absent `D` | DEFERRED | `D` | Usage à confirmer |
| INV-12 | Bâtiment connecté | Absent `D` | DEFERRED | `D` | Dépend du matériel visé |
| INV-17 | Mobilité hors ligne | Absente `D` | DEFERRED | `D` | Gros chantier ; usage à confirmer |
| INV-20 | Amélioration continue | Absente `D` | DEFERRED | `D` | Base légale et consentement à définir |
| INV-01, 03, 04, 05, 08, 15 | Fiche 360°, comptabilité assistée, trésorerie, OCR, conformité, relances sous accord | Confirmés par la carte `D` | À revérifier | `D` | Aucun : à ne pas reconstruire |

## Hors programme mais ouvert

- Essai gratuit : la connexion affiche 30 jours, la constante d'abonnement est de 45 (décision à prendre, voir `DECISION_LOG.md`).
- Font Awesome : plan de retrait dans `design-system/11_NON_REGRESSION.md`, en attente de décision.
- Déploiement du 2026-12-21 sur 192.168.88.148:9011 : voir `docs/ops/`.
