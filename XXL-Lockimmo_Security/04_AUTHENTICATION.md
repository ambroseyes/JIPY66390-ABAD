# 04 — Authentification (SEC-01)

## Inventaire des parcours
| Parcours | Où | État |
|---|---|---|
| Inscription (3 types) | `accounts/views.py` | réponse unique connu/inconnu, hachage factice, plafond d'envois |
| Connexion | `accounts_login` + `EmailAuthBackend` | plafonds par couple et par compte, coût constant, message unique |
| Déconnexion | POST + CSRF | session supprimée côté serveur |
| Activation | `creer_gerant` | lien d'activation à usage unique (AUTH-02) |
| Vérification d'e-mail | **absente** | AUTH-07 |
| Réinitialisation | voir 15 | corrigée |
| Désactivation / révocation | `is_active`, IAM-6 | session perdue immédiatement (testé) |
| Fédération Google/Microsoft/Apple | `identites/` | AUTH-06 |
| Changement de mot de passe connecté | **absent** | AUTH-08 |
| Démonstration | `seed_demo` | refusé hors `DJANGO_DEMO_MODE`/DEBUG (tests `test_demo_*` verts) |
Aucune authentification simulée ni contournement trouvés : deux backends seulement (`ModelBackend`, `EmailAuthBackend`).

## AUTH-06 — Énumération par la connexion fédérée — Moyenne — FIXED AND VERIFIED
RED : une identité fédérée portant une adresse **non certifiée** égale à celle d'un compte recevait « Un compte existe déjà… » (sinon, page d'inscription). Correction : l'adresse non certifiée n'est jamais comparée aux comptes. L'ancien test `test_fusion_refusee_meme_si_l_email_n_est_pas_certifie` a été adapté (il attendait l'ancienne fuite) : toujours aucune fusion, aucune connexion. Reste : une adresse certifiée existante déclenche le message (le demandeur contrôle l'adresse).
## AUTH-07 — Pas de vérification d'e-mail — NOT VERIFIED (décision)
Compte actif à la création, adresse non prouvée. Atténué : l'inscription publique est fermée par défaut en production ; toute réinitialisation ferme les sessions d'un pré-inscrit. Décision : flux de vérification avant activation.
## AUTH-08 — Pas de changement de mot de passe connecté — NOT VERIFIED
Aucune route `password_change`. Non implémenté (interface à concevoir).
