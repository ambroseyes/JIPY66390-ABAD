# 17 — Sécurité de l'administration et second facteur (SEC-13, SEC-01 partie MFA)

Périmètre : Django Admin, comptes privilégiés (`is_staff`, `is_superuser`), second facteur TOTP. Code : paquet `securite/`. Journal : voir `23_SECURITY_LOGGING.md`. Matrice : `matrices/administration_journal_vulnerabilities.csv`.
Les audits antérieurs (`docs/transformation/04_SECURITY_ASSESSMENT.md` SEC-13 : `/admin/` exposé, sans second facteur ; la limitation des essais de connexion admin existait déjà) n'ont pas été refaits.

## Conception

| Exigence | Réalisation |
|---|---|
| TOTP RFC 6238 | `securite/totp.py`, bibliothèque standard (HMAC-SHA1, 30 s, 6 chiffres, ±1 pas). **Aucune dépendance ajoutée** : ni `pyotp` ni `django-otp` n'étaient installés. Vecteurs de test de la RFC 6238 vérifiés. |
| Secret jamais en clair | Chiffré (Fernet, clé dérivée par HKDF de `SECURITE_CLE_MFA` ou `SECRET_KEY`) ; jamais journalisé ; affiché une seule fois, à son propriétaire, sur l'écran d'enrôlement (`Cache-Control: no-store`). |
| Rejeu | Un pas de 30 s ne sert qu'une fois (mise à jour conditionnelle atomique du dernier pas). |
| Codes de secours | 10 codes de 48 bits, à usage unique, stockés en HMAC-SHA256 à clé ; montrés une seule fois ; régénération = ancien jeu invalidé, après vérification MFA **et** mot de passe récent. |
| Limitation | 5 tentatives / 15 min par compte, **comptées en base** (table `securite_compteurechecs`, migration `securite/0002`, additive et réversible), idem pour la ré-authentification. La tentative est **réservée avant** d'être vérifiée (UPDATE conditionnel atomique `nombre < 5`) : des essais simultanés ne dépassent pas le plafond ; il survit aux redémarrages et se partage entre processus. **Échec fermé** si la base du compteur répond en erreur. *Choix* : un compteur en base plutôt que « exiger Redis » : aucune dépendance d'exploitation nouvelle, un seul UPDATE par essai de second facteur (volume négligeable), preuve testable sans Redis. |
| Récupération | Compte sans appareil ni codes : `manage.py mfa_reinitialiser <identifiant>` par un opérateur ayant accès au serveur ; événement `mfa_reinitialise` ; le compte réenrôle à la prochaine ouverture. Aucun parcours par e-mail seul (un e-mail compromis ne doit pas désarmer le second facteur). |
| Ré-authentification | Suppression, action groupée et modification de comptes/groupes/permissions exigent `identites.reauth` récente (mot de passe saisi < 10 min, par défaut) : redirection vers `/securite/reauthentification/`. |
| Obligation | `SECURITE_MFA_ADMIN_OBLIGATOIRE` et `SECURITE_ADMIN_REAUTH_OBLIGATOIRE` : **vrais par défaut hors `DJANGO_DEBUG=true`**. Les couper hors développement (`DJANGO_MFA_ADMIN_OBLIGATOIRE=false`) **arrête le démarrage**. Le développement n'est pas bloqué. `check --deploy` : `securite.E001/E002` (exigence coupée), `securite.W001` (comptes privilégiés actifs sans second facteur, avec leurs identifiants). |
| Où le contrôle vit | Dans `AdminSite.has_permission` (donc toutes les vues d'administration, autocomplétion comprise), pas seulement dans un middleware ni dans l'URL : changer le préfixe `/admin/` n'y change rien. Le middleware ne fait que la redirection et l'inactivité. |
| Session administrative | Un seul réglage : `DJANGO_SESSION_INACTIVITE_ADMIN_SECONDES` → `SESSION_INACTIVITE_ADMIN_SECONDES` (défaut 900 ; `SECURITE_ADMIN_INACTIVITE_SECONDES` n'en est que l'alias). Pour tout compte `is_staff`/`is_superuser`, l'horodatage de dernière activité du **site entier** (clé de session `_derniere_activite`, la même que `src/middleware_inactivite.py`, réécrite au plus une fois par minute) est rafraîchi à chaque requête ; au-delà du seuil : déconnexion complète et événement `session_admin_expiree`. Un membre actif sur l'application n'est donc pas déconnecté en ouvrant `/admin/`. L'indicateur MFA est lié au compte, expire après `DJANGO_MFA_VALIDITE_SECONDES` (défaut 12 h) ; la clé de session est renouvelée à la vérification. |
| Deny by default | Chaque `ModelAdmin` est enveloppé au démarrage (`securiser_site`). Hors super-utilisateur, seuls `core.documentjuridique` et `md_conformite.regleconformite` (référentiels de plateforme sans donnée d'agence) restent ouverts ; tout le reste, y compris comptes, groupes, permissions et toutes les fiches d'agences, est refusé et son QuerySet est vide. Un test énumère le registre : un modèle ajouté demain sans l'envelopper ferait échouer le test. |
| Actions groupées | `delete_selected` retiré hors super-utilisateur ; les actions groupées sont journalisées (nom de l'action, nombre) et soumises à la ré-authentification. |
| Élévation | Garde sur les signaux : dans une requête web, créer ou accorder `is_staff`/`is_superuser`, ou modifier groupes/permissions, est refusé (`PermissionDenied`, événement `elevation_refusee`) sauf si l'auteur est super-utilisateur **relu en base** (un `request.user.is_superuser = True; save()` sur le même objet ne passe pas). Hors requête (`createsuperuser`, shell, migrations) la garde ne s'applique pas. Aucun `ModelForm` de l'application n'expose ces champs (test de balayage). |

## Corrections après relecture
- **M3** : un code comportant des chiffres non ASCII (`٣٤٥٦٧٨`) faisait lever `TypeError` (500). `totp.verifier` exige `isascii() and isdigit()` : échec compté, réponse 400 avec message. Les quatre vues portent `@sensitive_post_parameters("code", "mot_de_passe")`. Tests : `tests/test_securite_corrections.py`.
- **M2** : voir « Limitation » ci-dessus. Preuves : 18 réservations d'affilée → exactement 5 passent ; le plafond survit à `cache.clear()` ; refus si le compteur lève une erreur ; remise à zéro sur succès ; fenêtre expirée. Les essais multi-fils n'ont pas pu être exécutés (la table d'audit en ajout seul interdit le vidage d'une `TransactionTestCase`) : l'atomicité repose sur l'UPDATE conditionnel, testée séquentiellement.
- **B1** : réglage d'inactivité unifié (ci-dessus). À la fusion avec la branche identité : supprimer le doublon dans `src/settings.py` ; la clé de session est déjà partagée.
- **B3** : `est_verifie` lit l'horodatage et expire la vérification (12 h par défaut).

## M1 — Enrôlement d'un compte privilégié : DÉCISION UTILISATEUR (non corrigé)
Aujourd'hui, un compte privilégié sans second facteur est renvoyé vers l'enrôlement : un mot de passe volé suffit à enrôler **son propre** appareil avant le vrai titulaire. Deux options :
1. **Jeton d'enrôlement remis par l'opérateur** (`manage.py mfa_jeton <compte>`, jeton à usage unique, aléatoire, haché en base, expirant en 1 h, communiqué hors bande). Coût : 1 à 1,5 jour (commande, modèle ou champ, formulaire, tests). Avantages : aucun canal d'e-mail à sécuriser, résiste à un mot de passe ET à une boîte e-mail compromis, trace dans l'audit. Risques : charge opérationnelle, jeton transmis à tort ou intercepté (court et à usage unique), accès serveur requis.
2. **Confirmation par e-mail** (lien signé à usage unique envoyé à l'adresse du compte). Coût : environ 1 jour (réutilise l'envoi d'e-mails existant). Avantages : sans opérateur, parcours autonome. Risques : un e-mail compromis (ou un mot de passe réutilisé sur la même boîte) rouvre exactement la faille ; délivrabilité ; hameçonnage du lien.
Recommandation : option 1 pour les comptes privilégiés (peu nombreux), éventuellement option 2 pour les autres comptes. Tant que la décision n'est pas prise, enrôler les comptes existants dans une fenêtre contrôlée avant activation en production.

## Fiches

Format commun : composant, fichier, criticité, preuve initiale assainie, impact, cause racine, correction, fichiers, test, résultat, risque résiduel, statut. RED = test exécuté et en échec sur `45b1c07` + tests seuls ; GREEN = après correction.

### ADM-01 — Administration sans second facteur (SEC-13, SEC-01 MFA) — Haute — FIXED AND VERIFIED
- Composant : Django Admin. Fichiers : `securite/{totp,chiffrement,mfa,limitation,views,middleware,administration,checks}.py`, `src/reglages_securite.py`, `src/settings.py` (+11 lignes), `src/urls.py` (+1 ligne).
- Preuve initiale : un super-utilisateur connecté par mot de passe seul obtient `200` sur `/admin/` (RED : `AssertionError: 200 != 302 : l'administration s'ouvre sans second facteur`, réglage `SECURITE_MFA_ADMIN_OBLIGATOIRE=True`).
- Impact : un mot de passe d'opérateur volé ouvre l'accès à toutes les agences. Cause : aucun second facteur (04 §SEC-13).
- Correction : voir conception. Tests : `tests/test_securite_mfa.py` (22 : vecteurs RFC, secret chiffré et absent du journal, rejeu, code de secours à usage unique, plafond, échec fermé sans cache, parcours enrôlement→vérification, indicateur lié au compte, redirection ouverte refusée, contrôle sans middleware, ré-authentification, récupération, `check --deploy`, refus de démarrer). GREEN : 22 tests OK.
- Risque résiduel : les comptes privilégiés existants devront enrôler avant/au premier accès après déploiement (action humaine ; `securite.W001` les liste) ; non déployé ; testé sur SQLite, avec calcul TOTP côté test (pas d'application d'authentification réelle) ; si `SECRET_KEY` change, les secrets deviennent illisibles : réinitialiser les comptes.

### ADM-02 — Fiches d'une autre agence lisibles par le personnel (SEC-13) — Haute — FIXED AND VERIFIED
- Preuve initiale : un `is_staff` avec la seule permission `view_fiche_classe_comptable` voit la fiche d'une autre agence dans la liste d'administration (RED : `1 != 0`).
- Cause : les `ModelAdmin` des modèles `md_*` utilisent le QuerySet global et les permissions Django, sans notion d'agence. Correction : deny by default (voir conception). Autocomplétion et listes déroulantes passent par `has_view_permission` du modèle visé : refusées de la même façon. Tests : `PerimetreTests`, `CouvertureAdministrationTests` (3). GREEN.
- Risque résiduel : le super-utilisateur voit toutes les agences (opérateur de plateforme). **Décision humaine** : accepter, ou créer une administration par agence (hors périmètre).

### ADM-03 — Élévation de privilège par l'administration des comptes — Haute — FIXED AND VERIFIED
- Preuve initiale : un gestionnaire muni de `change_user` donne `is_staff` à un compte et l'ajoute à un groupe (RED : `True is not false : un gestionnaire a donné is_staff à un compte`). Cause : Django ne verrouille pour les non-super-utilisateurs que `is_superuser` et `user_permissions`. Correction : comptes, groupes, permissions réservés aux super-utilisateurs + ré-authentification. GREEN.

### ADM-04 — Suppression en masse de fiches d'une autre agence — Haute — FIXED AND VERIFIED
- Preuve initiale : `delete_selected` par un `is_staff` avec `delete_fiche_classe_comptable` supprime la fiche d'une autre agence (RED : `False is not true`). Correction : permissions modèle refusées + action retirée hors super-utilisateur. GREEN.

### ADM-05 — Session d'administration sans inactivité courte — Moyenne — FIXED AND VERIFIED
- Preuve initiale : après 16 minutes, `/admin/` répond encore `200` (RED : `200 != 302`). La durée générale de session (SEC-10) est optionnelle et plus longue. Correction : inactivité administrative de 15 min, toujours active sur l'administration. GREEN. Résiduel : 15 min est une proposition (décision).

### ADM-06 — Écritures d'administration non tracées — Moyenne — FIXED AND VERIFIED
- Preuve initiale : suppression d'un compte par l'administration : 0 événement d'audit (RED). `django_admin_log` n'est pas la piste d'audit (modifiable par un superutilisateur, sans organisation ni corrélation). Correction : `log_addition/log_change/log_deletions` et actions groupées écrivent `action_administration` (noms de champs, pas de valeurs). GREEN.

### ADM-07 — Garde d'élévation côté application (défense en profondeur) — Moyenne — FIXED AND VERIFIED
- Aucune route actuelle n'expose `is_staff`/`is_superuser` (balayage des `ModelForm` : aucun défaut trouvé) ; la garde protège contre une régression future. RED : garde neutralisée, 4 tests en échec (simulation par `mock.patch`, non un état réel du dépôt) ; GREEN : 11 tests.
- Résiduel : sur une relation M2M, la ligne d'audit du refus est écrite dans le bloc atomique de l'ajout et peut être annulée avec lui ; le journal applicatif `securite.privileges` conserve la trace.

## Non vérifié / à décider
- Exécution sur PostgreSQL ; navigation réelle avec une application d'authentification ; déploiement (serveur 192.168.88.148 non touché).
- Restriction réseau de `/admin/` (04 SEC-13 « test de clôture ») : hors code, à poser au proxy ; cette mission n'y touche pas : statut PARTIALLY FIXED pour SEC-13 dans son ensemble.
- Décisions : accepter la visibilité inter-agences des super-utilisateurs ; délai de 15 min ; qui enrôle les comptes existants et quand activer en production.
