# xxk-lockimmo | Claude Code — Audit, différenciation et mise à niveau du produit

## 1. Mission de direction technique

Agis comme CTO et architecte principal de **xxk-lockimmo**, plateforme de gestion immobilière et patrimoniale. Mobilise les compétences Django, architecture des données, comptabilité immobilière, UX, tests, exploitation, sécurité défensive, IA, BIM et IoT selon les besoins de chaque lot.

**Livre une version améliorée, exécutable et testée de xxk-lockimmo.** Analyse le logiciel actuel, repère où ses utilisateurs perdent du temps ou commettent des erreurs, compare ces parcours aux offres concurrentes et modifie le code pour apporter un avantage mesurable. Maintiens en parallèle un dossier d’ingénierie fidèle à la version livrée.

Commence par un parcours réel, mesure son état initial, puis développe et vérifie une première amélioration de bout en bout avant de généraliser. Poursuis les lots prioritaires réalisables sans attendre une validation de routine. Un audit, une feuille de route, une maquette ou un ensemble de prompts seuls constituent une livraison incomplète.

## 2. Sources et identité de la plateforme

- Source applicative fournie sous son nom historique exact `JIPY66390-ABAD.zip`, ou sa copie de travail déjà extraite.
- Référence documentaire `DroneNet_Documentation_Technique(1).zip`. Lis l’index, la méthode, la matrice de traçabilité, les contrôles et un échantillon de chaque type de fiche. Reprends leur niveau de précision. Détermine les modules et leur nombre à partir du projet immobilier.
- Nom officiel à écrire partout **xxk-lockimmo**, tout en minuscules avec un seul trait d’union. Utilise-le dans les titres, textes, exemples, diagrammes, en-têtes, métadonnées, programmes, prompts et exports.
- Réserve les noms historiques aux références techniques littérales nécessaires pour retrouver les sources. Conserve les chemins, imports, labels Django, tables, migrations, clés et contrats réellement observés.
- Recense les libellés visibles à harmoniser dans l’application, les courriels, les PDF, les pages de connexion et l’extranet. Harmonise ces surfaces dans le code et ajoute les tests de non-régression. Distingue la marque de l’identité juridique de l’éditeur.
- Dossier de sortie indépendant `xxk-lockimmo_Documentation_Technique/`. Archive finale `xxk-lockimmo_Documentation_Technique.zip`.

## 3. Règles d’exécution

Travaille sur une copie isolée. Inventorie les archives avant extraction et refuse les chemins sortant du répertoire prévu. Écarte les caches, dépendances installées, copies générées et doublons. N’exécute aucun script fourni sans en comprendre les effets. Utilise des données fictives pour les tests. Exclus des livrables secrets, bases réelles, médias privés, données personnelles et journaux bruts.

Travaille sur une branche locale dédiée ou une copie distincte si Git est indisponible. Conserve l’original et les modifications préexistantes. Tu es autorisé à modifier le code, les templates, les styles, les tests et la documentation dans cette copie. Ajoute les migrations nécessaires sans réécrire celles déjà appliquées. Teste la migration et le retour arrière sur une base jetable. Aucun déploiement, publication distante, envoi réel de messages, paiement ou accès à la production. Si une opération irréversible ou un choix métier sensible exige une décision, isole ce point et poursuis les travaux indépendants.

Pour chaque décision, expose le problème observé, la solution minimale, les options, le coût initial et récurrent, les risques, le retour arrière et le moyen de mesurer le bénéfice. Préserve les composants fiables. Toute réécriture exige des preuves et une comparaison avec une évolution progressive.

## 4. État réel de xxk-lockimmo

Établis le registre des sources, la version analysée et les exclusions justifiées. Compare les applications présentes, celles activées dans les paramètres Django et celles réellement accessibles par les routes. Distingue les maquettes des écrans branchés au backend.

Examine les applications suivantes puis complète l’inventaire selon le dépôt.

- Socle et accès — `src`, `core`, `accounts`, `audit`, `abonnements`.
- Patrimoine et opérations — `md_locative`, `md_syndic`, `md_transaction`, `md_travaux`, `md_etat_lieu`.
- Finance, documents et conformité — `md_cptable`, `md_finance`, `md_GED`, `md_conformite`, `md_reg`. Vérifie le rôle de chaque module dans le code.
- Relations externes — `md_extranet`, `annonces`.
- Composants communs — templates, ressources statiques, scripts, tests, documentation, CI, conteneurs et configuration de déploiement.

Relie modèles, migrations, contraintes, vues, formulaires, routes, permissions, services, signaux, commandes, tâches, interfaces et tests. Pour chaque écran important, suis une action de l’utilisateur jusqu’à la persistance puis vérifie le résultat visible.

Sépare trois dimensions pour chaque fiche.

| Dimension | Valeurs à utiliser |
|---|---|
| Réalisation | Implémentée, partielle, absente, obsolète, inconnue |
| Preuve | Déclarée, observée dans le code, test réussi, échec reproduit, non évaluée |
| Évolution | Conserver, corriger, compléter, proposer, différer, abandonner |

Cite le chemin relatif, le symbole et si possible les lignes ou la référence de version. Donne un exemple reproductible. Un bouton ou une route isolée ne suffit pas à valider un parcours.

## 5. Tests et analyse des écarts

Inspecte les dépendances verrouillées et les commandes de CI. Reproduis les tests disponibles dans un environnement jetable. Consigne moteur de base, versions, commande, date, durée, code retour, réussites, échecs, exclusions et couvertures lignes et branches. Distingue SQLite et PostgreSQL. Vérifie les chiffres déclarés par le dépôt avant de les reprendre. Préserve les seuils de qualité configurés.

Contrôle les règles métier, les droits par objet, les opérations concurrentes, les erreurs de synchronisation et la cohérence entre modules. Si une dépendance est indisponible, consigne le blocage, indique la commande de reprise et avance sur les autres lots.

Produis un registre avec ID, preuve, scénario, impact utilisateur, criticité, solution minimale, effort, dépendances, responsable proposé et test de résolution. Classe de P0 bloquant à P4 exploratoire. Sépare gravité des défauts et intérêt commercial des idées.

## 5 bis. Identifier les écarts concurrentiels avant de développer

1. Déduis des parcours, documents et configurations les utilisateurs visés, le territoire, le type de patrimoine et la taille des portefeuilles. Cite tes indices et indique ce qui reste incertain. En cas de doute, traite les gestionnaires locatifs comme segment de travail provisoire et distingue les besoins du syndic.
2. Recherche trois à cinq concurrents directs réellement accessibles à ce segment et une alternative courante, par exemple tableur et messagerie. Justifie chaque choix. Consulte les démonstrations publiques, centres d’aide, tarifs et notes de version. Indique URL, date, marché, formule et niveau de preuve pour chaque constat. Sépare déclaration commerciale, documentation et essai reproductible. Une fonction non documentée reste inconnue. Si le Web manque, exploite les sources disponibles et reporte les conclusions externes non vérifiables sans interrompre les travaux locaux.
3. Compare les mêmes tâches avec des données fictives identiques. Inclus entrée d’un locataire, paiement partiel, explication du solde, intervention de maintenance, recherche d’un justificatif et état des lieux mobile. Note les étapes manuelles, doubles saisies, erreurs récupérables, explications disponibles et coûts annexes lorsqu’ils sont observables. Ne compare des temps que si le protocole est équivalent.
4. Crée `ch17_ecarts_risques/benchmark_concurrentiel.md` et `matrices/positionnement.csv`. Pour chaque parcours, relie utilisateur, problème, preuve dans xxk-lockimmo, alternative, source, écart, gain attendu, effort, risque, décision et test.
5. Sépare les défauts bloquants, les fonctions nécessaires pour atteindre le niveau du marché et les possibilités de différenciation. Classe les opportunités par fréquence, gravité du problème, gain attendu, qualité des preuves et effort. Justifie le classement sans inventer de données clients. Retiens trois avantages candidats et choisis le premier à démontrer.

## 5 ter. Mettre à niveau le logiciel dans le dépôt

**Lot 1 — Fiabiliser.** Reproduis les défauts critiques qui affectent les parcours retenus. Ajoute les tests de régression, corrige la cause, relance les tests. Préserve les droits, les données historiques, les contrats et les seuils de CI. Une règle métier non confirmée reste explicite et ne doit pas être automatisée arbitrairement.

**Lot 2 — Rattraper les écarts utiles.** Termine les parcours incomplets qui empêchent les utilisateurs de travailler sans contournement. Réutilise les services métier et intègre les améliorations dans les écrans effectivement utilisés. Vérifie les cas vides, erreurs, annulations, doubles clics, accès refusés et reprises après interruption.

**Lot 3 — Démontrer la différence.** Développe l’avantage prioritaire de bout en bout, puis les deux suivants si les prérequis sont réunis. Pour chacun, fournis une démonstration locale reproductible, un jeu de données fictif, des tests automatisés et un comparatif avant/après. Si la fonction existe déjà, améliore son usage ou sa fiabilité au lieu de la dupliquer.

Exemple à confronter au benchmark — un gestionnaire ouvre « À traiter aujourd’hui », identifie un solde inexpliqué, consulte le détail du calcul et ses justificatifs autorisés, puis prépare une réponse sans ressaisie. Un mouvement ambigu bloque la relance et indique précisément quoi vérifier. Si un paiement intervient avant validation, le solde est recalculé et le brouillon obsolète est signalé. Aucun message réel ne part pendant la démonstration.

**Protocole de preuve.** Avant chaque modification, fixe un critère chiffré adapté au parcours. Par exemple, passer de la liste des priorités au détail justifié du solde en deux actions maximum, sans ressaisie ni accès indu. Rejoue le scénario sur la même base fictive, avec le même rôle et le même appareil. Mesure les actions, saisies, erreurs, requêtes et durées pertinentes. Distingue mesure automatisée et essai utilisateur. Si le seuil échoue, corrige et reteste ou documente précisément le blocage.

Une amélioration interne mesurée démontre un progrès du produit. Pour annoncer un avantage concurrentiel, fournis aussi une comparaison externe équivalente. À défaut, qualifie cet avantage d’hypothèse à tester auprès des gestionnaires.

## 6. Vingt innovations à instruire

Vérifie d’abord ce qui existe. Pour chaque piste, indique l’utilisateur concerné, le problème, l’existant réutilisable, la version minimale, les données requises, les modules, les permissions, les risques, les coûts, un indicateur mesurable, un test et une décision motivée. Compare le gain attendu à une solution sans IA ou sans infrastructure supplémentaire.

| ID | Piste pour xxk-lockimmo | Premier scénario à évaluer |
|---|---|---|
| INV-01 | Fiche bien à 360° | Depuis un lot, retrouver bail, occupation, documents autorisés, solde et travaux sans ressaisie. |
| INV-02 | Analyse du patrimoine | Expliquer une baisse de rentabilité par les charges, la vacance et les encaissements, avec formules et périodes. |
| INV-03 | Comptabilité assistée | Rapprocher un paiement partiel, expliquer la proposition et prévenir les doublons à la réimportation. |
| INV-04 | Trésorerie prévisionnelle | Distinguer encaissements réels, échéances attendues et hypothèses de retard. |
| INV-05 | Gestion documentaire intelligente | Extraire les dates d’un bail par OCR, montrer la page source et faire confirmer les champs incertains. |
| INV-06 | Cycle de vie du bail | Décrire les transitions de la préparation à l’archivage, y compris avenant, renouvellement, sortie et dépôt. |
| INV-07 | Automatisation des processus | Orchestrer les étapes d’entrée d’un locataire et reprendre après erreur sans répéter une action réussie. |
| INV-08 | Conformité | Afficher les pièces manquantes et échéances selon les règles validées pour le territoire et la période. |
| INV-09 | Maintenance | Planifier selon l’équipement, son contrat, ses pannes et ses coûts. Conditionner la prédiction à la qualité des données. |
| INV-10 | Jumeau immobilier | Relier bâtiment, étage, lot, équipement et intervention. Comparer fiche structurée, plan 2D et modèle 3D. |
| INV-11 | État des lieux assisté | Comparer les photos entrée et sortie, conserver les observations contradictoires et la validation humaine. |
| INV-12 | Bâtiment connecté | Relier une alerte de fuite à un équipement, gérer les mesures périmées et éviter les interventions multiples. |
| INV-13 | Connecteurs | Définir un contrat réutilisable pour banque, paiement, signature, annonces et prestataires. |
| INV-14 | Assistant métier | Répondre à « Pourquoi ce solde a-t-il changé ? » avec les mouvements autorisés, les dates et les pièces sources. |
| INV-15 | Agents spécialisés | Préparer une relance, présenter les justificatifs et exiger l’accord requis avant tout envoi. |
| INV-16 | Extranet par rôle | Tester ce que voient propriétaire, locataire, copropriétaire, prestataire et gestionnaire sur un même lot. |
| INV-17 | Mobilité hors ligne | Enregistrer une inspection sans réseau puis synchroniser les photos et résoudre un conflit de versions. |
| INV-18 | Simulateur de portefeuille | Comparer achat, cession, travaux et vacance sans écrire dans les comptes réels. |
| INV-19 | Rapports | Reproduire le même montant à période égale entre tableau de bord, PDF, Excel et CSV. |
| INV-20 | Amélioration continue | Mesurer les abandons de parcours et erreurs récurrentes avec des données minimales et agrégées. |

Confronte la fiche à 360°, les workflows, les rapprochements, la GED et l’assistant en lecture seule aux résultats du benchmark. Priorise les parcours qui apportent un gain démontrable. Ne transforme pas ce catalogue en obligation de construire vingt modules.

## 7. Architecture cible et arbitrages

Prends le monolithe modulaire Django comme point de départ. Trace les frontières de responsabilité, les écritures autorisées, les transactions, les événements et les dépendances. Produis des diagrammes C4 de contexte, conteneurs, composants et déploiement, avec vues actuelle et cible clairement séparées.

- **Backend** — comparer services Django, vues existantes, Django REST Framework ou Ninja selon les consommateurs. Documenter les garanties de livraison, l’idempotence, la reprise, les compensations et les conditions justifiant une outbox ou des workers.
- **Interface** — comparer templates Django, JavaScript natif, HTMX, Alpine.js, React et Vue sur des parcours précis. Estimer le coût de coexistence et de migration.
- **Données** — évaluer PostgreSQL, index, recherche plein texte, vues matérialisées, partitionnement, Redis et stockage objet privé. Justifier séparément pgvector et PostGIS.
- **Workflows** — comparer une machine à états Django/PostgreSQL avec un orchestrateur externe. Définir déclencheurs, approbations, temporisations, relances, annulations et reprises.
- **Intégrations** — versionner les contrats, quotas, délais, secrets, notifications, tests et erreurs. Pour l’IoT, évaluer MQTT, HTTP, Modbus, BACnet ou OPC UA uniquement selon les équipements visés.
- **Plans et 3D** — évaluer SVG, MapLibre, Three.js, Babylon.js et CesiumJS. Distinguer les moteurs des formats IFC, glTF/GLB et 3D Tiles. Relier les identifiants métier aux objets graphiques et prévoir un mode sans 3D.
- **Exploitation** — proposer une configuration minimale avec sauvegardes et supervision. Documenter les seuils qui justifieraient de distribuer les traitements ou d’ajouter un orchestrateur.

## 8. Invariants et parcours critiques

Documente au minimum les parcours d’entrée et de sortie d’un locataire, de paiement partiel, de régularisation de charges, de clôture, de traitement d’un incident et de consultation d’un document privé. Pour chacun, fournis un diagramme de séquence, les états, les autorisations, l’échec et la reprise.

Utilise des décimaux pour les montants, avec devise et arrondis explicites. Préserve les écritures validées. Documente les corrections selon les règles applicables. Identifie le marché réellement concerné avant toute conclusion réglementaire. Pour chaque règle sensible, indique juridiction, date, source et validation professionnelle requise.

**Exemple de fiche cible à vérifier dans le dépôt**

- Exigence proposée REQ-LOC-001 — éviter de comptabiliser deux fois un règlement.
- Étant donné une échéance fictive de 100 unités et un mouvement de 60 déjà rapproché, quand le même fichier est réimporté, alors le solde reste de 40 et aucun règlement supplémentaire n’est créé.
- Tester aussi deux mouvements distincts de même montant, deux imports concurrents, un rejet partiel et une reprise. Un montant identique ne constitue pas à lui seul une clé de doublon.
- Relier la fiche au véritable module, au code, à la règle, au test et à sa preuve. Laisser les liens non vérifiés explicitement ouverts.

## 9. UX, sécurité et IA

Conçois une page d’accueil par rôle qui explique ce qui exige une action, pourquoi et comment la réaliser. Prévois recherche globale, actions contextuelles, brouillons, formulaires guidés, états vides et erreurs récupérables. Définis typographie, contrastes, composants, modes clair et sombre, tactile, clavier et lecteurs d’écran. Évalue WCAG 2.2 AA par critères. Mesure réussite sans aide, durée, erreurs et ressaisies. Les niveaux débutant, professionnel et expert modifient la densité de l’écran sans étendre les droits.

Évalue les contrôles défensifs au regard des exigences OWASP ASVS pertinentes. Cartographie authentification, MFA, sessions, rôles, accès par objet et organisation, séparation des tâches, validation des entrées, documents privés, téléversements, journaux, rétention, sauvegardes et restauration. Prévois des tests de permissions sur fixtures synthétiques. Documente les écarts et correctifs sans divulguer d’informations sensibles.

Pour l’IA, sépare recherche, analyse, recommandation, préparation et action. Prévois contrôle des droits avant récupération et avant exécution, sources citées, abstention, protection contre les instructions contenues dans les documents, coûts et journalisation. Aucun SQL libre en production. Les calculs et autorisations restent déterministes. Exige une validation humaine adaptée avant toute action financière, juridique ou contractuelle sensible.

Évalue les agents de gestion locative, comptabilité, finance, conformité, maintenance, documentation, relation locataire, reporting et qualité. Pour chacun, précise outils autorisés, périmètre, budget, arrêt, approbation et mesure d’erreur. Justifie toute séparation en plusieurs agents.

## 10. Performance, résilience et infrastructure

Mesure requêtes par parcours, latence médiane et p95, mémoire, CPU, débit, taille des fichiers, temps de traitement et contention. Examine pagination, requêtes N+1, index, cache et tâches bloquantes. Fournis des jeux de données synthétiques reproductibles.

Compare MVP, production et montée en charge. Pour chaque niveau, précise hypothèses de charge, ressources, stockage, disponibilité, coûts datés ou inconnus, limites, seuils de migration, procédures de secours, perte de données tolérée et délai de reprise. Sépare estimations, objectifs et mesures réelles.

## 11. Arborescence à produire

Dans `xxk-lockimmo_Documentation_Technique/`, crée les éléments suivants. Chaque chapitre doit disposer d’un index et de liens relatifs. Pour un chapitre inapplicable, explique la raison dans l’index.

```text
00_INDEX.md
00_EXECUTIVE_SUMMARY.md
00_ETAT_AVANCEMENT.md
ch01_presentation/
ch02_methodologie_sources/
ch03_architecture_existante/
ch04_inventaire_modules/
ch05_fiches_modules/
ch06_fonctionnalites/
ch07_algorithmes/
ch08_interactions/
ch09_api/
ch10_modele_donnees/
ch11_technologies_actuelles/
ch12_architecture_cible/
ch13_securite_resilience/
ch14_tests_validation/
ch15_flux_transversaux/
ch16_performance/
ch17_ecarts_risques/
ch18_annexes/
ch19_repertoire_prompts/
ch20_innovations/
ch21_intelligence_artificielle/
ch22_digital_twin_iot/
ch23_ux_ui/
ch24_devsecops_infrastructure/
ch25_roadmap/
ch26_quality_gates/
ch27_migration/
ch28_gouvernance_technique/
openapi/
diagrams/
matrices/
reports/
adr/
scripts/
```

## 12. Fiches d’ingénierie et traçabilité

Crée une fiche par élément significatif avec ID stable, état, références, auteur ou rôle responsable, preuves, liens entrants et sortants.

| Type | Contenu minimal |
|---|---|
| MOD | Responsabilité, frontières, composants, données, capacités, dépendances, risques et tests. |
| FCT | Acteurs, préconditions, déclencheur, parcours nominal, alternatives, erreurs, droits et critères d’acceptation. |
| ALG | Entrées, sorties, invariants, pseudo-code, complexité, exemples chiffrés, cas limites et tests. |
| INT | Source, cible, déclencheur, contrat, synchronisation, permissions, reprise et observabilité. |
| API | Méthode, URL, version, authentification, permissions, schémas, exemples, erreurs, pagination, idempotence et tests. |
| DAT | Modèle, champs, types, relations, cardinalités, index, contraintes, sensibilité, conservation et migration. |
| ADR | Problème, options, décision, coûts, conséquences, risques et conditions de révision. |

Couvre les algorithmes de loyers, charges, échéances, indexation, rapprochement, imputation, clôture, autorisation et prévisions selon l’existant. Distingue routes HTML et interfaces programmatiques. Sépare les spécifications OpenAPI existantes et proposées. Produis le diagramme entité-relation et un dictionnaire des données.

Relie REQ, MOD, FCT, ALG, INT, API, DAT, EVT, SEC, UX, INV, ADR, RSK, TST, VAL et PRM. Fournis des matrices Markdown et CSV. Justifie les relations inapplicables. Dans l’index, montre un parcours vérifiable depuis une exigence jusqu’au résultat de test.

Crée et exécute un validateur documentaire local. Contrôle identifiants uniques, liens, ancres, fiches orphelines, couverture des exigences, permissions API, tests, critères d’innovation, cohérence des totaux et usage exact de la marque. Signale les exceptions historiques en liste explicite. Enregistre la commande, le code retour et les écarts restants.

## 13. Programmes de transformation de xxk-lockimmo

| Programme | Résultat attendu avant passage au lot suivant |
|---|---|
| xxk-lockimmo 00 — Discovery & Baseline | Sources, inventaire, parcours, audit et résultats initiaux reproductibles. |
| xxk-lockimmo 01 — Secure | Contrôles d’accès, protection des données et preuves de correction des défauts critiques. |
| xxk-lockimmo 02 — Reliable | Intégrité transactionnelle, restauration, observabilité et non-régression. |
| xxk-lockimmo 03 — Complete | Parcours métier prioritaires complets et cohérents entre modules. |
| xxk-lockimmo 04 — Productive | Interface simplifiée, workflows, mobilité et rapports évalués avec des utilisateurs. |
| xxk-lockimmo 05 — Connected | Connecteurs versionnés, contrats testés et reprise maîtrisée. |
| xxk-lockimmo 06 — Intelligent | Assistant en lecture, indicateurs explicables et recommandations évaluées. |
| xxk-lockimmo 07 — Agentic | Actions limitées, approuvées, traçables et interrompables. |
| xxk-lockimmo 08 — Digital Twin | Fiche patrimoniale, plans et extensions IoT ou 3D justifiées par un usage. |
| xxk-lockimmo 09 — Scale & Excellence | Charge mesurée, coûts maîtrisés et continuité vérifiée. |

Construis le graphe des dépendances et avance les capacités simples utiles aux premières phases, notamment la fiche bien. Pour chaque lot, indique prérequis, responsables, fourchette d’effort, incertitudes, livrables, migration, retour arrière et critères de sortie.

## 14. Prompts de réalisation et gouvernance

Dans le chapitre 19, produis un prompt commun puis un prompt autonome par programme, module, innovation majeure et correction critique. Ajoute des prompts transversaux pour la marque xxk-lockimmo, l’UX, la migration, la sécurité, la revue de code, les tests et la recette finale.

Chaque prompt doit préciser rôle, objectif, sources, IDs, prérequis, périmètres autorisé et interdit, tâches ordonnées, règles métier, sécurité, critères Étant donné / Quand / Alors, commandes de test, preuves, livrables, retour arrière, décision et rapport final. Exécute les lots retenus dans la mission actuelle. Réserve les prompts de reprise aux évolutions différées ou aux contrôles à répéter.

Définis les responsabilités architecture, métier immobilier, comptabilité, backend, frontend, données, IA, sécurité, exploitation, validation indépendante et documentation. En cas de travail parallèle, délimite les fichiers, les contrats partagés et les revues croisées. Ne prétends pas avoir mobilisé des intervenants absents.

## 15. Validation, reprise et livraison

Attribue à chaque programme un statut GO, GO CONDITIONNEL, NO-GO ou NON ÉVALUÉ. Cite les critères, preuves et blocages. Toute dérogation doit préciser le risque résiduel, le responsable, la date limite et l’autorité de validation. Sépare strictement la complétude documentaire de la validation du logiciel.

À chaque lot, mets à jour `00_ETAT_AVANCEMENT.md` avec périmètre traité, fichiers produits, contrôles, éléments restant à examiner et prochaine opération. Après interruption, repars de ce fichier et contrôle les changements de sources.

Livre le dossier, son ZIP contrôlé et, si les outils le permettent, les synthèses `xxk-lockimmo_Synthese_Technique.docx` et `xxk-lockimmo_Synthese_Technique.pdf`. Vérifie l’ouverture de l’archive, les liens et la présence des sources des diagrammes. Exclus le dépôt applicatif et les pièces privées du ZIP.

Livre aussi le code modifié dans la copie de travail et un correctif reproductible `xxk-lockimmo_Mise_a_niveau.patch` contenant les nouveaux fichiers utiles. Vérifie son application sur une copie propre de la référence initiale. À défaut de référence exploitable, fournis une archive distincte des sources assainies, avec manifeste des changements. Fournis les commandes d’installation, migrations, lancement, tests, démonstration et retour arrière. Vérifie le démarrage local et les parcours modifiés.

Dans `reports/avant_apres.md`, relie chaque écart aux fichiers modifiés, au résultat initial, à la cible, au résultat obtenu et aux preuves. Indique les tests non exécutés, les limites du benchmark et les conditions restantes avant production. Dans `reports/demonstration.md`, décris un scénario de trois minutes qui permet à un gestionnaire de constater le bénéfice sur des données fictives.

Termine par les améliorations réellement livrées, les gains mesurés, les avantages concurrentiels démontrés ou restant à confirmer, les fonctions différées et les chemins des livrables. Si le dépôt est inaccessible, précise ce qui manque et indique explicitement que la mise à niveau demeure non réalisée.
