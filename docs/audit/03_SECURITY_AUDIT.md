# 03 — Audit de sécurité

Date : 24 novembre 2026 · Mission 1 : aucun code modifié. Aucune valeur secrète n'est reproduite.
Gravité : **CRITICAL · HIGH · MEDIUM · LOW · INFORMATIONAL**. Preuves : **[V]** vérifié par moi (commande, exécution, analyse syntaxique) · **[R]** relevé par relecture, non revérifié.
Statut du constat : **CONFIRMÉ** (observé dans le code ou à l'exécution) · **POTENTIEL** (risque réel mais exploitation non démontrée : jamais présenté comme confirmé) · **BLOQUÉ** (action humaine).
Complément : `docs/SECURITY_AUDIT.md` (version synthétique de la première mission, alignée sur ce document).

**Aucune vulnérabilité CRITICAL n'est confirmée.** Les trois constats HIGH sont des défauts d'autorisation et de méthode HTTP, tous exploitables seulement par un utilisateur **authentifié**. Aucune vulnérabilité connue n'est signalée dans les dépendances épinglées (`pip-audit`, observé à l'exécution).

## 1. Constats confirmés, par gravité

| ID | Gravité | Constat | Statut | Preuve | Fichier | Impact | Recommandation | Effort | Dépendances |
|---|---|---|---|---|---|---|---|---|---|
| SEC-01 | **HIGH** — **CORRIGÉ ET TESTÉ le 2026-11-24** (branche `security/phase1-isolation`) | **IDOR en écriture dans l'extranet** : `FICHE_PROPRIETAIRE_locat.objects.get(id=user_id)` sans filtre de compte ; les vues d'inscription et de désinscription agissent sur le propriétaire d'un autre compte et envoient des e-mails à son adresse ; identifiants séquentiels | CONFIRMÉ | [V] | `md_extranet/views.py:143,192` | un compte peut inscrire, désinscrire ou spammer les propriétaires d'un autre ; viole l'invariant d'isolation | filtrer par compte et répondre 404 ; test d'accès croisé | 3 h | test d'isolation générique (T1) d'abord |
| SEC-02 | **HIGH** — **CORRIGÉ ET TESTÉ le 2026-11-24 pour `md_cptable`, `md_finance` et `md_travaux` (propriétaire) ; NON CORRIGÉ pour `location`, `bien`, `type_travaux`, `type_bail` (tables sans propriétaire, voir D3)** | **Clés étrangères non restreintes dans les formulaires** : `md_cptable`, `md_finance`, `md_travaux`, `md_extranet` n'ont ni `__init__(user)` ni filtrage de queryset ; seuls `md_reg` et `md_GED` le font. Un POST forgé peut rattacher une fiche à l'objet d'un autre compte | CONFIRMÉ (absence de filtre) ; exploitation non rejouée | [V] | `md_cptable/forms.py`, `md_finance/forms.py`, `md_travaux/forms.py`, `md_extranet/forms.py` | liaison inter-comptes, lecture indirecte de libellés d'objets étrangers dans les listes déroulantes | restreindre les querysets par compte (modèle `md_reg`/`md_GED`) ; test de forge d'identifiant | 8 h | SEC-01, mécanisme de périmètre |
| SEC-03 | **HIGH** — **CORRIGÉ ET TESTÉ le 2026-11-24** (branche `security/phase1-isolation`) | **11 suppressions par requête GET** : contournement de la protection CSRF par un simple lien ou une image | CONFIRMÉ | [V] analyse syntaxique | `md_cptable/views.py:126,226,329,433,538,641` · `md_finance/views.py:102,214` · `md_travaux/views.py:113,216` · `md_extranet/views.py:121` | un site tiers peut faire supprimer des données d'un utilisateur connecté ; viole l'invariant n° 14 | page de confirmation puis POST (modèle `md_reg`) ; test générique « aucun GET ne supprime » | 8 h | — |
| SEC-04 | **HIGH** | **Secrets présents dans l'historique Git** (clé secrète Django, mot de passe du compte d'envoi, base de données) | CONFIRMÉ par l'audit AUDIT-01 ; **revérifié le 2026-11-24 : la base SQLite est aussi dans l'historique (commit `f394eb6`) ; procédure : `docs/ops/ROTATION_SECRETS.md` ; OUVERT tant que les cases de contrôle ne sont pas cochées par vous** | [R] | `src/settings.py` (16 versions), `db.sqlite3` | tout porteur de l'historique les possède | **révoquer et changer** chaque secret **avant** toute réécriture d'historique ou partage | action humaine | **BLOQUÉ** (REQ-DEC-18) |
| SEC-05 | MEDIUM — **PARTIEL le 2026-11-24 : par compte pour les modèles portant `user` (migrations 0002/0003) ; reste `FICHE_COMPTE_COMPTABLE`, `FICHE_ECHEANCE`, tables partagées, GED (D3)** | **Unicités globales** (`unique=True`) dans `md_travaux` (7), `md_cptable` (6), `md_extranet` (5), `md_finance` (3), `md_GED` (1) : un message « existe déjà » révèle l'existence de données d'un autre compte ; deux agences ne peuvent pas utiliser le même code | CONFIRMÉ | [V] décompte | `*/models.py` | divulgation d'existence ; blocage fonctionnel | `UniqueConstraint` par compte, après contrôle des doublons | 6 à 8 h | décision D3 |
| SEC-06 | MEDIUM — **PARTIEL le 2026-11-24 : plus affichée, plus renvoyée, plus indexée, exclue de l'administration ; reste stockée en clair, retrait ou chiffrement à décider (D8)** | **Clé privée de paiement stockée en clair, indexée et affichée** dans la liste | CONFIRMÉ (champ et rendu) ; nature de la valeur : inconnue | [V] | `md_cptable/models.py:85`, `md_cptable/forms.py:39`, `md_cptable/templates/md_cptable/pages/api/list-api.html:43` | si c'est une vraie clé, elle est lisible en base, dans les sauvegardes et à l'écran | décision D8 ; chiffrer ou coffre externe ; ne jamais la réafficher ; rotation | 4 h + décision | D8 |
| SEC-07 | MEDIUM — **INSCRIPTION DÉSACTIVÉE le 2026-11-24 (option D5 recommandée, à confirmer) ; non réparée** | **Inscription extranet cassée et dangereuse** : lit des champs inexistants ; réparée à l'identique, elle enverrait un mot de passe généré par e-mail | CONFIRMÉ (plantage) ; envoi en clair POTENTIEL (intention du code) | [V] | `md_extranet/utily/functions.py:7-8` | fonctionnalité inutilisable ; risque si réparée sans refonte | décision D5 : désactiver, ou jeton d'activation | 2 à 12 h | D5 |
| SEC-08 | MEDIUM — **PARTIEL le 2026-11-24 : connexion limitée (5 échecs, 15 min) ; inscription et réinitialisation non limitées ; cache partagé requis en multi-processus** | **Aucune limitation des tentatives de connexion ni des inscriptions** | POTENTIEL (absence relevée, force brute non testée) | [R] | `accounts/views.py:26-46,49,85,123` | force brute possible | limitation par compte et par adresse | 3 h | — |
| SEC-09 | MEDIUM — **PARTIEL le 2026-11-24 : en-tête de proxy optionnel (`DJANGO_BEHIND_TLS_PROXY`) ; HSTS reste à 0 par défaut ; `CSRF_TRUSTED_ORIGINS` non traité** | **HTTPS incomplet** : HSTS à 0 (`security.W004`, **observé**) ; pas de `SECURE_PROXY_SSL_HEADER` (la redirection HTTPS peut boucler derrière un proxy TLS) ; `CSRF_TRUSTED_ORIGINS` non configuré | CONFIRMÉ (W004) ; proxy POTENTIEL | [V] | `src/settings.py:167-174` | hors débogage : pas de durcissement du transport | configurer HSTS progressivement, en-tête de proxy | 3 h | choix d'hébergement (D4) |
| SEC-10 | MEDIUM — **PARTIEL le 2026-11-24 : `LOGGING` console ajouté ; piste d'audit en ajout seul ajoutée (Phase 3, `audit/`) ; SQLite, sauvegarde et supervision inchangés** | **Exploitation sans sauvegarde ni journalisation** : SQLite en dur, aucun `LOGGING`, aucune supervision | CONFIRMÉ | [V] | `src/settings.py` | impossible de détecter un incident ou de restaurer | Phase 4 | 23 à 25 h | D4 |
| SEC-11 | LOW — **CORRECTION DU CONSTAT : un message dynamique existait (`md_finance/views.py`, désignation du prêt) ; XSS reproduit à l'exécution, corrigé et testé le 2026-11-24 (`|safe` retiré des gabarits de messages) ; les `help_text|safe` restent** | **`{{ message\|safe }}`** : échappement désactivé pour les messages (littéraux fixes aujourd'hui) ; 46 usages de `\|safe` dans 24 fichiers, surtout des `help_text` | POTENTIEL : aucun message dynamique trouvé | [V] | `templates/code-messages/success.html:4`, `error.html` | XSS si un message contient un jour une donnée utilisateur | retirer `\|safe` ; centraliser l'échappement | 2 h | — |
| SEC-12 | LOW | **Unicité de l'e-mail non garantie en base** : obtenue en modifiant le champ à l'import ; migration `auth` 0013 « fantôme » observée | CONFIRMÉ (mécanisme) ; doublons réels À VÉRIFIER | [V] | `accounts/models.py:11` | doublons possibles en cas de course ou hors formulaire | décision D6 | 3 à 8 h | D3, D6 |
| SEC-13 | LOW — **CORRIGÉ ET TESTÉ le 2026-11-24 (pages 404, 403, 400, 500)** | **Pages d'erreur** : aucun `handler404/403/500` ; gabarits absents ou vides | CONFIRMÉ | [V] | `src/urls.py`, `templates/error-pages/404_page.html` | message technique à l'utilisateur ; aucune fuite d'informations (`DEBUG` faux par défaut) | pages sous le shell avec retour à l'accueil | 3 h | — |
| SEC-14 | LOW | **Téléversement** : extensions en liste blanche, limite de 10 Mo, stockage privé ; **pas de contrôle du type réel (MIME) ni d'antivirus** | POTENTIEL | [R] | `md_GED` | fichier mal typé accepté | signature du fichier ; analyse ; quarantaine | 3 à 6 h | — |
| SEC-15 | LOW | **Images de `md_travaux` et logo extranet sous `MEDIA_ROOT`** sans contrôle d'accès ; un fichier HTML de 2022 suivi sous `media/moduleGED/` | POTENTIEL (service hors débogage À VÉRIFIER) | [R] + [V] | `md_travaux/models.py`, `media/` | exposition publique si servi tel quel | stockage privé et liens temporaires ; retirer le fichier du suivi après vérification | 3 h | D4 |
| SEC-16 | LOW | **`FICHE_DOCUMENT.user` nullable** : des documents sans propriétaire existent après la migration | CONFIRMÉ (modèle) | [R] | `md_GED/models.py:46-53` | documents invisibles ou orphelins | resserrer après nettoyage | 2 h | D3 |
| SEC-17 | INFORMATIONAL | **Dépendances** : aucune vulnérabilité connue dans les versions épinglées | OBSERVÉ | [V] `pip-audit` | `requirements.txt` | — | relancer à chaque mise à jour ; l'intégrer à la CI | 1 h | CI |
| SEC-18 | INFORMATIONAL | **`django-templated-mail` 1.1.1** : ancien, maintenance À VÉRIFIER | À VÉRIFIER | [R] | `requirements.txt` | — | évaluer le remplacement | 1 h | — |

## 2. Points conformes

| Point | Preuve |
|---|---|
| Authentification obligatoire sur les vues métier : 88 occurrences de `login_required` ou du mixin | [V] |
| Aucun `csrf_exempt`, aucun `mark_safe`, aucun `autoescape off` hors tests | [V] |
| Aucun `objects.all()` restant dans le code applicatif ; 38 filtres par `user` | [V] |
| Aucun `except:` nu ; aucun `eval`, `exec` ni requête SQL brute relevé | [V] + [R] |
| `SECRET_KEY` obligatoire hors débogage ; `DEBUG` faux par défaut ; `ALLOWED_HOSTS` par l'environnement | [R] |
| Quatre validateurs de mot de passe actifs ; cookies de session et CSRF « secure » hors débogage | [R] + [V] |
| GED : stockage privé hors `MEDIA_ROOT`, téléchargement réservé au propriétaire, suppression par POST | [V] 23 tests |
| `.env` et `db.sqlite3` ignorés par Git | [V] |

## 3. Couverture des thèmes demandés

| Thème | État |
|---|---|
| Authentification, sessions, cookies, mots de passe | SEC-08, SEC-09, SEC-12 ; MFA absent (INFORMATIONAL : pertinent seulement avec des rôles d'administration) |
| Autorisation, contrôle d'accès, IDOR | SEC-01, SEC-02, SEC-16 ; aucune notion de rôle (cf. 02, AR-1) |
| Sécurité des tenants, isolation organisationnelle | sans objet aujourd'hui (pas d'organisation) ; l'isolation par compte est testée pour les **listes** seulement |
| CSRF, actions destructives | SEC-03 |
| XSS | SEC-11 |
| Injections SQL | aucune requête brute relevée ; ORM partout |
| Fichiers | SEC-14, SEC-15 |
| Secrets | SEC-04, SEC-06 |
| Exposition de données, API | pas d'API ; SEC-06 (clé affichée) |
| Journaux, piste d'audit | SEC-10 ; aucune piste d'audit (HIGH fonctionnelle, cf. 01) |
| Configuration de production | SEC-09, SEC-10 |
| Dépendances | SEC-17, SEC-18 |

## 4. Écart entre les tests et ce qui est affirmé

L'isolation (invariant n° 11) est **testée pour les listes** (10 listes) et pour les accès par identifiant de `md_GED` et `md_reg`. Elle ne l'est pas pour les accès par identifiant de `md_cptable`, `md_finance`, `md_travaux`, `md_extranet`, ni pour les créations avec clés étrangères forgées : SEC-01 à SEC-03 sont les trous que les 78 tests ne voient pas.

## 5. Ordre de correction

SEC-01 → SEC-03 et SEC-02 (après un test d'isolation générique écrit d'abord) → SEC-11 et SEC-09 → SEC-08 → SEC-05 → SEC-07 selon D5 → SEC-06 selon D8 ; SEC-04 est une action humaine préalable à tout partage. Détail, heures et dépendances : `docs/ROADMAP.md`, Phase 1.
