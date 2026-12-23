# 19 — Sécurité des API et des services externes (SEC-15)

Base : `securite/secure-by-design`, commit `1165aac`. Tests : `tests/test_api_securite.py` (26), `tests/test_acces_refus_par_defaut.py` (7), `tests/test_isolation_scenario.py` (17). SQLite ; données fictives.

## 1. Inventaire des endpoints

Source de vérité : `tests/support_matrice_acces.py::inventaire()` (parcours du résolveur d'URL). **530 routes** : 299 d'administration Django, **231 applicatives** (dont `/media/…`, présente seulement en DEBUG). La matrice `matrices/permissions_matrix_app.csv` détaille chaque route applicative × méthode (GET / POST) : vue, authentification, contrôle d'accès, périmètre, profils autorisés *mesurés* (visiteur, gérant B, lecture seule A, sans droit financier A, collaborateur A, gérant A), statut HTTP par profil, caractère financier, tests. Elle est **régénérée** par `GENERER_MATRICE=1` et **vérifiée** : une route absente ou en trop fait échouer `test_the_matrix_lists_exactly_the_routes_of_the_application`.

Il n'existe pas d'API JSON métier (pas d'API REST, pas d'autocomplétion JSON). Réponses JSON : `healthz`, `readyz` (`{"status": …}` seulement), webhook de paiement (`{"status": …}`), `metrics` (texte, jeton). Téléchargements : relevés CSV/XLSX/PDF, quittance, relance, documents GED, dépôt de bail, preuve de conformité, état des lieux CSV, portail externe (hors périmètre : agent « fichiers »).

| Famille | Authentification | Autorisation | Périmètre | Limites / journalisation |
|---|---|---|---|---|
| Pages d'accès (connexion, inscription, réinitialisation, pages juridiques, santé) : **19 routes publiques, liste fermée** `PUBLIQUES` | aucune | limitation de débit connexion/inscription | n/a | refus journalisés |
| Application agence (`md_*`, `annonces`, `core`) | session | `RolesMiddleware` (écriture, suppression, finance) + `peut()` dans la vue | `fiches_de_l_agence` / `perimetre_de` | pagination 50 lignes ; refus tracés (`Action.REFUS_ACCES`) |
| Équipe, rôles, abonnement, transformation de compte | session | gérant (`gerant_requis`, `peut(EQUIPE_GERER)`) | agence visée, vérifiée | audit |
| Portail externe et invitations | jeton (256 bits, haché, révocable, expirant) | relation relue à chaque lecture | lot du jeton (bail, période, pièces) | 60 requêtes / 5 min, `no-store`, `no-referrer` |
| Webhook de paiement | signature HMAC (secret vide = refus) | n/a | n/a | corps ≤ limite, 413, réponses sans détail (autre agent) |
| Supervision | aucune (`healthz`, `readyz`) ; jeton (`metrics`) | n/a | aucune donnée d'agence | statut seulement |
| Administration Django | session « staff » | permissions Django | n/a | limitation de débit de la connexion |

## 2. Refus par défaut (test qui échoue si une route est ajoutée sans être classée)
- `test_every_view_module_carrying_a_route_is_classified` : tout module de vues portant une route doit figurer dans `MODULES` (authentification, contrôle, périmètre) ; un module nouveau échoue.
- `test_a_visitor_is_refused_on_every_route_except_the_closed_public_list` : GET et POST de chaque route applicative sans session ; toute réponse non refusée (4xx ou redirection vers la connexion) doit être dans `PUBLIQUES` ; une entrée devenue inutile échoue aussi (liste exacte).
- `test_every_admin_route_refuses_a_visitor_and_a_non_staff_member`.
- `test_every_financial_route_name_is_really_a_route_and_the_set_is_exhaustive…` : route de loyers, règlements, quittances, relances non classée financière ⇒ échec.
- Écriture : `tests/test_balayage_ecriture.py` (lecture seule refusée sur toute route métier d'écriture).
Limite : une route authentifiée qui n'exige aucun droit particulier (profil, sessions) est classée par module mais non distinguée par profil au-delà de la matrice mesurée.

## 3. BOLA / IDOR, autorisation par fonction (BFLA)
Voir `07_ACCESS_CONTROL.md`. Défauts trouvés et corrigés : F1 (BFLA financière), F3 (prestataire), F4 (oracle). Identifiants entiers et UUID (tâches) jouées avec de vraies valeurs dans les balayages.

## 4. Affectation de masse
`test_every_modelform_leaves_ownership_and_privilege_fields_out` parcourt tous les `ModelForm` du projet : aucun champ `user`, `organisation`, `role`, `role_agence`, `is_staff`, `is_superuser`, `is_active`, `groups`, `jeton_hash`, `revoque_le`, `expire_le`, `validee_par`, et aucun `fields = '__all__'` ni liste implicite (seule exception documentée : `password` des formulaires d'inscription). Comportement : `test_posted_ownership_fields_are_not_trusted_on_a_create_route`. Statut : **aucun défaut trouvé**.

## 5. SSRF
Un seul module ouvre des connexions sortantes : `identites/http.py` (OIDC : échange de code, JWKS). Garde : `test_only_the_identity_http_module_opens_outbound_connections` (urllib.request, requests, httpx, aiohttp, http.client, socket.create_connection ; un module de plus échoue). Les URL sont des constantes https des fournisseurs (Google, Apple, Microsoft ; le tenant Microsoft vient de la configuration et est validé par GUID) ; schéma https exigé (`test_the_outbound_door_refuses_every_scheme_but_https` : http, file, ftp, gopher, javascript refusés) ; délai 8 s, réponse ≤ 256 Ko. `test_no_outbound_url_is_read_from_a_request`. Aucune requête sortante construite depuis une donnée d'utilisateur ⇒ **NOT APPLICABLE** pour une liste d'autorisation de destinations : la liste est le code (3 fournisseurs). Risque résiduel : pas de blocage des adresses privées si une URL de fournisseur devenait configurable (elles ne le sont pas).

## 6. Redirection ouverte
Paramètres examinés : `next` (connexion, `accounts/retour_connexion.py`), `suite` (réacceptation CGU, `accounts/views_reacceptation.py`), `next` (profils, `profils/redirections.py`), `suite` du mandat (liste fermée `SUITES_AUTORISEES`), `cible` (abonnement : code de plan, jamais une URL). 12 charges testées (`https://`, `//`, `///`, `/\`, `\\`, `http:`, `javascript:`, `data:`, tabulation et saut de ligne intégrés, `%2f`) : toutes ramenées à une destination locale. Statut : **aucun défaut trouvé**.

## 7. Assistant IA et agents
- **Assistant IA : NOT APPLICABLE — il n'existe pas dans le code.** `test_no_llm_sdk_is_imported_by_the_application` : aucun import de SDK de modèle de langage. S'il est introduit, ce test échoue et impose : permissions de l'utilisateur pour lequel il agit, périmètre d'agence, aucun SQL libre.
- **Agents (moteur de tâches `core/taches.py`)** : toutes les actions enregistrées ont `handler=None` (elles *suggèrent*, une personne acquitte ; vérification de clôture sur la fiche réelle) ; `test_task_engine_actions_have_no_autonomous_handler` échoue si un gestionnaire d'exécution apparaît (à examiner : portée = agence de la tâche, droits de la personne qui valide). Les décisions passent par `effectuer_transition` avec la permission de la transition dans l'agence de la tâche (testé : `test_the_engine_refuses_a_decision_from_another_agency`).
- **Pas de SQL arbitraire** : `test_no_arbitrary_sql_or_code_execution_in_the_application` (`.raw(`, `RawSQL`, `.extra(`, `eval`, `exec`, `subprocess`, `os.system`, `pickle.loads`, `yaml.load`) ; seule exception : `core/introspection_dossier.py` (deux commandes `git` à arguments constants).

## 8. CORS, tailles de requête, pagination, exposition de données
- **CORS** : aucun middleware ni application CORS, aucune origine joker dans `CSRF_TRUSTED_ORIGINS`, aucune réponse (GET ou OPTIONS avec `Origin` étranger) ne porte `Access-Control-Allow-Origin` ni `…-Credentials`. Restrictif par absence.
- **Tailles** : `DATA_UPLOAD_MAX_MEMORY_SIZE` (défaut Django 2,5 Mo) et `DATA_UPLOAD_MAX_NUMBER_FIELDS` (1000) bornés (testé) ; un formulaire à trop de champs ⇒ 400 sans plantage. Fichiers : agent « fichiers ».
- **Pagination** : `core/pagination.py`, 50 lignes constantes, jamais lues dans la requête (`test_no_view_reads_the_page_size_from_the_request`) ; pages illisibles, négatives, énormes ⇒ valeur sûre.
- **Exposition excessive** : `healthz`/`readyz` = `{"status"}` seul ; `metrics` fermé sans jeton ; pages d'erreur sans trace ni chemin ; webhook sans détail.

## 9. Caches
Trois usages seulement (`accounts/utility/login_throttle.py`, `identites/jeton.py`, `identites/limitation.py`) : compteurs à clé hachée, clés publiques des fournisseurs, sessions. Aucune donnée d'agence en cache : le risque « clé sans périmètre d'autorisation » est **NOT APPLICABLE** aujourd'hui, et `test_caches_hold_no_agency_data` échoue si un usage de plus apparaît (`cache.set`, `cache_page`, `lru_cache`…).

## 10. Non prouvé / hors périmètre
- Exécution sur PostgreSQL (RLS : autre agent) ; suite complète (le chef la lance).
- Webhooks (signature, rejeu, montants) : agent prix/paiements — seulement classés ici.
- Contenu des téléchargements de fichiers : agent fichiers.
- Aucune mesure de temps de réponse (oracles par le temps).
