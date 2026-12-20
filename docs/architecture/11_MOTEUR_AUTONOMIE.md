# 11 — Moteur d'autonomie des opérations : ce qui existe, ce qui manque

Date : 1er décembre 2026. S'appuie sur `ADR-0007` (événements), `ADR-0014` (machines à états, pas de moteur BPMN), `10_CYCLE_DE_VIE.md` (LIFE-1) et `08_IAM_DIAGRAMMES.md` (IAM-1).
Preuves : **[V]** exécuté le 2026-12-01 · **[R]** relevé par lecture du code · **PROPOSÉ** : conception, non construite.

## 1. Principe

Le moteur ne remplace pas LIFE-1 : il l'utilise. Une **tâche** est une action nécessaire (proposée, validée, exécutée, vérifiée, clôturée). Chaque changement d'état est une transition d'une machine (`core/taches.py`, `MACHINE_TACHE`) avec permission, garde et événement dans la même transaction. Le **journal** d'une tâche est la suite de ses événements (`correlation`). Les **déclencheurs** sont des abonnés de la table d'événements : un événement peut en déclencher plusieurs sans dupliquer la logique.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> proposee
    proposee --> validee: valider (personne) / valider_auto (système, risque faible seulement)
    proposee --> escaladee: délai de décision dépassé
    escaladee --> validee
    proposee --> refusee
    proposee --> terminee: acquitter (suggestion, clôture vérifiée)
    validee --> en_cours: demarrer (heure prévue atteinte)
    en_cours --> terminee: action réussie ET clôture vérifiée
    en_cours --> validee: réessai (attente croissante)
    en_cours --> echouee: tentatives épuisées
    en_cours --> validee: récupérée après arrêt du processus
    echouee --> validee: reprendre (personne)
    proposee --> annulee
    validee --> annulee
    echouee --> annulee
    annulee --> proposee: rouvrir (nouvelle décision)
    refusee --> proposee: rouvrir
    terminee --> [*]
```

## 2. Les trois niveaux d'autonomie

| Niveau | Comportement | Garanti par |
|---|---|---|
| **Assisté** | suggestion : le système n'exécute jamais ; une personne fait, puis **acquitte** ; la clôture est vérifiée | `plafond` (action sans exécuteur) ; gardes `valider`, `demarrer` |
| **Semi-automatique** | le système exécute **après** la validation d'une personne autorisée | transition `valider` (permission), `executer_taches` n'exécute que les tâches validées |
| **Automatique** | le système valide et exécute seul, **uniquement** pour une action à faible risque | `valider_auto` : garde « niveau automatique ET risque faible » |

**Risque** : une action financière, juridique, irréversible ou sensible a un risque élevé. Elle ne dépasse **jamais** le semi-automatique, et sa validation exige la permission `taches.valider_sensible` (gérant seulement). Ce plafond est vérifié à la déclaration de l'action, au réglage de l'agence, à la création de la tâche et par la machine : un réglage trop haut qui s'introduirait en base est ramené au plafond. Une agence peut **baisser** le niveau (`regler_niveau`, gérant seulement, journalisé), jamais le monter au-dessus du plafond.

## 3. Capacités demandées face au code

| Capacité | État | Où |
|---|---|---|
| Triggers | **Oui** : un événement propose une tâche, idempotent par événement | `core/declencheurs.py` |
| Conditions | **Oui** : fonction de l'événement ; garde par transition | `declencher(condition=…)`, gardes de la machine |
| Actions | **Oui** : action déclarée (code, risque, exécuteur, vérification, tentatives) | `core/autonomie.py` |
| Délais | **Oui** : exécution différée (`delai`), délai de décision par action | `proposer(delai=…)`, `delai_validation` |
| Priorités | **Oui** : 1 (urgente) à 4 ; exécution par priorité ; l'escalade la relève | `Tache.priorite` |
| Approbations | **Oui** : validation par permission, deux niveaux selon le risque | `valider`, `valider_sensible` |
| Escalades | **Partielle** : tâche non décidée à temps → état « escaladée », priorité relevée, **événement**. Aucun destinataire : pas de notification | `escalader_en_retard` |
| Retries | **Oui** : attente 1, 2, 4… minutes (plafond 1 h), puis échec ; reprise par une personne | `reessayer`, `echouer`, `reprendre` |
| Notifications | **Non** : aucun canal n'existe ; chaque étape publie un événement, auquel un abonné pourra réagir | décision requise (§ 7) |
| Journalisation | **Oui** : événements immuables, rattachés à la tâche ; erreurs notées par leur classe, jamais leur message | `core/evenements.py` |
| Annulation | **Oui** : avant exécution ; une tâche **en cours** ne s'annule pas | `annuler` |
| Reprise | **Oui** : tâche échouée (`reprendre`), annulée ou refusée (`rouvrir`), tâche bloquée après arrêt du processus (`recuperer_bloquees`) | `core/taches.py` |
| API | **Non** : aucune API de tâches ; les fonctions de service sont l'API interne | attend IAM-7 |
| Interface de gestion | **Non** : aucun écran ; les tâches ne se voient que par l'administration Django ou la base | AUTO-2 | interface de gestion : `/XXL-IMMO/taches/` (liste paginée, filtre d'état, valider / refuser / acquitter / annuler / rouvrir / reprendre) et `/XXL-IMMO/taches/autonomie/` (niveaux, gérant seulement, jamais au-dessus du plafond) ; droits et gardes du moteur, refus montrés en message | **TESTED** (`tests/test_taches_interface.py`, 13) |

## 4. Les trois scénarios

### 4.1 Échéance contractuelle : **réalisé de bout en bout sur des données réelles**, avec des écarts

| # | Étape demandée | État |
|---|---|---|
| 1 | Détecter une échéance | **Oui** : commande `detecter_echeances_conformite`, échéances de conformité ouvertes à 30 jours (hypothèse à confirmer) ou dépassées, une annonce par date |
| 2 | Analyser les obligations | **Non** : la règle liée à l'échéance n'est pas exploitée |
| 3 | Identifier les parties | **Non** : une échéance de conformité n'est reliée à aucune partie (seulement l'agence) |
| 4 | Calculer les délais | **Oui** : jours restants, priorité 1 si dépassée, 2 sous 7 jours, 3 sinon |
| 5 | Proposer les actions | **Oui** : tâche « suivre l'échéance », suggestion |
| 6 | Notifier les responsables | **Non** : événement publié, aucun envoi |
| 7 | Générer les tâches | **Oui** |
| 8 | Suivre leur réalisation | **Oui** : escalade si personne n'agit ; clôture **vérifiée** sur la fiche réelle (échéance marquée faite, dans la bonne agence) |

Limites : seules les échéances de **conformité** sont concernées (pas les baux, mandats, loyers) ; la tâche ne se ferme pas seule quand l'échéance est marquée faite (l'écran ne publie pas encore d'événement : LIFE-2) ; une tâche n'a pas de responsable désigné, elle appartient à l'agence.

### 4.2 Incident : **non réalisé**

Le moteur sait héberger les étapes 7 à 11 et 14 à 15 (proposer, valider, planifier, suivre, vérifier, clôturer). Il manque ce qui est en amont : **aucun canal de saisie** par le locataire (l'inscription de l'extranet est désactivée), et les étapes 4 à 6 et 8 (analyser la nature, évaluer la priorité, chercher des incidents similaires, identifier des prestataires) n'ont ni règle ni donnée : le prestataire d'un dossier est atteignable par `FICHE_AUTRE_INFOS` (`09_PROPERTY_GRAPH.md`), non exposé. Toute analyse « intelligente » relève de la Phase 7 : **aucune IA** sans cadre écrit (fournisseur, lieu de traitement, accord sur les données).

### 4.3 Travaux : **non réalisé**

Existent dans `md_travaux` : dossiers (prévision, en attente, en cours, terminée), propositions et demandes d'avis avec fournisseur, ordres de service avec montant décimal. Le moteur pourrait porter la collecte et la validation de devis ; rien n'est branché, et la comparaison de devis et le contrôle de budget n'ont pas de règle. Une validation de devis est **financière** : elle serait toujours semi-automatique au plus.

## 5. Garanties de sécurité (chacune a des tests qui échouent si on la retire)

1. Une action à risque élevé ne se valide jamais seule, même réglée « automatique » par l'agence.
2. Une suggestion n'est jamais exécutée par le système ; elle ne se valide pas, elle s'acquitte.
3. Une clôture est **vérifiée** avant d'être acceptée, pour une suggestion comme pour une action exécutée.
4. Aucune tâche d'une agence n'est visible ni décidable par une autre ; la vérification de clôture est bornée à l'agence de la tâche.
5. Un lecteur ne décide de rien ; un collaborateur ne valide pas une action sensible ; seul le gérant règle l'autonomie.
6. Un événement redistribué ne crée jamais une seconde tâche (clé d'idempotence).
7. Les écritures d'une action en échec sont annulées ; seule la classe de l'erreur est conservée.
8. Une tâche ne s'exécute pas avant son heure, ne s'exécute pas deux fois, ne dépasse pas son nombre de tentatives.

Contrôle : 85 tests spécifiques (`tests/test_autonomie_politique.py` 17, `tests/test_taches.py` 52, `tests/test_taches_echeances_conformite.py` 16). **42 sabotages du code** rejoués indépendamment, chacun depuis les fichiers d'origine à somme de contrôle vérifiée : **39 attrapés, 3 équivalents** par redondance voulue (la garde de la machine et le filtre du service imposent la même règle : délai de récupération, délai d'escalade, plafond de risque).

## 6. Exploitation (à planifier : aucun planificateur n'existe sur l'hébergement)

| Commande | Fréquence proposée | Rôle |
|---|---|---|
| `detecter_echeances_conformite` | chaque jour | annonce les échéances à venir ou dépassées |
| `distribuer_evenements` | chaque minute | livre les événements aux déclencheurs et abonnés ; échoue si une livraison est abandonnée |
| `executer_taches` | toutes les 5 minutes | récupère les tâches bloquées, escalade, exécute ; échoue tant qu'une tâche est « échouée » |

## 7. Plan et décisions

| # | Incrément | Statut |
|---|---|---|
| AUTO-1 | moteur (tâches, politique, déclencheurs, exécution, escalade, reprise), scénario « échéance contractuelle » | **TESTED** |
| AUTO-2 | interface de gestion : liste des tâches de l'agence, valider / refuser / annuler / reprendre / acquitter, réglage des niveaux (CSRF, rôles, gabarits de la charte) | NOT_STARTED |
| AUTO-3 | API de tâches (même `peut` côté serveur) | NOT_STARTED : attend IAM-7 |
| AUTO-4 | notifications (abonné aux événements d'escalade et d'échec) | NOT_STARTED, **décision requise** |
| AUTO-5 | scénario « travaux » (demande, devis, validation, budget, clôture) | NOT_STARTED, règles à définir avec le métier |
| AUTO-6 | scénario « incident » | BLOCKED : canal de saisie et cadre IA |
| AUTO-7 | « Marquer faite » clôt les tâches ouvertes de suivi de l'échéance (`cloturer_taches_de`), par `acquitter` donc clôture vérifiée ; secondaire : un refus ou une panne ne bloquent jamais l'échéance (journalisé). Pas de branchement par événement : LIFE-2 n'existe pas | **TESTED** (4 tests) |

**Décisions nécessaires** : (1) le **canal de notification** (courriel, interne) et **qui** est « responsable » : aujourd'hui une tâche n'a pas de responsable, seulement une agence ; (2) l'horizon de 30 jours et le seuil d'urgence de 7 jours ; (3) comment un locataire signale un incident ; (4) où exécuter les commandes planifiées.
