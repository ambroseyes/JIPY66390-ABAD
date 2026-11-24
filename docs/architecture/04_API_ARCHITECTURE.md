# 04 — Architecture de l'API

Date : 24 novembre 2026 · Statut : **PROPOSÉ** · aucun code modifié. **Aucune API n'est construite avant qu'un consommateur existe** (ADR-0002) : ce document fixe les conventions pour qu'elles ne se décident pas au cas par cas le jour venu.

## 1. Quand et comment

| Question | Décision |
|---|---|
| Quand ouvrir l'API ? | au premier consommateur réel : portail propriétaire ou locataire, application mobile ou PWA, intégration tierce |
| Avec quoi ? | Django REST Framework, ajouté à ce moment-là ; l'API est une **seconde porte** sur les mêmes services métier, jamais une seconde logique |
| Surface | minimale : un module à la fois, seulement les ressources utilisées par le consommateur |
| Sécurité | mêmes permissions, même périmètre d'organisation, même audit que l'interface web |

## 2. Conventions

| Sujet | Convention |
|---|---|
| Style | REST, ressources au pluriel (`/api/v1/mandats/`, `/api/v1/mandats/{id}/echeances/`), JSON |
| Versionnement | préfixe `/api/v1` ; une version majeure n'est retirée qu'après une période annoncée ; champs ajoutés sans changement de version, champs retirés ou changés de sens = nouvelle version |
| Identifiants | UUID, jamais d'identifiants séquentiels exposés (corrige l'énumération) |
| Pagination | par curseur pour les listes qui croissent ; `page` et `limite` bornés (maximum fixé) ; réponse avec `suivant` |
| Filtres et tri | paramètres explicites et listés ; tout filtre inconnu = 400 ; tri sur champs indexés seulement |
| Validation | la même que le formulaire : une règle métier vit dans le service, pas dans le sérialiseur |
| Erreurs | format `application/problem+json` : `type`, `title`, `status`, `detail`, `instance`, et `errors` par champ ; 404 uniforme pour un objet hors périmètre ; jamais de trace technique |
| Authentification | session pour un client web de première partie ; **jeton à portée limitée et durée courte** pour les intégrations ; pas de clé d'API sans rotation |
| Permissions | vérifiées dans le service ; `deny-by-default` |
| Idempotence | en-tête `Idempotency-Key` obligatoire sur les créations sensibles (paiement, écriture, envoi) ; clé conservée avec la réponse pour rejouer sans doublon |
| Limitation de débit | par jeton et par organisation ; réponse 429 avec `Retry-After` |
| Documentation | schéma OpenAPI généré (drf-spectacular), publié à l'authentification seulement, versionné avec le code ; test qui échoue si le schéma change sans nouvelle version |
| Concurrence | `ETag` ou numéro de version sur les ressources modifiables ; 409 en cas de conflit |
| Journalisation | identifiant de corrélation dans chaque réponse ; `AuditEvent` pour les écritures |

## 3. Webhooks

À ouvrir seulement quand un abonné existe (ADR-0007).

| Sujet | Convention |
|---|---|
| Source | table d'événements métier (`05_EVENTS_ARCHITECTURE.md`) ; un abonnement choisit des types d'événements |
| Livraison | au moins une fois ; chaque événement porte un identifiant stable pour dédoublonner |
| Authenticité | signature HMAC de la charge avec horodatage ; fenêtre de validité courte ; rotation du secret |
| Fiabilité | reprises avec attente croissante ; désactivation automatique après échecs répétés ; journal des livraisons consultable |
| Contenu | identifiants et état, **pas de donnée personnelle superflue** ; le destinataire relit la ressource via l'API |

## 4. Exemple de forme (illustratif)

```
GET /api/v1/mandats/?statut=actif&limite=50
→ 200 { "resultats": [ {"id": "…", "numero": "…", "debut": "2026-01-01", "fin": "2027-01-01", "statut": "actif"} ],
        "suivant": "curseur-opaque" }

POST /api/v1/mandats/   (Idempotency-Key: …)
→ 201 Location: /api/v1/mandats/{id}/
→ 422 application/problem+json { "status": 422, "title": "Données invalides", "errors": { "fin": ["Doit suivre la date de début."] } }
```

## 5. Ce qui est exclu

GraphQL ; API publique non authentifiée ; exposition directe des modèles internes (`FICHE_*`) : les ressources suivent le **modèle de domaine** (`02_DOMAIN_MODEL.md`), pas la structure actuelle des tables.
