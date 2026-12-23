# 23 — Journal de sécurité centralisé (SEC-19)

Une seule piste : `audit.AuditEvent` (table `audit_auditevent`, ajout seul : ORM, déclencheurs SQLite/PostgreSQL de la migration 0002/0004, ADR-0006). Aucune seconde table n'a été créée. Écriture : `audit.services.record` (via `securite.journal.consigner`). Une panne d'écriture est journalisée et n'interrompt pas l'utilisateur ; un appel invalide (clé évoquant mot de passe, jeton, secret, clé) lève `ValueError`.

## Structure d'un événement

| Exigence | Colonne |
|---|---|
| identifiant | `id` |
| date UTC | `horodatage` (`USE_TZ=True`, `TIME_ZONE=UTC`) |
| utilisateur | `acteur_id` (entier, sans clé étrangère : la suppression d'un compte n'efface rien) |
| organisation | `organisation_id` (agence active de l'acteur) |
| action | `action` (liste fermée `audit.models.Action`) |
| ressource | `objet_type`, `objet_id` |
| résultat | `resultat` : `succes` / `echec` / `refus` |
| corrélation | `correlation_id` — **nouveau** (migration `audit/0013`, additive, réversible) : identifiant de la requête (`X-Request-ID`, le même que les journaux applicatifs JSON) |
| complément | `adresse_ip`, `details` (JSON filtré) |

## Ce qui est journalisé

| Événement | Action | Source | Nouveau ? |
|---|---|---|---|
| Connexion réussie / échouée (application) | `connexion` (+ `resultat`) | `accounts/views.py`, `identites/session.py` | existant |
| Échec de connexion de l'administration | `connexion` / `echec` / `{"canal":"administration"}` (ni identifiant ni mot de passe) | `securite/signaux.py` | **oui** |
| Blocage par trop d'échecs | `connexion_bloquee` | accounts, `admin_throttle` | existant |
| Activation, vérification, échec, verrouillage du second facteur | `mfa_active`, `mfa_reussi`, `mfa_echec` | `securite/mfa.py` | **oui** |
| Utilisation / régénération d'un code de secours | `mfa_code_secours` | idem | **oui** |
| Réinitialisation du second facteur | `mfa_reinitialise` | commande `mfa_reinitialiser` | **oui** |
| Ré-authentification (succès, échec, refus) | `reauthentification` | `securite/views.py` | **oui** |
| Création de compte privilégié ; privilège accordé ou retiré | `compte_privilegie` (avant/après de `is_staff`, `is_superuser`) | signal `post_save` utilisateur | **oui** |
| Groupes / permissions modifiés | `permissions_modifiees` (relation, opération, nombre) | signaux `m2m_changed` | **oui** |
| Élévation de privilège refusée | `elevation_refusee` | `securite/garde_privileges.py` | **oui** |
| Actions d'administration (ajout, modification — noms de champs —, suppression, action groupée) | `action_administration` | `securite/administration.py` | **oui** |
| Expiration de la session d'administration | `session_admin_expiree` | middleware | **oui** |
| Révocation de sessions | `sessions_revoquees` (nombre) | `core/sessions.py` (+4 lignes) | **oui** |
| Accès refusés | `refus_acces` | `core/permissions.py`, `core/middleware.py` | existant |
| Téléchargements de documents (GED, états des lieux, preuves, quittances, relances, portail externe, dépôts) | `telechargement_document` | vues concernées | existant |
| Modifications financières : règlement et relance de loyer ; création/modification de toute fiche `md_finance`, `md_cptable` | `reglement_loyer`, `relance_loyer`, `modification_financiere` (`creation` seulement) | vues ; signal `post_save` | partiellement nouveau |
| Suppressions d'objets métier `md_*` | `suppression` | `audit/signals.py` | existant |
| Membres, rôles, invitations, agence active, règles de conformité | actions existantes | core | existant |

## Ce qui n'est PAS journalisé (volontairement ou faute de couverture)

- **Jamais** : mot de passe, secret TOTP, code TOTP ou de secours saisi, jeton complet, cookie ou clé de session, contenu de document, valeurs des champs modifiés, identifiant de connexion saisi pour un échec d'administration.
- Les **lectures** de listes et de fiches (hors téléchargements) ne sont pas journalisées.
- Les modifications financières ne sont journalisées que si une requête authentifiée les provoque (pas les scripts, imports, commandes) et seulement pour `md_finance` / `md_cptable` ; une modification de loyer hors de ces applications ne l'est que par `reglement_loyer`/`relance_loyer`. **Non vérifié** : la liste exhaustive des écritures financières des autres modules.
- Les échecs de connexion de l'application sont journalisés sans acteur (compte inconnu ou non) ; le compteur par compte reste dans le cache.
- Le refus d'une élévation sur une relation M2M peut perdre sa ligne d'audit si l'opération enveloppante est annulée ; il reste dans le journal applicatif `securite.privileges`.
- Événements antérieurs à la migration : `correlation_id` vide.
- Mise en œuvre PostgreSQL du rôle d'exécution en ajout seul : la colonne est ajoutée par la migration (rôle propriétaire) ; l'attribution `INSERT` seul du rôle d'exécution n'a pas été exécutée ici (SQLite).

## Tests
`tests/test_securite_journal.py` (7). RED/GREEN : voir la matrice. La révocation de sessions a été prouvée en RED réel (événement absent) ; la corrélation, l'échec d'administration et la modification financière en RED simulé (récepteurs et fonction de corrélation neutralisés), faute d'état antérieur exécutable des mêmes tests.

## Incident de migration découvert et corrigé en cours de route (LOG-03)
Ajouter `correlation_id` fait reconstruire la table par SQLite, ce qui **supprime les déclencheurs d'ajout seul** (ADR-0006). Le test existant `tests.test_audit.AppendOnlyTests.test_the_database_itself_refuses_update_and_delete` l'a révélé (RED réel : `DatabaseError not raised` ×2, `0 != 1`). La migration `audit/0013` repose maintenant les déclencheurs (avance et retour arrière, vérifié sur une base SQLite jetable : `migrate` → `migrate audit 0012` → `migrate`, déclencheurs présents à chaque étape). PostgreSQL : `ADD COLUMN` ne touche pas aux déclencheurs de la migration 0004 (non exécuté ici). Statut : FIXED AND VERIFIED (SQLite).
