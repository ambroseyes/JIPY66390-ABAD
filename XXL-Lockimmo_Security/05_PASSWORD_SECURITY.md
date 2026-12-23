# 05 — Mots de passe (SEC-02)

Preuve : `tests/test_auth_mots_de_passe.py`.

## PWD-01 — Longueur minimale 8 — Moyenne — FIXED AND VERIFIED
RED : 11 caractères acceptés. `MinimumLengthValidator` à 12. Courants, numériques et similarité (e-mail, nom, raison sociale) conservés et testés.
## PWD-02 — Aucun maximum — Faible — FIXED AND VERIFIED
`accounts.validateurs.LongueurMaximaleValidator` (128). 64 caractères, espaces et Unicode acceptés. RED : 129 caractères acceptés.
## PWD-03 — Champs non déclarés sensibles — Faible — FIXED AND VERIFIED
`sensitive_post_parameters('password','password2')` sur la connexion et les trois inscriptions (RED : attribut absent). Aucun mot de passe dans les journaux ni e-mails sur connexion, échec et réinitialisation (testé).
## PWD-04 — Hachage — Faible — PARTIALLY FIXED
Actuel : PBKDF2-SHA256, 1 500 000 itérations (Django 6.1), hachage factice de même coût pour le temps constant. `argon2-cffi` **n'est pas installé** dans le venv. Mise en place prête : `DJANGO_PASSWORD_HASHER=argon2` place Argon2id en tête, garde PBKDF2 lisible, réécriture à la connexion ; arrêt au démarrage si la bibliothèque manque (pas de repli silencieux). Prouvé avec `argon2-cffi 25.1.0` installé dans un dossier temporaire (hors venv) : migration PBKDF2 → `argon2$argon2id$` à la connexion, mêmes opérations Argon2 pour compte connu et inconnu. Dans le venv, ces 2 tests sont ignorés. **Décision** : ajouter `argon2-cffi` aux dépendances et l'activer.
## PWD-05 — Chemins de création — FIXED AND VERIFIED (aucun défaut)
Garde statique : aucune affectation brute de `.password`, aucun `create(password=…)` dans le code applicatif. Inscription, invitation, démo, fédération passent par `set_password`/`create_user`/mot de passe inutilisable.
## Non faits
Contrôle des mots de passe compromis (service externe) : NOT VERIFIED. Normalisation Unicode : non traitée.
