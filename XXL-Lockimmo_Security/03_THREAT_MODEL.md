# 03 — Modèle de menaces (périmètre : contrôle d'accès applicatif et API)

Périmètre : SEC-04 (RBAC / ABAC / ReBAC, isolation par agence, accès par objet) et SEC-15 (API, services externes). Les menaces d'infrastructure (Docker, en-têtes, secrets) sont dans `docs/transformation/04_SECURITY_ASSESSMENT.md` ; PostgreSQL RLS, XSS/CSRF, fichiers, paiements : autres agents.

## Actifs et frontières de confiance
- Données d'une agence (fiches, documents, loyers, comptabilité, prêts) : frontière = **agence** (organisation). Zero Trust : chaque requête rejoue authentification, agence active vérifiée contre les adhésions, droit par fonction, périmètre explicite dans la requête.
- Sous-frontières dans l'agence : rôle (gérant / collaborateur / lecture seule / rôle d'agence) et **nature de la donnée** (finance).
- Personnes extérieures : accès externe par jeton (locataire, propriétaire), borné par lot, période, pièces.
- Services externes : fournisseurs OIDC (Google, Apple, Microsoft), fournisseur de paiement (webhook entrant).

## Menaces, contrôles, preuves (STRIDE ciblé)

| # | Menace | Contrôle existant ou ajouté | Preuve | Résiduel |
|---|---|---|---|---|
| T1 | Lecture d'une fiche d'une autre agence par identifiant (BOLA) | `fiches_de_l_agence` dans chaque requête ; 404 hors périmètre | balayages à identifiants (entiers, UUID, opérations) + scénario A/B | nouvelle vue sans filtre : détectée par les balayages (mutation prouvée) |
| T2 | Modification / suppression inter-agences | idem + `RolesMiddleware` | `test_every_profile_of_agency_b_changes_nothing…` | — |
| T3 | Élévation horizontale : lecture seule ou rôle restreint lit la finance | `finance.consulter` (SEC-04-F1) | scénario, 11 échecs puis 0 | classement des nouvelles pages financières (garde de noms) |
| T4 | Élévation verticale : collaborateur supprime, gère l'équipe, règle l'autonomie | suppression et équipe réservées au gérant ; tâches sensibles au gérant | `tests/test_roles.py`, `test_permissions_iam.py`, scénario tâches | nom de route « supprim » (SEC-16 de l'audit : reste ouvert, hors de mon périmètre fonctionnel) |
| T5 | Organisation choisie par le navigateur (session, champ, filtre) | adhésion vérifiée ; filtres d'agence/bien refusés sans oracle | `IdentifiantEtAgenceDuNavigateurTests` | — |
| T6 | Mass assignment (`user`, `organisation`, rôle) | formulaires à champs explicites | introspection de tous les `ModelForm` | — |
| T7 | SSRF via une URL fournie par l'utilisateur | aucune ; un seul module sortant, https, constantes | gardes de code source | si une URL devient configurable : liste d'autorisation + blocage des plages privées |
| T8 | Redirection ouverte (`next`, `suite`) | validation même hôte, liste fermée | 12 charges | — |
| T9 | Accès externe détourné (jeton volé, lot élargi) | jeton haché, révocable, expirant, relation relue ; limitation de débit | scénario extranet | jeton dans les journaux d'accès (SEC-06 de l'audit) |
| T10 | Fuite par cache ou tâche asynchrone | aucun cache de données ; actions sans exécution autonome | gardes de code source | à réexaminer si un cache ou un gestionnaire apparaît |
| T11 | Assistant IA / agent à droits excessifs ou SQL libre | inexistant | gardes de code source | à concevoir sous les contraintes de `19_API_SECURITY.md` §7 |
| T12 | Détecteur d'isolation aveugle (faux négatifs) | balayage à session vérifiée, UUID réels, données rattachées à l'agence | mutation du filtre d'`operation_bail` détectée | routes à jeton jouées avec « x » dans le balayage générique |
| T13 | Route ajoutée sans règle | refus par défaut : classement obligatoire, liste publique fermée | `test_acces_refus_par_defaut.py` | — |
| T14 | Énumération par oracle (existence d'agence, de bien) | message unique | SEC-04-F4 | temps de réponse non mesuré |
