# 14 — Améliorations & innovations

Chaque élément : **problème → proposition → bénéfice → garde‑fou → effort → ancrage code**. Le classement suit la discipline du diagnostic : fiabiliser d'abord, innover ensuite. Les innovations sont **majoritairement déjà amorcées** — il s'agit de les finir, pas de les inventer.

## A. Améliorations transverses (fondations)

| # | Problème | Proposition | Bénéfice | Garde‑fou | Effort | Ancrage |
|---|---|---|---|---|---|---|
| AM‑1 | Isolation inter‑agences non prouvée (tables globales) | Rattacher à `organisation` + tests négatifs systématiques | Confidentialité, confiance SaaS | migration réversible, D3 | M‑L | tables `FICHE_*` globales |
| AM‑2 | Suite non verte, tests dépendants de l'ordre | Fixtures isolées, namespace cache, exécution aléatoire, matrice PostgreSQL | Livraison fiable | ne pas masquer un échec | M | `test_siret.py` |
| AM‑3 | Secrets exposés, archive impure | Rotation/révocation, checkout propre, scan secrets, manifeste de livraison | Sécurité, partage possible | rotation ≠ nettoyage git | M | `.env`, historique git |
| AM‑4 | En‑têtes/transport incomplets | HSTS/CSP/Permissions‑Policy, cookies sûrs, HTTP→HTTPS (Caddy) | Surface d'attaque réduite | CSP progressive | S‑M | `EnTetesSecuriteMiddleware` |
| AM‑5 | Vues grasses, logique dispersée | Extraire services/selectors/policies par caractérisation | Maintenabilité (ISO 25010) | tests avant refactor | L | `md_cptable`, `md_locative` |
| AM‑6 | Rate‑limit par processus | Backend partagé Redis, clés par user/IP | Protection réelle multi‑worker | limites bornées, tests isolés | S | throttle connexion |
| AM‑7 | Perf : N+1, listes non paginées | `select_related`/`prefetch`, pagination, index ciblés | Temps de réponse | mesurer avant/après | M | comptage GED, listes |
| AM‑8 | Observabilité partielle | Logs structurés + correlation ID + traces OTel | Incidents traçables bout‑en‑bout | coût maîtrisé | M | `observabilite.py`, sondes |
| AM‑9 | Typages faibles hérités | Migrer `duree_pret`, montants `md_travaux` vers types corrects | Intégrité des calculs | migration testée | S‑M | `md_finance`, `md_travaux` |
| AM‑10 | GED sans MIME/antivirus/versioning | Contrôle MIME + antivirus + versioning + recherche plein‑texte | Sûreté documentaire | stockage privé maintenu | M | `md_GED/validators.py` |

## B. Innovations différenciantes (déjà amorcées — à finir)

### IN‑1 — Moteur financier immobilier fiable *(socle critique)*
- **Problème** : compta en partie double présente mais pas reliée bout‑en‑bout ni prouvée.
- **Proposition** : domaine comptable autonome ; chaque règlement de loyer produit une écriture équilibrée ; balance, grand‑livre, rapprochements ; comptes propriétaires, honoraires, dépôts, impayés ; `Decimal`, ISO 4217, arrondi explicite.
- **Bénéfice** : différenciation #1 (fiabilité financière prouvable).
- **Garde‑fou** : aucune modification destructive (extourne) ; le **taux d'encaissement n'est pas un rendement**.
- **Effort** : L. **Ancrage** : `md_cptable` (écritures immuables), `md_locative` (mouvements, rapprochement).

### IN‑2 — Moteur de conformité & dossier de preuve
- **Problème** : conformité souvent déclarative, non traçable.
- **Proposition** : règles **sourcées, versionnées, datées, territorialisées** ; chaque évaluation conserve règle+source+version+entrées+résultat+réserves+preuve ; timeline de conformité ; séparer base de connaissances / moteur / preuves.
- **Bénéfice** : conformité **opposable** (après validation juriste), rare chez les concurrents.
- **Garde‑fou** : moteur **fail‑closed** ; l'IA signale, ne déclare jamais seule conforme ; juridictions séparées (France vs autres).
- **Effort** : M‑L. **Ancrage** : `md_conformite` (`RegleConformite`, `EcheanceConformite`, `dossier-preuve`).

### IN‑3 — Document Intelligence (lecture assistée)
- **Problème** : ressaisie des baux, erreurs, lenteur.
- **Proposition** : chaîne ingestion→format→antivirus→prétraitement→OCR→extraction structurée→score de confiance→**validation humaine**→GED.
- **Bénéfice** : productivité, qualité des données.
- **Garde‑fou** : une extraction ne modifie jamais directement un bail ni ne crée d'écriture sans contrôle (ADR‑0016).
- **Effort** : M (brancher un moteur). **Ancrage** : `DepotBail`, `ChampBailExtrait`.

### IN‑4 — Property Intelligence Graph
- **Problème** : dépendances d'un bien/bail/sinistre difficiles à retrouver.
- **Proposition** : graphe **relationnel** PostgreSQL reliant biens, lots, propriétaires, locataires, baux, équipements, documents, paiements, travaux, obligations, événements ; vues de lecture + recherche + score de qualité des données.
- **Bénéfice** : impact d'un événement (fin de bail, sinistre, impayé, échéance) visible d'un coup.
- **Garde‑fou** : liens gouvernés par le modèle, pas par l'IA ; pas de moteur de graphe dédié au départ.
- **Effort** : M. **Ancrage** : `core/graphe.py`, routes `/graphe/*`.

### IN‑5 — Opérations gouvernées par niveaux d'autonomie
- **Problème** : automatiser sans perdre le contrôle ni la confiance.
- **Proposition** : chaque action automatisable a un **niveau d'autonomie** réglable par agence ; tâches à risque élevé exigent une validation humaine ; file de tâches idempotente, tentatives bornées, dead‑letter.
- **Bénéfice** : automatisation progressive et sûre (relances, alertes, échéances).
- **Garde‑fou** : validation humaine, journal, budget, arrêt ; rien d'automatique sans réglage explicite.
- **Effort** : M. **Ancrage** : `core.Tache`, `ReglageAutonomie`, relances proposées.

### IN‑6 — IA agentique métier *(après IN‑1)*
- **Proposition** : agents spécialisés bornés — Property, Lease, Finance, Compliance, Document, Maintenance, Reporting, Executive — tous derrière une **AI Gateway** (identité, droits, outils autorisés, journalisation, budget, politique de données, validation humaine, arrêt).
- **Bénéfice** : assistance explicable et contrôlée (synthèses, détections d'incohérences, préparation de rapprochements).
- **Garde‑fou** : aucun accès global implicite ; l'IA assiste, ne décide pas ; traçabilité des appels d'outils ; pas d'IA avant cœur financier fiable.
- **Effort** : L. **Ancrage** : ADR‑0012 (interface définie).

### IN‑7 — Workflow Engine léger
- **Proposition** : moteur de workflow léger (états, transitions, tâches différées, reprises) au‑dessus de l'outbox existante ; Transactional Outbox, idempotence, dead‑letter, journal d'exécution.
- **Bénéfice** : parcours métier robustes (entrée locataire, cycle bail, relances, conformité).
- **Garde‑fou** : éviter Celery/brokers/microservices tant que le besoin ne le justifie pas (ADR‑0008).
- **Effort** : M. **Ancrage** : `core/machine.py`, `EvenementMetier`, `EntreeLocataire`/`EtapeEntree`.

### IN‑8 — Portail externe sécurisé généralisé
- **Proposition** : étendre le modèle `AccesExterne` (jeton haché, expirable, révocable, périmètre borné par bail/pièce) à tous les parcours externes ; **reconcevoir l'inscription extranet** sur ce modèle (aujourd'hui désactivée pour raison de sécurité).
- **Bénéfice** : accès locataire/propriétaire/prestataire sans mot de passe, traçable.
- **Garde‑fou** : aucun mot de passe par e‑mail ; périmètre minimal ; révocation.
- **Effort** : S‑M. **Ancrage** : `AccesExterne`, `DroitAcces`, `DroitPiece`.

## C. Différenciation (synthèse)
La défendabilité ne vient pas du nombre de modules mais de **fonctions fiables, mesurables et difficiles à reproduire** : fiabilité financière prouvable (IN‑1), conformité opposable (IN‑2), intelligence documentaire contrôlée (IN‑3), graphe métier (IN‑4) et automatisations gouvernées (IN‑5/6). Face à LOCKimmo, VILOGI, Rentila, Matera, Buildium/AppFolio, c'est la **traçabilité de bout en bout** (journaux immuables + preuve + audit) qui constitue le fossé le plus défendable — à condition de la **prouver** (tests, recette, démonstrations).
