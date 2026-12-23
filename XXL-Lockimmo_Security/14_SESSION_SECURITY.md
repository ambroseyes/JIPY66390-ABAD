# 14 — Sessions et cookies (SEC-10)

Périmètre : `src/middleware_inactivite.py`, `src/reglages_session.py`, `src/settings.py`. Preuve : `tests/test_auth_sessions.py` (16 tests) + `tests/test_sec10_inactivite_session.py` (adapté).

| Réglage | Défaut | Variable |
|---|---|---|
| Inactivité | 1 800 s | `DJANGO_SESSION_INACTIVITE_SECONDES` |
| Inactivité administration (`is_staff`/`is_superuser`) | 900 s | `DJANGO_SESSION_INACTIVITE_ADMIN_SECONDES` |
| Durée absolue | 43 200 s | `DJANGO_SESSION_DUREE_ABSOLUE_SECONDES` |
`0` explicite désactive. **Ce sont les valeurs proposées par la mission : décision du propriétaire à confirmer** (elles changent le comportement : l'ancien défaut était 14 jours, sans inactivité).

## SES-01 — Pas de durée absolue, inactivité désactivée — Moyenne — FIXED AND VERIFIED
RED : une session active toutes les 10 min survivait au-delà de 12 h ; 30 min d'inactivité ne coupaient rien. Correction : horodatage de début posé à l'ouverture de session (signal), contrôlé à chaque requête ; l'activité ne le prolonge pas. `SESSION_COOKIE_AGE` aligné.
## SES-02 — Administration — Moyenne — FIXED AND VERIFIED
Délai de 15 min pour les comptes `is_staff`/`is_superuser`. RED puis GREEN.
## SES-03 — Cookies — Faible — FIXED AND VERIFIED
`HttpOnly`, `SameSite=Lax` (session et CSRF) explicites ; `Secure` hors développement (déjà en place) vérifié par un sous-processus qui charge les réglages de production.
## SES-04 — Sans défaut (vert dès le départ) : NOT APPLICABLE
Rotation de la clé à la connexion et ancienne clé inutilisable (fixation), suppression côté serveur à la déconnexion, fermeture des autres sessions après changement de mot de passe, perte de session immédiate d'un compte désactivé.
## Contrat « dernière activité » (pour les autres branches, MFA comprise)
- Clé de session : `_derniere_activite` (`src.middleware_inactivite.CLE_ACTIVITE`), horodatage `time.time()` ; accesseur `src.middleware_inactivite.derniere_activite(session)` (None si absente).
- Posée à l'ouverture de session, puis réécrite au plus toutes les 60 s (`PAS_ECRITURE_SECONDES`) : elle n'est donc pas mise à jour à chaque requête mais avec un retard maximal de 60 s (choix : éviter une écriture de session par requête). Début absolu : `_debut_session`.
- Source unique de l'inactivité administration : `SESSION_INACTIVITE_ADMIN_SECONDES` / `DJANGO_SESSION_INACTIVITE_ADMIN_SECONDES` (défaut 900). Contrat figé par `ContratDeLaDerniereActiviteTests`.

## Limites
- Le début de session des sessions ouvertes avant le déploiement est posé à leur première requête (pas de rétroactivité).
- Le magasin Redis n'a pas été exercé ici (sessions en base sous test).
