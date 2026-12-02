# DECISION_LOG — décisions liées à la transformation de JIPY66390-ABAD

Date : 24 novembre 2026.
**Source de vérité des décisions du projet** : `xxl-lockimmo-strategie/xxl-lockimmo-kit/docs/00-governance/DECISION_LOG.md` et `G-STRAT/STRATEGIC_DECISIONS.md`. Ce fichier ne les remplace pas : il liste les décisions que **cette analyse** rend nécessaires, pour les y reporter une fois tranchées. Aucune n'est prise ici ; une décision n'est enregistrée comme tranchée que sur la parole explicite du responsable humain.

## 1. Décisions prises dans cette mission

| # | Décision | Statut |
|---|---|---|
| M1 | La première mission est une **analyse** : aucune ligne de code modifiée, documents seuls, sur la branche locale `docs/transformation-analysis`, **non poussée** | appliquée |
| M2 | En cas de conflit entre la mission d'ambition et le cadre du projet (CLAUDE.md), **le cadre prévaut** jusqu'à décision contraire ; les ambitions deviennent des phases conditionnelles | appliquée, à confirmer par D1 |

## 1bis. Missions reçues et traitement

Neuf missions successives ont été transmises pour ce dépôt. Traitement retenu, au regard du CLAUDE.md du projet (après G0 : seule la phase **Fondations** est autorisée ; réserve n° 3).

| Mission | Nature | Traitement | Statut |
|---|---|---|---|
| 1 Audit intégral | analyse | `docs/audit/01` à `07` | IMPLEMENTED (documents) |
| 2 Architecture cible | analyse | `docs/architecture/01` à `07` et 15 ADR | IMPLEMENTED (documents) |
| 3 Renforcement de la sécurité | code et tests | = Phase 1 de `ROADMAP.md` ; **attend l'accord sur le plan** | NOT_STARTED |
| 4 Normalisation des données | code, migrations | = Phase 1 (types, contraintes) et Phase 4 ; **attend D3** | DEFERRED_PENDING_DECISION |
| 5 Organisations et accès SaaS | code, migrations | = Phase 2 ; **attend D2 et D3** | DEFERRED_PENDING_DECISION |
| 6 Qualité et tests | code, CI | = Phase 1 (tests génériques) et Phase 4 (CI) | NOT_STARTED |
| 7 Property Intelligence Graph | développement fonctionnel | hors Fondations : **suspendu** (réserve n° 3) ; conception relationnelle déjà posée (ADR-0013) | BLOCKED |
| 8 Cycle de vie immobilier unifié | développement fonctionnel | hors Fondations : **suspendu** ; machines à états (ADR-0014) | BLOCKED |
| 9 Moteur d'autonomisation des opérations | développement fonctionnel | hors Fondations : **suspendu** ; AI Gateway et niveaux d'autonomie conçus (`06`, ADR-0012) | BLOCKED |

## 2. Décisions requises du responsable humain

| # | Question | Recommandation | Bloque | Lien avec le registre |
|---|---|---|---|---|
| **D1** | Confirmer que les ambitions de la mission (IA, SaaS multi-organisation, « de bout en bout », automatisation) sont des phases **conditionnelles** après les entretiens, et que seules les Fondations sont engagées maintenant | oui | l'ordre de toute la feuille de route | REQ-DEC-17, invariants stratégiques, réserve n° 3 |
| **D2** | Valider la notion d'**agence, d'équipe et de rôles** (une agence par utilisateur, trois rôles, reprise automatique) | valider tel que proposé, ou amender | Phase 2 | REQ-DEC-08 (OUVERT, « proposé, jamais validé ») |
| **D3** | **Existe-t-il des données de production à conserver ?** | à établir en premier ; si oui, toute migration passe par une copie et une étape réversible | R1.8, R2.1, D5 de la dette | REQ-DEC-10 (OUVERT) |
| **D4** | **Hébergement et base de production** (UE, RGPD) et budget dans la limite de 300 € par mois | PostgreSQL en UE ; chiffrer avant de choisir | Phase 4 | REQ-DEC-11 : fournisseur **Scalingo** choisi le 2026-11-26 ; reste ouvert (voir en fin de journal) |
| **D5** | **Extranet** : corriger l'inscription (jeton d'activation, aucun mot de passe par e-mail) ou la désactiver jusqu'à MOD-08 (v1.5) | désactiver tant que MOD-08 n'est pas engagé ; corriger l'accès sans filtre (S1) dans tous les cas | R1.7 | nouveau |
| **D6** | **Modèle utilisateur** : garder `auth.User` avec correctif, ou passer à un modèle personnalisé | ne pas changer maintenant (risque de migration) ; trancher après D3 | D6 de la dette, S10 | nouveau |
| **D7** | **Rotation des secrets** et **droits sur le code** avant toute poussée ou tout partage | à faire d'abord ; ce dépôt reste local d'ici là | tout partage | REQ-DEC-18, STRAT-DEC-07 (OUVERTS) |
| **D8** | Que contient `FICHE_PAIEMENT_CARTE_BANCAIRE.cle_privee` ? Si une vraie clé : la retirer ou la chiffrer | vérifier d'abord | S11 | nouveau |
| **D9** | Pousser la branche de documentation `docs/transformation-analysis` ? | non tant que D7 n'est pas levé | partage | réserve n° 2 |
| **D10** | **Lever la réserve n° 3** (aucun développement fonctionnel avant les entretiens) pour tout ou partie des missions 7 à 9 ? | non : conserver la conception (ADR, documents) et attendre les entretiens | missions 7 à 9 | réserve n° 3 de G-STRAT, levée « seulement par le responsable humain » |
| **D11** | Corriger le **README** du dépôt, qui le déclare « remplacé par xxl-lockimmo + xxl-lockimmo-backend » | oui, dans l'incrément R1.6 : il contredit REQ-DEC-09 | clarté pour tout nouvel arrivant | REQ-DEC-09 |

## 3. Conflits entre la mission d'ambition et le cadre du projet

| Exigence de la mission | Cadre du projet (source) | Traitement dans le plan |
|---|---|---|
| Plateforme **SaaS multi-organisation, multi-agence** | cible validée : administrateurs indépendants et petits cabinets (REQ-DEC-21) ; agence, équipe et rôles encore « proposés » (REQ-DEC-08) | `Organisation` en Phase 2 (donne plusieurs agences isolées) ; pas de niveau « site » |
| **IA** utile, contrôlée, explicable | moteur de données « qui apprennent » **différé** (invariant stratégique) : aucune donnée n'existe | phase 7, conditionnelle ; détection d'échéances et d'anomalies par **règles déterministes** (MOD-00), pas par IA |
| Gestion immobilière **de bout en bout** | gel de MOD-05 (transaction) et MOD-07 (saisonnier) ; priorité à MOD-00 minimal | modules gelés non touchés ; gestion locative seulement si confirmée par le terrain |
| **Automatiser** les tâches | un seul incrément vérifié à la fois ; capacité de 6 h par semaine | phase 7, après MOD-00 |
| Transformation **ambitieuse** | capacité de 6 h par semaine et 300 € par mois (REQ-DEC-23) | calendrier chiffré : Fondations en 4 à 5 mois |
| Après G0, **seul** le développement de la phase Fondations est autorisé | réserve n° 3 | les phases 1 à 4 sont exactement ce périmètre |
| « Ne présume jamais qu'une fonctionnalité est absente » | principe repris | chaque affirmation de ce dossier porte sa preuve ([V] ou [R]) |

## Décisions de l'utilisateur du 2026-11-24

| # | Réponse | Effet |
|---|---|---|
| D2 | « applique le » : **interprété comme valider tel que proposé** (une agence par utilisateur, trois rôles gérant / collaborateur / lecture seule, reprise automatique). Interprétation de l'assistant ; à rectifier si elle est inexacte | Phase 2 lancée (R2.1 fait) |
| D3 | **Non** : aucune donnée de production à conserver | les migrations n'ont plus à préserver de données réelles ; elles restent testées sur une base peuplée jetable. Cette réponse est une déclaration de l'utilisateur, non vérifiée |
| D5 | **Oui** : inscription extranet désactivée jusqu'à MOD-08 | R1.7 confirmé |
| D7 | **Oui** à la rotation des secrets avant tout partage ; **action humaine, non faite** (clé Django et mot de passe d'envoi dans l'historique Git) | ce dépôt reste local ; aucune poussée sans accord explicite |
| Revue | **Ok** : la branche `security/phase1-isolation` est à relire avant déploiement | aucune poussée |

## Questions ouvertes nées de la Phase 2

| # | Question | Recommandation | Bloque |
|---|---|---|---|
| **D9** | Que peut faire le **gérant** que le **collaborateur** ne peut pas ? (gérer les membres et leurs rôles ; supprimer des données ; exporter ; voir la facturation) | gérant seul : gestion des membres et suppression ; collaborateur : création et modification. À valider avant d'écrire l'écran des membres | écran de gestion des membres, R2.3 affinée |
| **D10** | **Qui rattache un membre à une agence**, et comment (invitation par e-mail avec jeton, ou création par le gérant) | invitation par e-mail avec jeton à usage unique, jamais de mot de passe par e-mail (cohérent avec D5) | écran des membres |

## Décisions de l'utilisateur (suite) — 2026-11-24

| # | Réponse | Effet |
|---|---|---|
| D9 | **Gérant : gestion des membres et suppression** ; collaborateur : création et modification | suppression réservée au gérant (appliquée, `core/middleware.py`) ; gestion des membres à construire |
| D10 | **Invitation par e-mail avec jeton à usage unique** (jamais de mot de passe par e-mail) | à construire après la piste d'audit, qui doit enregistrer invitations et changements de rôle |

## Décision D4 (2026-11-24)

| # | Réponse | Effet |
|---|---|---|
| D4 | **Agnostique, hébergeur choisi plus tard** : livrer l'intégration continue, le conteneur, PostgreSQL configuré par l'environnement et la sauvegarde avec restauration testée, sans choisir d'hébergeur ni ouvrir de compte | Phase 4 lancée ; le chiffrage (plafond de 300 € par mois) se fait ensuite avec ces livrables. Aucun prix n'a été avancé ici : ils ne sont pas connus de façon fiable |
| D10 | construit (R2.4) | voir `docs/IMPLEMENTATION_STATUS.md` |

## Questions ouvertes nées de la Phase 4

| # | Question | Recommandation | Bloque |
|---|---|---|---|
| **D11** | **Objectifs de reprise** : perte de données acceptable (RPO) et délai de remise en service (RTO) ; **fréquence** et **durée de conservation** des sauvegardes | une sauvegarde quotidienne et 30 jours de conservation comme point de départ, à confirmer avec le métier ; chiffrer le besoin avant de choisir l'hébergeur | planification des sauvegardes, choix de l'hébergeur |
| **D12** | **Chiffrement et copie hors site** des sauvegardes (contiennent des données personnelles) | chiffrer avant tout stockage distant, dans l'UE, hors du fournisseur de la base | toute mise en production |

## Décision du responsable humain, 2026-11-24 : GO pour la Phase 6 (gestion locative)

| Point | Contenu |
|---|---|
| Décision | « GO » donné par le responsable humain, en réponse à une question qui citait la Phase 6 (locataires, baux, loyers, quittances) comme demandant un GO explicite |
| Effet | la réserve n° 3 est levée **pour la Phase 6 seulement** ; les Phases 5 (MOD-00) et 7 (automatisation, IA) restent suspendues, faute de GO qui les nomme |
| Condition **non levée** | la feuille de route exigeait un « wedge confirmé par le terrain » (REQ-DEC-02, entretiens clients) : **non fait**. Le développement part donc d'hypothèses déclarées, pas de constats de terrain ; chaque écran est à valider avec de vrais utilisateurs |
| Cadence conservée | un incrément vérifié à la fois, tests d'abord, commits locaux, rien poussé sans accord, aucune donnée réelle |
| Enregistré par | l'assistant, d'après le message « 2. Go » ; à corriger si le GO visait autre chose |

Même jour : le responsable demande un **kit de déploiement de la démo** (`deploy/demo/`, `docs/ops/DEMO_DEPLOIEMENT.md`), à utiliser une fois les conditions réunies (SEC-04, hébergeur D4).



## Décision du responsable humain, 2026-11-26 : GO pour la Phase 5 (MOD-00 minimal)

| Point | Contenu |
|---|---|
| Décision | « GO Phase 5 », donné par le responsable humain en réponse à une question qui nommait la Phase 5 et son premier incrément P5.1 |
| Effet | la réserve n° 3 est levée **pour la Phase 5 seulement** ; la Phase 7 (automatisation, IA) et les modules sans écran restent suspendus |
| Périmètre que j'en déduis | P5.1 à P5.3 (échéances saisies à la main, pièces, alertes d'accueil), qui ne contiennent **aucune règle légale** |
| Conditions **non levées** | entretiens de terrain (REQ-DEC-02) ; matrice réglementaire **validée par un juriste** (REQ-DEC-05 et 20) ; porte G3 non déclarée franchie ; rotation des secrets, droits sur le code, hébergement non faits |
| Conséquence pour P5.4 et P5.5 | **non démarrés** tant qu'aucune matrice validée par un juriste n'existe : le moteur de règles n'affirme rien qu'une source validée ne dise. Je n'écris aucune règle légale de mémoire |
| Enregistré par | l'assistant, d'après le message « pousse de87910 et GO Phase 5 » ; à corriger si le GO visait autre chose |


## Demande du responsable humain, 2026-11-26 : import en brouillon de la matrice V2 (non validée)

| Point | Contenu |
|---|---|
| Demande | « dans ce fichier tu as ta matrice » (`REGULATORY_MATRIX_PROPOSITION_V2_ANNOTATED.md`), puis choix « importer en brouillon » parmi trois options |
| Ce que dit le document | « NON VALIDÉ JURIDIQUEMENT — NON OPPOSABLE » ; ses annotations sont des « décisions de conception », pas la décision d'un juriste ; la feuille de validation (section M) est vide ; Légifrance n'a pas pu être lu |
| Ce qui est fait | 17 règles périodiques que la V2 **retient** sont chargées en **brouillon** (`charger_matrice_brouillons`) ; 13 règles que la V2 corrige, suspend ou demande de confirmer ne le sont **pas** |
| Effet | le moteur ne lit que les règles validées : **aucune échéance n'est calculée** à partir de ces brouillons ; la validation exige la source lue, sa date de consultation et la référence du document du juriste |
| Conditions **non levées** | validation écrite du juriste (REQ-DEC-05 et 20), entretiens de terrain, porte G3 : inchangées. Cet import ne lève aucune réserve |
| Enregistré par | l'assistant, d'après la réponse « Importer en brouillon » ; à corriger si le choix visait autre chose |

## Décision du responsable humain, 2026-11-26 : hébergeur du pilote (D4, REQ-DEC-11)

| Point | Contenu |
|---|---|
| Décision | **Scalingo** (plateforme gérée, France, société française), option A1 de `docs/ops/CHOIX_HEBERGEMENT.md` · réponse « Scalingo » à la question « Quel hébergement retenez-vous pour le pilote ? » |
| Ce qui est tranché | le fournisseur seulement |
| Restent ouverts | région (standard ou SecNumCloud), plan (Starter ou Business), stockage objet des fichiers, service d'e-mail transactionnel, D11 (fréquence et conservation des sauvegardes), D12 (copie chiffrée hors site) ; disponibilité de PostgreSQL 16 non vérifiée |
| Ce qui n'est pas fait | aucun compte créé, rien de déployé ; l'adaptation du déploiement (plateforme sans Docker Compose ni Caddy, fichiers vers un stockage objet) est un incrément de la phase Fondations, non commencé |
| Conditions inchangées | aucune démo extérieure ni pilote avant la rotation des secrets (SEC-04) et la levée du tableau des droits ; ce choix ne les lève pas |
| Enregistré par | l'assistant, d'après la réponse du responsable |


## Décisions du responsable humain, 2026-11-26 : calendrier de la matrice, et « terminer hors Phase 7 »

| Point | Contenu |
|---|---|
| Matrice réglementaire | « la matrice n'est pas urgente faisons que le site tourne bien ensuite nous ferons valider la matrice avant la mise en production » |
| Effet | la **validation écrite du juriste devient une condition de mise en production** ; d'ici là, les 17 règles importées restent des **brouillons non activés** (le moteur ne lit que les règles validées) et aucune échéance réelle ne doit s'appuyer dessus |
| Phase suivante | message « passe à la phase suivante et terminons tout ce qui reste » ; l'assistant a posé une question qui **nommait la Phase 7** (automatisation, IA) ; réponse choisie : « **Terminer hors Phase 7** » |
| Effet | la **Phase 7 reste suspendue** : aucun GO ne la nomme ; ses conditions (Phase 5 en production chez un pilote, cadre écrit pour toute IA) ne sont pas levées |
| Fait en conséquence | limites connues de la Phase 5 traitées (concurrence réelle prouvée sur PostgreSQL, liens précédente/suivante, suppression d'échéance désormais tracée dans l'audit, avertissement des caractères non dessinables dans le PDF, temps de génération mesuré) ; parcours du site (aucun lien affiché ne mène à un refus) ; pages d'accès reprises de l'ancienne version, contrastes AA corrigés |
| Conditions **non levées** | validation de la matrice par un juriste (REQ-DEC-05 et 20), entretiens de terrain, rotation des secrets (SEC-04), tableau des droits, déploiement de l'hébergement (fournisseur Scalingo choisi le 2026-11-26 ; région, plan, stockage objet, e-mail, D11 et D12 ouverts), porte G3 non déclarée franchie. Le texte « essai gratuit de 30 jours » vient de l'ancien site et reste à confirmer |
| Enregistré par | l'assistant, d'après les réponses du responsable ; à corriger si l'un de ces points visait autre chose |


## Décision du responsable humain, 2026-11-26 : mention « essai gratuit de 30 jours » conservée

| Point | Contenu |
|---|---|
| Question posée | les pages d'inscription et de connexion affichent « essai gratuit pendant 30 jours sans engagement » (texte repris de l'ancien site, alors qu'elles disaient 7 jours avant) ; aucun mécanisme d'essai n'existe dans le code. Options : la retirer, garder 30 jours, revenir à 7 jours |
| Réponse | « **Garder 30 jours** » |
| Ce que cela ne fait **pas** | rien n'implémente un essai : aucune date de fin, aucun blocage, aucune facturation n'existe dans l'application. La mention est une **promesse affichée**, que le responsable assume ; si l'essai doit réellement exister, c'est un incrément à décider et à cadrer, pas un acquis |
| Sauvegardes de la réécriture d'historique | sur la question « supprimer ou garder », réponse « **garder** » : la branche locale `backup/avant-reecriture-historique` et le colis `avant-reecriture.bundle` restent, jamais poussés ; ils contiennent encore l'ancienne valeur fictive de mot de passe de test |
| Enregistré par | l'assistant, d'après les réponses du responsable ; à corriger si l'une visait autre chose |


## Décision du responsable humain, 2026-11-26 : GO pour la Phase 7 (automatisation), périmètre prudent

| Point | Contenu |
|---|---|
| Décision | « pousse tous les commit encore en local et **lance la phase 7 tout de suite** » : la Phase 7 (automatisation, IA) est **nommée** ; c'est le GO que la suspension attendait |
| Effet | la réserve n° 3 est levée **pour la Phase 7 seulement** ; les modules sans écran (états des lieux, syndic, transaction) restent suspendus |
| Périmètre que j'en déduis (valeur par défaut, à corriger si tu voulais autre chose) | l'**ordre proposé par le plan de clôture** : relances validées par un humain, puis notifications, puis IA qui suggère. **Premier incrément P7.1 : proposition automatique de relances de loyer EN BROUILLON, jamais envoyées**, avec **validation humaine explicite obligatoire** avant tout envoi |
| Garde-fous retenus (critères de sortie du plan) | aucun envoi ni décision automatique ; chaque proposition porte la mention « proposée automatiquement, à relire » ; un humain doit la valider (qui, quand) avant de pouvoir la marquer envoyée ou l'envoyer ; toute modification du texte annule la validation ; interrupteur désactivé par défaut ; piste d'audit sans donnée personnelle ; textes toujours **non validés juridiquement** |
| Conditions **non levées** | **aucune IA n'est branchée** : le cadre écrit (fournisseur, lieu de traitement, accord sur les données) n'existe pas ; **aucun pilote en production** (la Phase 5 n'y est pas) ; validation de la matrice par un juriste ; entretiens de terrain ; rotation des secrets (SEC-04) ; déploiement de l'hébergement (fournisseur Scalingo choisi le 2026-11-26, rien de déployé) ; le planificateur (cron) qui lancerait la commande n'est pas installé |
| Enregistré par | l'assistant, d'après le message « lance la phase 7 tout de suite » ; à corriger si le GO visait un autre périmètre |


## Décision du responsable humain, 2026-11-26 : GO Phase 7 confirmé, suite prudente

| Point | Contenu |
|---|---|
| Décision | « lance la phase 7 : GO » (deuxième fois, après P7.1 et P7.2) |
| Lecture retenue (valeur par défaut, à corriger) | **même périmètre prudent** : aucune IA branchée, aucun envoi réel, aucune décision automatique. Le GO ne lève ni la condition « cadre écrit pour toute IA » ni celle du pilote en production |
| Fait en conséquence | **P7.3** : option `--si-active` de la commande de proposition (une tâche planifiée sort sans erreur et sans rien écrire tant que l'interrupteur est coupé) ; **`docs/ops/CADRE_IA.md`** : modèle de cadre écrit pour toute IA, **12 décisions laissées à remplir** (fournisseur, lieu de traitement, accord sur les données, données autorisées, conservation, coût, évaluation, responsabilité, coupure, clé), garde-fous techniques proposés, interdits tant qu'il n'est pas signé |
| Ce que je ne fais **pas** sans ta décision | brancher un fournisseur d'IA, envoyer des e-mails réels (SEC-04 ouvert), installer un planificateur |
| Enregistré par | l'assistant, d'après le message « lance la phase 7 : GO » ; à corriger si le GO visait un périmètre plus large (par exemple les notifications par e-mail ou une IA : dis-le alors explicitement, avec le fournisseur et le cadre) |


## Addendum 2026-12-01 — D2 levée par étapes (mission IAM)

Réponse du responsable : remplacer D2 (« une agence par utilisateur, trois rôles fixes ») **par étapes**. `Membre.role` reste la source jusqu'à la migration des membres (IAM-2) ; rien n'est remplacé d'un coup. Premier incrément : modèle de permissions et refus par défaut (IAM-1), voir `docs/IMPLEMENTATION_STATUS.md`. À reporter dans l'ADR-0004 et l'ADR-0005 au fil des incrément suivants.

## Addendum 2026-12-01 — AI Gateway : le cadre IA reste le préalable (choix du responsable)

À la demande de construire une AI Gateway complète (fournisseurs, RAG, agents, OCR, transcription), la question a été posée : lever la règle de `docs/ops/CADRE_IA.md` (§ 3 et § 4 : rien n'est construit ni branché avant signature) pour un noyau désactivé, ou la maintenir ? **Choix du responsable : maintenir la règle.** Conséquences : aucun code d'IA n'est écrit ; la conception est enrichie (`docs/architecture/06_AI_GATEWAY.md` § 6 : adaptateurs, routage, RAG avec droits vérifiés à la lecture, agents conditionnés à une mesure, menaces et contrôles) ; des propositions de réponse aux 12 décisions sont rédigées (`CADRE_IA.md` § 6), **non décidées**. Prochaine étape : le responsable (et un juriste ou un DPO) accepte ou modifie ces propositions, puis dit « cadre IA signé ». Préalable bloquant pour toute clé d'IA : rotation des secrets de l'historique Git (REQ-DEC-18).
