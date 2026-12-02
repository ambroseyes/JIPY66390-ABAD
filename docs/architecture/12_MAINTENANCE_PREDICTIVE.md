# 12 — Maintenance prédictive : ce que les données permettent, et ce qui est refusé

Date : 1er décembre 2026. Code : `core/maintenance.py` (moteur de détection, lecture seule, bornée à l'agence). Preuves : **[V]** exécuté le 2026-12-01.

## 1. Quatre natures d'information, jamais mélangées

| Nature | Ce que c'est | Réalisé |
|---|---|---|
| **Règle** | une condition vraie ou fausse ; aucune probabilité n'est calculée | incidents répétitifs, travaux récurrents du même type, dossier de travaux en retard, intervention en retard |
| **Statistique** | un écart à l'ensemble des données de l'agence (méthode de Tukey : Q3 + 3 × écart interquartile) ; **refusée sous 12 observations** et quand toutes les valeurs sont proches | dépenses anormales (ordres de service), délais anormaux (dossiers terminés) |
| **Hypothèse** | reconduction de la moyenne annuelle des ordres de service sur les **années complètes** ; **refusée sous 3 années et 6 ordres** ; « ce n'est pas une prédiction statistique » | `prevision_budget` |
| **Modèle prédictif** | **non fourni** : aucune donnée historique réelle n'existe pour en entraîner ou en évaluer un | — |

**Aucun score chiffré.** Un niveau ordinal (information, attention, élevé) et des facteurs lisibles. Un bien sans alerte n'a **aucun** niveau : l'absence d'alerte n'est pas une garantie. La confiance est dite en mots, jamais en pourcentage.

Chaque alerte donne : facteurs, données utilisées (références de fiches), période, méthode, confiance, limites, action recommandée, suite suggérée (inspection, tâche, devis, intervention, plan).

## 2. Non évaluable, avec la raison (`NON_EVALUABLE`) [V]

Âge du bâtiment (aucune année de construction) · équipements, installations, composants (tables **sans propriétaire de ligne** : les exploiter ferait fuir des données entre agences) · garanties (seul un dépôt de garantie locatif existe) · factures (les coûts connus sont les ordres de service et les montants de devis) · inspections (l'état des lieux n'a pas d'écran) · budgets (un dépassement budgétaire ne peut pas être détecté) · modèle prédictif.

## 3. Seuils : tous des hypothèses métier à valider

Fenêtre de 365 jours ; récurrence à 2 occurrences, niveau élevé à 4 ; retard élevé au-delà de 30 jours ; échantillon minimal de 12 ; facteur de Tukey 3 ; historique minimal de 3 années et 6 ordres.

## 4. Contrôle

29 tests (`tests/test_maintenance.py`), dont isolation entre agences, volume (requêtes constantes de 3 à 80 biens) et refus sous les minimums. **20 sabotages du code** rejoués indépendamment depuis une sauvegarde à somme de contrôle vérifiée : 18 attrapés d'emblée, **2 survivants** (la sélection des ordres dont un seul parent est étranger ; les dossiers non terminés dans l'échantillon des délais), tests ajoutés, 20 attrapés. `sh scripts/ci.sh` : 1 879 tests, 97 %.

## 5. Non réalisé dans cet incrément

| Demandé | État |
|---|---|
| Tableau de bord | **non réalisé** |
| APIs | **non réalisé** (attend IAM-7) |
| Alerte → inspection, tâche, devis, intervention, budget, plan | **non réalisé** : l'alerte porte déjà la suite suggérée et une clé stable ; la création d'une tâche (moteur AUTO-1) avec clôture vérifiée par recalcul de l'alerte reste à faire |
| Historique des alertes | **non réalisé** : les alertes sont calculées à la demande, pas conservées |
| Score par équipement, installation, composant | **impossible** : voir § 2 |
| Dépassement budgétaire | **impossible** : aucun budget |
| Règles configurables par l'agence | **non réalisé** : seuils en constantes |
