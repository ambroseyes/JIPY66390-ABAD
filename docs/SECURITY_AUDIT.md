# SECURITY_AUDIT — audit de sécurité de JIPY66390-ABAD

> **Version synthétique de la première mission.** La version détaillée, à jour et avec la gravité CRITICAL à INFORMATIONAL, est `docs/audit/03_SECURITY_AUDIT.md` ; en cas d'écart, **elle prévaut**.

Date : 24 novembre 2026. Analyse **en lecture seule** plus quelques exécutions dans une copie jetable. Aucune valeur secrète n'est reproduite ici.
Preuves : **[V]** vérifié par moi (commande, exécution, analyse syntaxique) · **[R]** relevé par une relecture de code, non revérifié.
Statuts : CONFIRMÉ PAR LE CODE · OBSERVÉ À L'EXÉCUTION · DÉDUIT · À VÉRIFIER · BLOQUÉ (action humaine).
Invariants : numéros de `PROJECT_INVARIANTS.md` (n° 11 isolation, n° 12 fichiers privés, n° 13 CSRF, n° 14 GET non destructif, n° 15 rien d'inventé, n° 16 unicités par compte).

## 1. Constats, par gravité

| # | Gravité | Constat | Statut | Preuve | Invariant | Effort de correction* |
|---|---|---|---|---|---|---|
| S1 | **ÉLEVÉE** | **Accès par identifiant sans filtre de compte dans l'extranet** : `InscriptionExtranet` et `DesinscriptionExtranet` font `FICHE_PROPRIETAIRE_locat.objects.get(id=user_id)` (`md_extranet/views.py:143` et `192`). N'importe quel compte connecté peut inscrire ou désinscrire un propriétaire d'un autre compte et déclencher l'envoi d'e-mails à son adresse. Les identifiants sont séquentiels. | CONFIRMÉ PAR LE CODE | [V] | n° 11 | 3 h |
| S2 | **ÉLEVÉE** | **Clés étrangères non restreintes dans les formulaires** : `md_cptable`, `md_finance`, `md_travaux` et `md_extranet` n'ont ni `__init__(user)` ni filtrage des querysets ; seuls `md_reg` et `md_GED` le font. Un utilisateur peut lier sa fiche à l'objet d'un autre compte en forgeant l'identifiant (classe comptable, propriétaire, prêt…). Cités par la relecture : `CompteComptableForm`, `OperationDiverseForm`, `PretImmoForm`, `DossierTravauxForm`. | CONFIRMÉ PAR LE CODE (absence de filtrage) ; ampleur exacte pour `md_travaux` et `md_extranet` : À VÉRIFIER | [V] pour l'absence de filtrage, [R] pour le détail des champs | n° 11 | 8 h |
| S3 | **ÉLEVÉE** | **11 suppressions déclenchées par une requête GET**, donc contournement de la protection CSRF par un simple lien ou une image : `md_cptable/views.py` (6 : lignes 126, 226, 329, 433, 538, 641), `md_finance/views.py` (102, 214), `md_travaux/views.py` (113, 216), `md_extranet/views.py` (121). | CONFIRMÉ PAR LE CODE | [V] analyse syntaxique | n° 14 | 8 h |
| S4 | MOYENNE | **Unicités globales** au lieu d'unicités par compte : `md_travaux` 7, `md_cptable` 6, `md_extranet` 5, `md_finance` 3, `md_GED` 1 (`FICHE_DOCUMENT.name`). Deux agences ne peuvent pas utiliser le même code, et un message « existe déjà » révèle l'existence de données d'un autre compte. | CONFIRMÉ PAR LE CODE | [V] décompte | n° 16 | 6 à 8 h (migrations avec données : décision D3) |
| S5 | MOYENNE | **L'inscription extranet plante** : `send_email_extranet` lit `user.extranet_infos.username` et `.password`, mais `FICHE_INFOS_PROPRIETAIRE_EXTRANET` n'a que `proprietaire`, `extranet`, `user`, `iscription`, `email_envoye`. Si elle aboutissait, un mot de passe généré serait **envoyé en clair par e-mail**. | CONFIRMÉ PAR LE CODE (plantage) ; envoi en clair : DÉDUIT de l'intention du code | [V] | n° 15 | décision D5 |
| S6 | MOYENNE | **`{{ message\|safe }}`** dans `templates/code-messages/success.html:4` : désactive l'échappement pour les messages affichés. Les messages vus sont des littéraux, mais le mécanisme est fragile. 46 usages de `\|safe` dans 24 fichiers (surtout des `help_text` définis par le développeur : risque faible). | CONFIRMÉ PAR LE CODE ; exploitabilité : À VÉRIFIER | [V] | — | 2 h |
| S7 | MOYENNE | **HTTPS incomplet** : HSTS à 0 par défaut (`security.W004`, **observé**) ; `SECURE_PROXY_SSL_HEADER` absent, donc `SECURE_SSL_REDIRECT` peut boucler derrière un proxy TLS ; aucun `LOGGING` ; `CSRF_TRUSTED_ORIGINS` non configuré. Les cookies de session et CSRF sont bien marqués « secure » hors débogage. | OBSERVÉ À L'EXÉCUTION (W004) ; proxy : DÉDUIT | [V] | — | 3 h |
| S8 | MOYENNE | **SQLite en dur, sans sauvegarde ni supervision** ; e-mail via un compte Gmail avec hôte en dur. Inadapté à la production multi-utilisateur. | CONFIRMÉ PAR LE CODE | [R] + [V] | — | cf. Phase 4 |
| S9 | MOYENNE | **Aucune limitation des tentatives de connexion ni des inscriptions** (force brute possible). | DÉDUIT (absence relevée) | [R] | — | 3 h |
| S10 | FAIBLE | **Unicité de l'e-mail non garantie en base** : obtenue en modifiant le champ à l'import du module (`accounts/models.py:11`), sans migration ; la migration fantôme `auth` 0013 observée en est la trace. | DÉDUIT (base réelle À VÉRIFIER) | [V] texte et migration | — | 3 h |
| S11 | MOYENNE | **`FICHE_PAIEMENT_CARTE_BANCAIRE.cle_privee`** : champ texte en clair pour une clé privée, **indexé et affiché dans la liste** (`md_cptable/models.py:85`, `md_cptable/templates/md_cptable/pages/api/list-api.html:43`). Son contenu réel est inconnu. | CONFIRMÉ PAR LE CODE (champ et affichage) ; contenu : À VÉRIFIER | [V] | — | 4 h + décision D8 |
| S12 | FAIBLE | **Données financières en texte** : `debit`, `credit`, `taux_interet`, `duree_pret` sont des `CharField` ; aucun contrôle de cohérence numérique. | CONFIRMÉ PAR LE CODE | [V] | — | 6 h (migration de types) |
| S13 | FAIBLE | **Images de `md_travaux` et logo extranet sous `MEDIA_ROOT`** sans contrôle d'accès ni validation de taille ou de type ; un fichier HTML de 2022 est suivi sous `media/moduleGED/` (contenu et nécessité À VÉRIFIER). | DÉDUIT / À VÉRIFIER | [R] + [V] (1 fichier) | n° 12 | 3 h |
| S14 | FAIBLE | **Pas de contrôle du type réel des fichiers téléversés (MIME) ni d'antivirus** ; validation par extension et par taille (10 Mo). | À VÉRIFIER | [R] | n° 12 | 3 h |

\* Estimations DÉDUITES, hors relecture et hors décisions.

## 2. Secrets dans l'historique Git — **BLOQUÉ (action humaine)**

`AUDIT-01-gap-map.md` §4 relève dans l'historique de ce dépôt `src/settings.py` (clé secrète Django et mot de passe du compte d'envoi, dans 16 versions) et `db.sqlite3`. Le code actuel lit ces valeurs dans l'environnement. **La révocation ou le changement de chaque secret reste à faire** (REQ-DEC-18, `SECRETS_ROTATION_CHECKLIST.md`) avant toute réécriture d'historique et avant tout partage du code. Aucun secret n'a été relu ni reproduit pendant cette analyse.

## 3. Points conformes

| Point | Preuve |
|---|---|
| `SECRET_KEY` lue dans l'environnement et obligatoire hors débogage ; `DEBUG` faux par défaut avec analyse stricte ; `ALLOWED_HOSTS` depuis l'environnement | [R] `src/settings.py` |
| Les quatre validateurs de mot de passe standard sont actifs | [R] |
| Aucun `csrf_exempt` ; aucun `mark_safe` ni `autoescape off` | [V] `test_csrf.py` ; grep |
| Aucun `objects.all()` ni `except:` nu dans le code applicatif | [V] |
| GED : stockage privé hors `MEDIA_ROOT`, téléchargement réservé au propriétaire, extensions en liste blanche, limite de taille | [R] `md_GED` ; `test_ged.py` (23) |
| `.env` et `db.sqlite3` ignorés par Git ; seul `.env.example` est suivi | [V] |
| Le contexte de requête n'est plus partagé entre utilisateurs | [R] `accounts/utility/request_context.py` |

## 4. Écarts entre ce que couvrent les tests et ce qui est affirmé

L'invariant n° 11 (isolation) est **TESTÉ ET VALIDÉ pour les listes** et pour les accès par identifiant de `md_GED` et `md_reg` ; il ne l'est pas pour les accès par identifiant de `md_cptable`, `md_finance`, `md_travaux` et `md_extranet`, ni pour les créations avec clés étrangères forgées. S1, S2 et S3 sont exactement les trous que les 78 tests ne voient pas.

## 5. Ordre de correction proposé

S1 → S3 et S2 (avec un test d'isolation générique d'abord, cf. `TEST_STRATEGY.md` T1 et T2) → S6 et S7 → S4 → S5 selon la décision D5 → reste. Détail et heures : `ROADMAP.md`, Phase 1.
