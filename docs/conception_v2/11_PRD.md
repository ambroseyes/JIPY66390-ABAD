# 11 — PRD (Product Requirements Document)

Version de travail · 22/12/2026 · périmètre : **produit XXL‑Lockimmo sur socle Django consolidé**. Statuts d'exigence : **EXISTANT** (déjà dans le code), **À FIABILISER** (présent mais non prouvé/complet), **PROPOSÉ** (nouveau), **GELÉ**.

## 1. Vision

Offrir aux professionnels de l'immobilier francophones (agences, administrateurs de biens, gestionnaires, bailleurs) une plateforme SaaS **fiable, traçable et cloisonnée par agence** pour la gestion locative, la comptabilité mandant, la documentation et la conformité — avec une différenciation fondée sur la **fiabilité financière**, la **conformité prouvable** et l'**intelligence documentaire gouvernée**, plutôt que sur l'accumulation de modules.

## 2. Problème & proposition de valeur

Les gérants jonglent entre outils dispersés (compta, GED, courriers, conformité) sans traçabilité ni preuve. XXL‑Lockimmo réunit le cycle locatif complet avec des **journaux immuables** (loyers, écritures, décisions), une **isolation stricte par agence** et une **chaîne de preuve** (conformité, documents), ouvrant la voie à des automatisations **gouvernées** (validation humaine, niveaux d'autonomie).

## 3. Personas (voir `09`)
Gérant (GER), Collaborateur (COL), Lecture seule (LEC), Propriétaire portail (PROP), Locataire portail (LOC), Admin plateforme (ADM). Types d'activité : agence, administrateur de biens, gestionnaire locatif, bailleur, promoteur, artisan.

## 4. Objectifs produit (mesurables)

| Obj. | Cible | Indicateur |
|---|---|---|
| O1 Fiabilité livraison | Suite verte reproductible, recette navigateur des parcours critiques | 0 échec non justifié ; E2E verts |
| O2 Isolation données | Aucun accès transversal inter‑agences | tests négatifs systématiques verts |
| O3 Fiabilité financière | Équilibre comptable garanti, rapprochement loyers↔écritures | écarts = 0 sur jeux de test |
| O4 Conformité prouvable | Règles sourcées/datées + dossier de preuve | % échéances avec preuve ; règles validées juriste |
| O5 Time‑to‑value | Création agence → premier bail → première quittance | durée du parcours mesurée |

## 5. Périmètre

### 5.1 Inclus (produit commercialisable visé)
| Domaine | Exigence clé | Statut | US |
|---|---|---|---|
| Compte & organisation | inscription 3 profils, multi‑agences, rôles, invitations, sessions | EXISTANT (durcir) | A1‑A6 |
| Identités fédérées | OAuth/OIDC, liaison, ré‑auth | EXISTANT (brancher fournisseurs) | A7 |
| Conformité CGU | ré‑acceptation forcée, acceptation immuable | EXISTANT | A8 |
| Abonnement SaaS | plans, quotas, cycle de vie, changement de formule, paiements | EXISTANT (paiement réel) | B1‑B4 |
| Patrimoine & mandats | propriétaires, biens, immeubles, mandats | EXISTANT | C1‑C2 |
| Prêts | prêts + échéanciers, simulation | À FIABILISER (amortissement) | C3 |
| Baux & cycle de vie | bail, transitions tracées | EXISTANT | D1 |
| Loyers | échéancier, règlements immuables, quittances PDF | EXISTANT | D2‑D4 |
| Pilotage financier | relevés, trésorerie, rentabilité, rapprochement | À FIABILISER | D5, I3 |
| Relances | multi‑niveaux, validation humaine, PDF/e‑mail | EXISTANT (e‑mail réel) | D6 |
| Lecture de bail | dépôt + extraction + confirmation | À FIABILISER (OCR) | D7 |
| Entrée locataire | workflow par étapes | EXISTANT | D8 |
| États des lieux | pièces, photos, réserves, validation, export | EXISTANT (parcours mobile) | E1‑E3 |
| GED | classeurs, documents privés, rattachements | EXISTANT (MIME/antivirus) | F1‑F3 |
| Conformité | échéances, règles versionnées, dossier de preuve | À FIABILISER (matrice juriste) | G1‑G3 |
| Travaux & sinistres | dossiers, interventions, OS, devis | À FIABILISER (écrans, legacy) | H1‑H2 |
| Comptabilité | plan, journaux, périodes, écritures immuables, grand‑livre | À FIABILISER (sécurité, liaison) | I1‑I3 |
| Portail externe | accès par jeton, bornage par bail/pièce | EXISTANT | J1‑J2 |
| Accueil & graphe | tableau d'échéances, graphe métier, autonomie | À FIABILISER | K1‑K3 |

### 5.2 Hors périmètre (GELÉ — ne pas commercialiser)
Syndic/copropriété (`md_syndic`), transaction (`md_transaction`), location saisonnière, IA opérationnelle autonome, OCR automatique non supervisé, paiements/OAuth/e‑mails **non** réellement connectés. → présentés en **roadmap** uniquement (critère de préparation commerciale §8).

## 6. Exigences non fonctionnelles

| Catégorie | Exigence |
|---|---|
| Sécurité | deny‑by‑default ; vérif. serveur de toutes permissions ; isolation tenant systématique ; protection IDOR/CSRF/XSS/SSRF/injections ; fichiers privés ; secrets hors dépôt ; audit des actions sensibles ; MFA pour accès sensibles (PROPOSÉ) |
| Confidentialité (RGPD) | hébergement UE ; stockage privé + URL signées ; minimisation ; traçabilité des accès documents |
| Fiabilité | journaux immuables ; idempotence ; transactions atomiques ; rollback ; sauvegardes restaurables prouvées |
| Performance | pagination ; `select_related`/`prefetch_related` ; requêtes bornées ; index ciblés ; cache partagé |
| Accessibilité | WCAG 2.2 AA ; contrastes calculés (déjà testés) |
| Observabilité | logs structurés, correlation ID, métriques, traces, `/healthz` `/readyz` `/metrics` |
| Internationalisation | FR par défaut (`fr-fr`) ; UTC en base ; multilingue FR/EN amorcé (`profils.Langue`) |
| Juridique | règles de conformité et documents contractuels **validés par un juriste** avant usage opposable |

## 7. Règles produit (garde‑fous non négociables)
1. « Route disponible » ≠ « fonctionnalité prête » : maturité prouvée par parcours complet + tests + intégration réelle.
2. Aucune suppression destructive de données à valeur comptable/juridique (extourne/annulation/historisation).
3. Aucune automatisation sensible sans niveau d'autonomie réglable et validation humaine possible.
4. L'IA n'arrive **qu'après** un cœur financier fiable ; elle assiste, ne décide pas (conformité, écritures).
5. Les règles juridiques ne sont jamais présentées comme universelles : sourcées, datées, territorialisées.

## 8. Critères de préparation commerciale (Definition of Ready to Sell)
- Parcours commercialisés testés E2E avec comptes représentatifs.
- Isolation inter‑agences prouvée par tests négatifs.
- Documents légaux (CGU, mentions, confidentialité, DPA, cookies) publiés selon le périmètre.
- Intégrations annoncées (paiement, OAuth, e‑mail) réellement connectées ; simulations étiquetées.
- Sauvegardes restaurables + plan de reprise documenté.
- Fonctions non disponibles exclues des promesses ou affichées « à venir ».

## 9. Décisions produit ouvertes (à trancher)
| # | Question | Recommandation |
|---|---|---|
| D1 | Cible Django consolidé vs bascule FastAPI/Vue | **Django consolidé maintenant** ; API `/api/v1` d'abord ; découplage front plus tard |
| D‑MARQUE | Proximité « XXL‑Lockimmo » / « LOCKimmo » | recherche d'antériorité avant décision de marque |
| D‑SYND | Syndic/transaction : construire ? | non sans validation produit + entretiens |
| D3 | Données de production à conserver ? | établir avant toute migration de tenancy |
| D‑JUR | Validation juridique de la matrice de conformité | requise avant mise en service |
