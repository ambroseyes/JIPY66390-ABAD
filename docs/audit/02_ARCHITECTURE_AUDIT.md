# 02 — Audit d'architecture

Date : 24 novembre 2026 · Mission 1 : aucun code modifié. Preuves : **[V]** vérifié par moi · **[R]** relevé par relecture, non revérifié.
Base : `docs/ARCHITECTURE_AS_IS.md` (cartographie complète, dépendances, volumétrie, observations d'exécution).

## 1. Ce qui est sain

| Point | Preuve |
|---|---|
| Monolithe Django cohérent, rendu serveur, déploiement simple | [V] |
| Configuration par l'environnement (clé secrète obligatoire hors débogage, `DEBUG` faux par défaut) | [R] `src/settings.py:10-28` |
| Contexte de requête par instance de vue (la fuite entre utilisateurs est corrigée) | [R] `accounts/utility/request_context.py` |
| Deux modules (`md_reg`, `md_GED`) migrés sur un patron propre : périmètre par compte, formulaires restreints, suppression par POST, tests | [V] tests |
| Aucune fonction de plus de 50 lignes | [V] analyse syntaxique |
| `manage.py check` propre ; 78 tests verts | [V] |

## 2. Constats

| ID | Constat | Preuve | Fichier ou composant | Impact | Gravité | Recommandation | Effort | Dépendances |
|---|---|---|---|---|---|---|---|---|
| AR-1 | **Aucune notion d'organisation** : un compte égale une personne ; la propriété est une clé `user` par fiche | [V] | tous les `models.py` | pas de partage d'équipe ; impossible d'isoler plusieurs agences proprement | HIGH | `Organisation`, `Membre`, rôles, périmètre par `QuerySet` (cf. `architecture/03_SECURITY_ARCHITECTURE.md`) | 30 à 40 h | D2, D3 |
| AR-2 | **CRUD recopié** : 23 méthodes `get_model` quasi identiques dans `md_cptable`, 2 dans `md_extranet` ; groupes de `post` clonés ×9, ×8, ×3, ×2 | [V] analyse syntaxique | `md_cptable/views.py`, `md_extranet/views.py`, `accounts/views.py`, `md_finance/views.py` | **cause directe** des trous de sécurité : chaque copie doit être corrigée à la main | HIGH | vues génériques à périmètre automatique | 16 à 24 h | AR-1 pour l'objectif complet ; utilisable avant avec `user` |
| AR-3 | **Aucune couche service** : règles métier dans les vues et les formulaires | [R] | toutes les applications | règles dupliquées (dates, échéances, `username = email`) ; tests difficiles | MEDIUM | une couche `services` par module, à l'ouverture de chaque module | continu | — |
| AR-4 | **Deux familles de gabarits et de chartes** (`base_app.html` + Serenity contre quatre `base_*` + Bootstrap) | [R] + [V] absence de `doctype` | `templates/`, `md_*/templates/` | interface incohérente, double maintenance | MEDIUM | migration module par module (cf. `05_UX_AUDIT.md`) | ≈ 60 h | — |
| AR-5 | **`md_locative` centrale mais sans écran** ; cycle fragile `md_locative` ↔ `md_extranet` | [R] | `md_locative`, `md_extranet` | toute évolution métier passe par un référentiel vide | MEDIUM | séparer le portail extranet du référentiel ; dépendances unidirectionnelles | 6 à 10 h | décision sur le portail (D5) |
| AR-6 | **Pas d'API** | [R] | — | aucun consommateur possible (PWA, portail, intégrations) | INFO | à ouvrir avec le premier consommateur, pas avant | — | — |
| AR-7 | **Aucune tâche asynchrone ni planifiée** | [R] | — | l'alerte d'échéances n'existe qu'à l'affichage | MEDIUM | commandes de gestion planifiées par le système | 6 à 8 h | Phase 4 |
| AR-8 | **Aucun mécanisme d'événements** | [R] | — | couplage direct entre modules (`annonces` importe quatre applications) | LOW | dispatcher interne + table de sortie | 8 à 10 h | AR-1 |
| AR-9 | **Exploitation absente** : SQLite en dur, ni Docker, ni CI, ni sauvegarde, ni `LOGGING` | [V] | `src/settings.py`, racine | pas de production possible | HIGH | Phase 4 | 23 à 25 h | D4 |
| AR-10 | **Pas de garde architectural** : rien n'empêche un import de couche supérieure | [R] | — | les cycles reviennent | LOW | test d'architecture (imports interdits) | 2 h | modèle de couches validé |
| AR-11 | **Identité** : `auth.User` modifié à l'import (`_unique = True`), migration fantôme `auth` 0013, `accounts` avant `django.contrib.auth` dans `INSTALLED_APPS` | [V] texte, migration | `accounts/models.py:11`, `src/settings.py:36-40` | unicité de l'e-mail non garantie ; fragile aux mises à jour | MEDIUM | décision D6 ; contrainte portée par un profil ou modèle personnalisé | 6 à 8 h | D3, D6 |
| AR-12 | **`md_cptable/views.py` : 880 lignes** (plafond souple 800) | [V] | `md_cptable/views.py` | lisibilité | LOW | se résout avec AR-2 | 4 h | AR-2 |

## 3. Dépendances et couplage

Graphe relevé par relecture [R] : `annonces → md_finance, md_GED, md_reg, md_travaux` · `md_reg → md_locative` · `md_GED → md_locative, md_syndic, md_reg` · `md_cptable → accounts, md_locative` · `md_finance → md_cptable, md_locative, md_syndic` · `md_travaux → md_locative, md_syndic` · `md_etat_lieu → md_locative` · `md_extranet → md_locative, accounts` · `md_locative → md_extranet`.
Couplage notable : `md_GED/forms.py` importe un utilitaire d'interface de `md_reg.forms` (une dépendance d'un module métier vers un autre pour un détail de style). La cible (couches à dépendances descendantes, communication par événements) est dans `architecture/01_GLOBAL_ARCHITECTURE.md` §4.

## 4. Extensibilité et maintenabilité

Ajouter un module aujourd'hui revient à copier un CRUD (AR-2) et à choisir entre deux familles de gabarits (AR-4). La charge de maintenance est dominée par la duplication, pas par la taille : 5 800 lignes applicatives, mais 47 fonctions dans 6 groupes de clones. Le projet est **petit et réparable** ; il n'a pas besoin d'une nouvelle architecture, mais d'un mécanisme d'accès aux données unique.
