# 15 — Gap map & feuille de route

## 1. Gap map par capacité (code réel vs promesse)

Légende : ✅ réalisé · 🟡 amorcé/à fiabiliser · 🔴 manquant/cassé · ⛔ gelé.

| Capacité | Code | Testé | Intégration réelle | Verdict | Priorité |
|---|:--:|:--:|:--:|---|---|
| Multi‑agences (Organisation/Membre/Rôles) | ✅ | 🟡 | — | isolation à prouver | P0 |
| Isolation inter‑agences (tables globales) | 🟡 | 🔴 | — | **risque confidentialité** | P0 |
| Authentification + sessions | ✅ | 🟡 | — | durcir (MFA, anti‑énum.) | P1 |
| Identités OAuth/OIDC | ✅ | 🟡 | 🔴 | fournisseurs à brancher | P3 |
| Abonnement SaaS | ✅ | 🟡 | 🔴 | paiement réel manquant | P3 |
| Baux + cycle de vie | ✅ | 🟡 | — | fiabiliser | P1 |
| Loyers (échéancier, règlements, quittances) | ✅ | 🟡 | — | fiabiliser + e‑mail réel | P1 |
| Relances | ✅ | 🟡 | 🔴 | envoi e‑mail désactivé | P1/P3 |
| Comptabilité partie double | ✅ | 🟡 | — | liaison loyers↔écritures ; `cle_privee` ⚠ | P0/P1 |
| Pilotage financier (trésorerie, rentabilité, rapprochement) | 🟡 | 🔴 | — | définir données/période | P1 |
| États des lieux | ✅ | 🟡 | 🔴 | parcours mobile/photo | P1/P2 |
| GED privée | ✅ | ✅ | — | MIME/antivirus/versioning | P2 |
| Conformité + preuve | ✅ | 🟡 | 🔴 | **matrice juriste** | P0(jur.)/P2 |
| Travaux/sinistres | 🟡 | 🔴 | — | écrans manquants, legacy | P2 |
| Extranet | 🟡 | 🟡 | 🔴 | inscription désactivée | P2 |
| Mandats | ✅ | ✅ | — | ok | — |
| Accueil/échéances | ✅ | ✅ | — | factoriser | — |
| Property graph | 🟡 | 🔴 | — | compléter | P3 |
| Événements outbox | ✅ | 🟡 | 🔴 | worker à câbler | P2/P3 |
| Tâches + autonomie | 🟡 | 🟡 | 🔴 | compléter | P3 |
| OCR/lecture de bail | 🟡 | 🔴 | 🔴 | moteur à brancher | P2 |
| AI Gateway / agents | 🔴 | — | — | interface seule | P4 |
| Syndic / Transaction | ⛔ | — | — | gelés | — |
| API `/api/v1` | 🔴 | — | — | à exposer | P2/P3 |
| Observabilité (logs struct./traces) | 🟡 | 🟡 | — | enrichir | P1 |
| Sauvegarde/restauration/rollback | 🟡 | 🟡 | 🔴 | prouver | P0/P1 |

## 2. Écarts documentation ↔ code (rappel)
Le corpus `docs/` (24–26 nov.) décrit un état **antérieur** (voir `01 §4`). Action : marquer `ARCHITECTURE_AS_IS.md`, `FEATURE_INVENTORY.md`, `02_DOMAIN_MODEL.md`, `IMPLEMENTATION_STATUS.md` comme **historiques** et renvoyer vers ce dossier v2 ; réaligner les chiffres sur le commit livré (annexe B du diagnostic).

## 3. Feuille de route (jalons de maturité, pas des dates)

Une phase ne passe à la suivante que lorsque ses **critères de sortie** sont **prouvés**.

### P0 — Stabilisation & sécurité de livraison *(prérequis à tout)*
- Rotation/révocation des secrets exposés ; checkout propre ; scan de secrets.
- Suite de tests **verte** reproductible (corriger cache/rate‑limit, exécution aléatoire).
- Isolation inter‑agences : tests négatifs systématiques ; rattacher les tables globales (selon D3).
- `cle_privee` carte : chiffrer/retirer (D8).
- HTTPS/HSTS/CSP ; cookies sûrs ; correction Caddy.
- Recette PostgreSQL de base ; sauvegarde restaurable prouvée.
- Publication des documents légaux manquants ; matrice conformité validée par un juriste (avant ouverture commerciale).
- **Sortie** : dépôt propre, suite verte, parcours critiques vérifiés, aucun défaut critique ouvert.

### P1 — Cœur métier fiable
- Moteur financier : liaison loyers↔écritures, balance, rapprochements, pilotage (trésorerie/rentabilité définies).
- Baux/loyers/relances fiabilisés ; EDL bout‑en‑bout ; performances (N+1, index, pagination).
- Généraliser la couche services sur `md_cptable`/`md_locative` (par caractérisation).
- Observabilité : logs structurés + correlation ID.
- **Sortie** : opérations financières et inter‑agences démontrées par tests + E2E.

### P2 — Documents & conformité
- Chaîne documentaire (MIME/antivirus/versioning/recherche) ; OCR supervisé (`DepotBail`).
- Moteur de conformité branché + dossier de preuve ; règles versionnées validées.
- Reconcevoir l'extranet (jetons) ; compléter travaux/sinistres.
- API `/api/v1` (premiers domaines).
- **Sortie** : qualité d'extraction mesurée, règles juridiquement validées, preuve générée.

### P3 — Workflows & intégrations réelles
- Worker outbox + file de tâches éprouvés ; paiements réels, OAuth réels, e‑mails bout‑en‑bout, webhooks signés.
- Property graph complété ; API élargie.
- **Sortie** : intégrations testées avec fournisseurs réels ; reprise/supervision en place.

### P4 — IA gouvernée
- AI Gateway réalisée ; agents métier bornés ; reporting assisté explicable.
- **Sortie** : cas d'usage bornés, mesures de précision/sécurité/coût, approbations humaines.

## 4. Dépendances de décisions
```
D3 (données prod ?) ──▶ C1 unification tenancy ──▶ P0/P1
D8 (clé carte)      ──▶ P0 sécurité
D‑JUR (matrice)     ──▶ P0 avant vente / P2
D1 (Django vs FastAPI) ──▶ cadre de toute la cible (par défaut : Django consolidé)
```
