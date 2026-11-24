# 03 — Architecture de sécurité cible

Date : 24 novembre 2026 · Statut : **PROPOSÉ** · aucun code modifié. Répond aux constats de `docs/audit/03_SECURITY_AUDIT.md` (SEC-01 à SEC-18). Principe : **deny-by-default, vérification côté serveur, le périmètre appliqué par le code d'accès aux données**, jamais par le masquage d'un bouton.

## 1. Modèle de menace retenu

| Acteur | Capacité | Défense visée |
|---|---|---|
| Visiteur anonyme | atteindre les pages publiques | authentification obligatoire par défaut ; limitation des tentatives |
| Utilisateur authentifié d'une **autre organisation** | forger identifiants et clés étrangères, rejouer des requêtes | périmètre d'organisation unique, 404 uniforme, formulaires restreints |
| Membre d'une organisation avec un rôle limité | tenter une action hors de ses droits | rôles et permissions vérifiés par action ; audit |
| Site tiers contre un utilisateur connecté | déclencher des requêtes depuis le navigateur | CSRF partout ; aucune action destructive en GET |
| Détenteur d'une sauvegarde ou de l'historique Git | lire des secrets ou des données | secrets hors dépôt ; chiffrement ; rotation |

## 2. Frontière de tenant : un seul chemin d'accès aux données

```mermaid
flowchart LR
    R[Requête authentifiée] --> M[Résolution du membre actif et de l'organisation]
    M --> Q["Accès aux données : OrgScopedQuerySet.pour(requête)"]
    Q --> P{Permission du rôle ?}
    P -- non --> E[404 uniforme + AuditEvent refus]
    P -- oui --> V[Service métier]
    V --> A[AuditEvent - ajout seul]
    V --> D[(PostgreSQL)]
```

Règles :
1. Tout modèle métier hérite d'un modèle abstrait qui porte l'`organisation` ; son gestionnaire **n'expose pas** d'accès non délimité (`objects.all()` n'existe pas sur ces modèles : un accès sans périmètre exige un appel nominatif et réservé aux commandes d'administration).
2. Les vues génériques (liste, détail, création, modification, **suppression par confirmation puis POST**) appliquent le périmètre ; il n'existe plus de `get_model` recopié (cf. audit QL-01).
3. `ScopedModelForm` restreint **automatiquement** chaque `ModelChoiceField` à l'organisation : une clé étrangère forgée est refusée (corrige SEC-02).
4. Les exports, les fichiers et les futures API passent par le **même** QuerySet : pas de second chemin.
5. Un objet d'une autre organisation répond **404**, jamais 403 ni un message révélant son existence (corrige SEC-05).
6. **Test d'architecture** : un test parcourt les routes à paramètre, crée un objet pour l'organisation A et exige un 404 pour l'organisation B ; un second test exige qu'aucune route GET ne supprime. Ils échouent à l'ajout d'une route non conforme.

## 3. Autorisation : RBAC par rôle, contrôles contextuels

- **Rôles configurables par organisation** : un rôle est un ensemble de permissions `module.action` (par exemple `mandat.lire`, `mandat.supprimer`, `document.telecharger`). Les rôles initiaux proposés (gérant, collaborateur, lecture seule) ne sont **pas** universels (REQ-DEC-08) ; ceux de la mission (Owner, Directeur d'agence, Comptable, Technicien, Prestataire, Propriétaire, Locataire, Auditeur) sont des **gabarits** à activer selon le besoin réel.
- **Deny-by-default** : aucune permission, aucun accès. Une vue sans permission déclarée est refusée par un test.
- **Contrôles contextuels (ABAC minimal)**, ajoutés seulement quand un besoin les justifie : périmètre (agence, portefeuille, bien), relation avec l'objet (le propriétaire voit ses biens), sensibilité du document, état de l'objet (un bail clôturé n'est plus modifiable), action demandée.
- **Séparation des tâches** pour les actions financières : une écriture n'est pas validée par son auteur (à décider avec le métier).
- Les permissions sont vérifiées **dans le service métier**, pas seulement dans la vue : une API future ou une commande n'ouvre aucune brèche.

## 4. Identité et sessions

| Sujet | Cible |
|---|---|
| Mots de passe | validateurs actuels conservés ; vérification contre mots de passe compromis (à évaluer) |
| Brute force | limitation par compte et par adresse, verrouillage progressif, journalisation (SEC-08) |
| Sessions | expiration absolue et par inactivité ; révocation à la désactivation d'un membre ; liste des sessions actives |
| E-mail | unicité garantie **en base** (SEC-12, décision D6) ; vérification par lien à jeton |
| MFA | proposée pour les rôles d'administration et d'écriture financière ; non requise au début |
| Invitations | jeton à usage unique, durée limitée, rôle prédéfini, journalisé ; **aucun mot de passe envoyé par e-mail** (SEC-07) |

## 5. Actions destructives

Jamais en GET. Séquence imposée : page de confirmation → POST avec jeton CSRF → permission explicite → contrôle d'appartenance → exécution par le service → `AuditEvent`. Les objets à valeur légale (mandat, bail, document, écriture) sont **supprimés logiquement** et conservés selon la politique de rétention ; une écriture comptable validée n'est jamais supprimée (contre-passation).

## 6. Fichiers

| Contrôle | Cible |
|---|---|
| Stockage | **privé** uniquement, hors racine web ; objet compatible S3 à l'hébergement, chiffrement au repos |
| Téléchargement | autorisation par document, lien temporaire signé, en pièce jointe forcée, entête `X-Content-Type-Options` |
| Validation | extension en liste blanche **et** signature réelle du fichier (type MIME), taille maximale, nom régénéré, aucune écriture hors dossier (prévention du parcours de répertoires) |
| Analyse | antivirus ou analyse à la réception, **quarantaine** avant mise à disposition (à chiffrer) |
| Traçabilité | dépôt, téléchargement et suppression dans l'audit |
| Images (`md_travaux`, logo) | même stockage privé ; plus de `MEDIA_ROOT` public |

## 5bis. Données sensibles

| Donnée | Classification | Traitement cible |
|---|---|---|
| Clés d'accès à des services de paiement (`cle_privee`) | secret | **ne pas stocker en clair** : chiffrement applicatif ou coffre externe ; jamais réaffichée ; rotation (décision D8) |
| Identifiants (SIRET, SIREN, téléphone, IBAN) | personnelle ou professionnelle | `CharField` validés ; masquage à l'affichage ; accès par permission |
| Documents des mandants et locataires | personnelle, parfois sensible | niveau de sensibilité par document ; rétention définie ; suppression documentée |
| Journaux techniques | interne | **aucune donnée personnelle** dans les logs ; identifiants opaques |
| Sauvegardes | contiennent tout | chiffrées ; accès restreint ; **jamais partagées** ; restauration testée |

Principes : minimisation (ne collecter que le nécessaire), rétention définie par type, séparation des environnements, **aucune donnée réelle dans les tests ni dans les échanges**.

## 6bis. Configuration de production

`DEBUG` faux ; `SECRET_KEY` et identifiants par l'environnement uniquement ; `ALLOWED_HOSTS` explicite ; HTTPS imposé avec HSTS progressif (durée courte d'abord) ; cookies `Secure`, `HttpOnly`, `SameSite` ; en-tête de proxy TLS déclaré ; `CSRF_TRUSTED_ORIGINS` explicite ; politique de sécurité du contenu (CSP) en mode rapport puis en application ; `Referrer-Policy` et `Permissions-Policy` ; CORS fermé tant qu'il n'y a pas d'API ; base de données dédiée avec utilisateur à privilèges limités ; `LOGGING` structuré, sans secret. `check --deploy` doit être **propre** et exécuté en intégration continue.

## 7. Audit et journalisation

`AuditEvent` en ajout seul (cf. ADR-0006) : acteur, organisation, action, objet, horodatage, adresse, résultat. Événements : connexion et échecs, invitation, changement de rôle, révocation, lecture et téléchargement de document, suppression, validation d'écriture, refus d'accès. La table n'accepte ni mise à jour ni suppression par l'application ; l'intégrité peut être renforcée par un chaînage de hachage (à décider).

## 8. Tests de sécurité attendus

Utilisateur non authentifié · utilisateur sans permission · utilisateur d'une **autre organisation** · IDOR par identifiant · clé étrangère forgée à la création et à la modification · accès indirect (via une relation) · téléchargement interdit · suppression interdite et suppression en GET · modification interdite · fichier mal typé · limitation de tentatives · en-têtes de production. **Un test n'est jamais présenté comme réussi s'il n'a pas été exécuté.**
