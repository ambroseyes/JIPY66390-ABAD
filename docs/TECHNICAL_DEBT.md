# TECHNICAL_DEBT — dette technique de JIPY66390-ABAD

Date : 24 novembre 2026. Preuves : **[V]** vérifié lors de cette analyse · **[R]** relevé par relecture, non revérifié. Efforts : estimations DÉDUITES en heures, hors décisions. Priorité : **P1** sécurité et isolation (avant tout), **P2** stabilité et maintenabilité, **P3** confort.
Cette liste ne contient que des constats ; aucune dette n'est traitée dans cette mission.

| ID | Dette | Preuve | Impact | Effort | Prio. |
|---|---|---|---|---|---|
| D1 | **CRUD recopié** dans une vingtaine de classes (`get_model` + 404 + suppression) dans `md_cptable`, `md_finance`, `md_extranet`, `md_travaux` ; une 21e copie jamais routée | [R] | cause directe des trous S1 à S3 de `SECURITY_AUDIT.md` : chaque copie doit être corrigée à la main | 16 à 24 h (vues génériques à périmètre automatique) | P2, après P1 |
| D2 | `md_cptable/views.py` : 879 lignes (plafond souple 800) | [V] | lisibilité ; se résout avec D1 | 4 h | P3 |
| D3 | **Deux familles de gabarits** et deux mécanismes de messages (`base_app.html` contre `base_*` par module) | [R] | interface incohérente, double maintenance | 12 à 20 h, module par module | P3 |
| D4 | **Code mort** : ~~classes `*DemandeDevis` jamais routées (supprimées, lot G1)~~, gabarits orphelins (`mandat-gest`, `list_devis`, `list_ordre_serv`, page de réinitialisation statique), `FICHE_INFOS_*` sans création | [R] | bruit, faux sentiment de fonctionnalité | 2 h, **après** analyse d'impact | P3 |
| D5 | **Types de données** : `debit`, `credit`, `taux_interet`, `duree_pret` en `CharField` ; `assurance` et `echeance` en entier alors que capital et intérêts sont décimaux ; **SIRET en petit entier et téléphones d'extranet en entier** (acceptés sur SQLite, **refusés sur PostgreSQL** : testé à l'exécution pour le SIRET) | [V] | calculs impossibles ; **bloque la bascule vers PostgreSQL** | 8 à 14 h, avec migration de données (décision D3) | P2, **prérequis de la Phase 4** |
| D6 | **Modèle utilisateur** : `auth.User` modifié à l'import (`accounts/models.py:11`), migration fantôme `auth` 0013, `accounts` placé avant `django.contrib.auth` dans `INSTALLED_APPS` | [V] texte et migration, [R] ordre | unicité de l'e-mail non garantie en base ; fragile aux mises à jour de Django | 6 à 8 h (**décision D6** : modèle personnalisé ou non) | P2 |
| D7 | `tests.py` vides dans chaque application ; **aucune mesure de couverture** | [R] + [V] | faux sentiment de couverture | 1 h + cf. `TEST_STRATEGY.md` | P2 |
| D8 | **Aucune pagination** ; N+1 sur le comptage des documents par classeur (`md_GED/views.py:48`) | [R] | lenteur dès quelques centaines de lignes | 3 à 4 h | P2 |
| D9 | **Aucun** LOGGING, Docker, CI, sauvegarde ; SQLite en dur ; hôte e-mail en dur ; pas de `DEFAULT_FROM_EMAIL` | [V] + [R] | pas d'exploitation possible | cf. Phase 4 (≈ 23 à 25 h) | P2 |
| D10 | `django-templated-mail` 1.1.1 ancien (maintenance À VÉRIFIER) ; aucun `pip-audit` lancé | [V] version, [À VÉRIFIER] reste | risque de dépendance | 1 h | P3 |
| D11 | **Règles métier dupliquées** : contrôle de dates, notion d'échéance, repli `username = email` | [R] | divergences futures | 4 h | P3 |
| D12 | **Petits défauts** : `print(date_fin > date_deb)` de débogage (`md_travaux/forms.py:27`, [V]) ; `clean_date_fin` lit `cleaned_data["date_deb"]` sans `.get` donc `KeyError` possible [V] ; `FICHE_INFOS_CONTACT_EXTRANET.__str__` référence un attribut inexistant [R] ; `redirect(...)` sans `return` dans le login [R] | mixte | erreurs 500 ou sans effet | 2 h | P1 (le `KeyError` et le `__str__` provoquent des erreurs) |
| D13 | **`md_locative` sans écran mais centrale** : presque toutes les applications en dépendent ; cycle fragile avec `md_extranet` | [R] | toute évolution métier passe par elle | conception, Phase 6 | P2 |
| D14 | Routes et noms : `accounts_login` défini deux fois, URL `XXL-IMMO` sans barre finale, accents manquants dans des messages | [R] | confusion | 1 h | P3 |
| D15 | **Vocabulaire technique** dans les modèles (`FICHE_*`) | [R] | lisibilité ; **ne pas renommer** (coût en migrations disproportionné) | — | hors périmètre |

## Ce qui n'est pas de la dette (à ne pas toucher)

Les modules `md_reg` et `md_GED`, l'accueil et la charte sont migrés, testés et servent de **modèle** pour le reste. Le rendu côté serveur est un choix cohérent avec la cible (petites agences, simplicité de déploiement).

## Lint des anciennes applications `md_*`, `accounts`, `annonces` (mesuré le 2026-11-24)

`ruff --select N,S,BLE,E722,B,F` sur 87 fichiers de production (migrations et `tests.py` exclus) : **101 constats, tous sur des lignes antérieures à la branche de sécurité** (vérifié ligne par ligne avec `git blame` : 0 sur les lignes écrites depuis). Ces applications ne sont **pas** dans la porte de `scripts/ci.sh` (seuls `core`, `audit`, `scripts`, quelques fichiers d'`accounts` et le code locatif y sont).

| Règle | Nature | Constats (ordre de grandeur) |
|---|---|---|
| N801, N802, N803, N806, N815, N999 | noms historiques (classes `FICHE_*`, tables et migrations en dépendent) | une cinquantaine |
| B904 | `raise` dans un `except` sans `from` : le contexte d'erreur est perdu dans les journaux | une trentaine |
| F401 | imports inutilisés (20 corrigeables automatiquement) | une vingtaine |

Proposition : un incrément dédié, tests d'abord (les vues concernées sont couvertes), qui corrige F401 et B904 puis fait entrer ces fichiers dans la porte ; les noms historiques sont marqués un à un (`noqa` motivé) comme pour `md_locative`, sans renommer les tables.

**Erreur de méthode à ne pas répéter :** une première mesure de ce périmètre a affiché « All checks passed! » parce que la liste de fichiers n'était pas découpée par zsh ; la mesure valide passe par `xargs` et vérifie l'absence de l'avertissement « Failed to lint ».

**Mise à jour du 2026-11-24 : dette de lint soldée** (101 → 0 constat sur les règles N, S, BLE, E722, B, F ; voir « Nettoyage du lint » dans `IMPLEMENTATION_STATUS.md`). Les noms historiques sont marqués un à un ; la porte de la CI couvre maintenant toutes les applications.

