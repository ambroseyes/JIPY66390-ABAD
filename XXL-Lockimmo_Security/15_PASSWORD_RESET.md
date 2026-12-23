# 15 — Réinitialisation du mot de passe (SEC-11)

Périmètre : `accounts/reinitialisation.py`, `accounts/jetons.py`, `accounts/urls.py`, `src/settings.py`. Preuve : `tests/test_auth_reinitialisation.py` (24 tests).

## AUTH-01 — Lien valable 3 jours — Moyenne — FIXED AND VERIFIED
- **Preuve initiale** : `PASSWORD_RESET_TIMEOUT` non défini, donc 259 200 s ; le test « lien de 1 801 s refusé » échouait (RED : 8 échecs au premier lancement).
- **Impact** : un lien oublié dans une boîte e-mail reste exploitable trois jours.
- **Correction** : `PASSWORD_RESET_TIMEOUT = 1800`, réglable par `DJANGO_PASSWORD_RESET_TIMEOUT` (entier > 0, sinon arrêt au démarrage).
- **Test** : limite exacte (1 799 s accepté, 1 802 s refusé), valide, expiré, réutilisé, modifié, autre compte, jeton vide ou mal formé. GREEN.

## AUTH-02 — Effet de bord sur l'activation d'un gérant — Faible — FIXED AND VERIFIED
`creer_gerant` utilisait le jeton de réinitialisation : le passer à 30 min aurait affiché « 0 jour ». Un générateur d'activation distinct (`accounts.jetons`, sel différent, `ACTIVATION_TIMEOUT`, 3 jours par défaut) est accepté par la même vue ; un jeton de réinitialisation n'est pas un jeton d'activation. `tests/test_creer_gerant.py` reste vert.

## AUTH-03 — Lien valable pour un compte désactivé — Moyenne — FIXED AND VERIFIED
La vue de confirmation de Django ne contrôle pas `is_active`. RED : lien émis avant désactivation accepté. Correction : `get_user` renvoie `None` pour un compte inactif.

## AUTH-04 — Domaine et schéma des liens — Moyenne — FIXED AND VERIFIED (2e passage)
Le lien utilisait l'hôte de la requête. Désormais (`accounts/liens.py`) : domaine = `DJANGO_DOMAINE_PUBLIC` (nom seul ; schéma, chemin, joker refusés au démarrage) ; **obligatoire hors développement** : arrêt au démarrage avec message clair (`src/controle_domaine_public.py`, branché par une ligne de `src/settings.py`) et erreur `accounts.E001` de `check --deploy`. Schéma : https en production ; en développement il suit `request.is_secure()` (http local utilisable). `X-Forwarded-Host` ignoré ; hôte non listé : 400 sans e-mail. Le même domaine sert `send_email_login` (e-mail d'information). Tests : `tests/test_auth_liens_confiance.py` (RED : 8 échecs/erreurs, puis GREEN) ; sous-processus de production sans/avec domaine.
Impact déploiement : `deploy/local` et `deploy/demo` (compose et `env.example`) exigent maintenant `DJANGO_DOMAINE_PUBLIC` ; les fichiers `.env` réels n'ont pas été touchés : **à renseigner avant tout redéploiement**.

## AUTH-05 — Sessions après réinitialisation — Moyenne — FIXED AND VERIFIED
Les sessions anciennes étaient déjà invalides (hachage de session) mais restaient dans le magasin et dans `SessionUtilisateur`. RED : clé encore présente. Correction : `fermer_toutes(user)` après le changement. La réinitialisation n'ouvre pas de session ; les sessions d'un autre compte restent intactes (testé).

## AUTH-09 — Durée de réponse — Faible — PARTIALLY FIXED
Le message et la redirection sont identiques (test existant) mais l'adresse connue déclenche un envoi SMTP (jusqu'à 10 s) que l'inconnue n'a pas. Non égalisé ; correction propre : envoi en file asynchrone (décision d'architecture).

## Non-régression
Non-énumération (`test_p1_session_et_recuperation`), limitation de débit, temps constant de connexion et d'inscription : verts.
