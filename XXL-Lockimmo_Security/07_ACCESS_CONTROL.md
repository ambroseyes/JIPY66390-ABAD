# 07 — Contrôle d'accès applicatif (SEC-04 : RBAC / ABAC / ReBAC, isolation organisationnelle, objet par objet)

Base : branche `securite/secure-by-design` (45b1c07) ; travaux dans le commit `1165aac`. Tests lancés sur SQLite (`DJANGO_DEBUG=true`) ; **PostgreSQL non rejoué par cet agent** (RLS : autre agent). Données fictives uniquement.

## 1. Modèle d'autorisation (état constaté)

| Couche | Mécanisme | Où | Refus par défaut |
|---|---|---|---|
| RBAC | Permissions du catalogue portées par 3 rôles système (gérant, collaborateur, lecture seule) et par des **rôles d'agence** délégables | `core/catalogue.py`, `core/autorisation.py::peut`, `core/roles_agence.py` | oui : utilisateur anonyme, inactif, sans adhésion, permission inconnue, rôle d'une autre agence ⇒ refus |
| ReBAC (relation) | Appartenance `Membre(user, organisation)` ; agence active vérifiée contre les adhésions à chaque requête ; accès externe = relation (bail ↔ personne) relue à chaque lecture | `core/agence_active.py`, `core/middleware.py::AgenceActiveMiddleware`, `md_locative/portail.py::_relation_vivante` | oui |
| ABAC (attributs) | Périmètre explicite dans chaque requête (`fiches_de_l_agence`, `perimetre_de(user).q`) ; droit lié à la nature de la donnée (finance) ; suppression liée au nom de route | `core/scope.py`, `core/middleware.py::RolesMiddleware` | oui |
| Contrôle central | `RolesMiddleware` avant la vue : écriture refusée en lecture seule, suppression réservée au gérant, **finance exige `finance.consulter`** | `core/middleware.py` | oui |

Principes appliqués : un identifiant (entier, UUID) n'est jamais une permission ; l'organisation transmise par le navigateur (champ, session, filtre) n'est jamais crue sans vérification d'appartenance (`views_agences.choisir`, `AgenceActiveMiddleware`, `tresorerie._utilisateur_dans`).

## 2. Scénario d'isolation obligatoire (réexécutable)

`tests/test_isolation_scenario.py` (17 tests). Deux agences : **A** (Alice gérante, un collaborateur, un lecteur, un membre au rôle d'agence *sans droit financier*) et **B** (Bob gérant, un collaborateur, un lecteur). Alice possède 2 fiches par modèle (textes marqués), un loyer au montant distinctif (98 765,43), deux baux avec locataires, un document rattaché, une tâche, un accès externe.

| Niveau | Preuve | Test |
|---|---|---|
| Consultation (routes à identifiant, GET) | aucun marqueur ni montant d'A pour les 3 profils de B | `test_every_profile_of_agency_b_reads_nothing_of_agency_a` |
| Modification / suppression (POST) | tables inchangées pour les 3 profils de B | `test_every_profile_of_agency_b_changes_nothing_of_agency_a` |
| Pages sans identifiant : listes, recherche, tableaux de bord | aucun marqueur d'A chez B ; aucun montant chez le membre sans droit financier | `test_pages_without_identifier_leak_nothing_across_agencies_nor_figures_without_right` |
| Recherche texte | rien d'A chez B (témoin : Alice voit ses marqueurs) | `test_search_by_text_reveals_nothing_of_another_agency` |
| Exports CSV / Excel / PDF | cellules XLSX et CSV de B sans montant d'A ; filtre `bail=<A>` ⇒ 404 | `test_exports_of_agency_b_hold_no_figure_of_agency_a` |
| Horizontal, même agence | membre sans droit financier : 403 sur relevés (CSV, XLSX, PDF), trésorerie, rapprochement, rentabilité, quittance, solde, loyers ; aucun chiffre dans aucune page ni sur l'accueil ; témoins : gérante, collaborateur, lecteur voient le montant | `test_a_member_without_financial_right_*`, `test_the_control_profiles_of_agency_a_do_see_the_amount`, `test_the_figure_detector_sees_the_amount_*` |
| Tâches asynchrones | B ne décide aucune tâche d'A (404/403) ; lecteur d'A refusé ; le moteur refuse une décision hors agence ; tâche inchangée | `test_tasks_of_agency_a_*`, `test_the_engine_refuses_a_decision_from_another_agency` |
| Extranet propriétaire / locataire | un accès locataire ne voit ni l'autre bail ni l'autre locataire ni un document non ouvert ; révocation immédiate ; B ne révoque ni ne consulte la page d'accès d'A ; lecteurs refusés | `test_an_external_tenant_access_*`, `test_a_revoked_external_access_*`, `test_a_read_only_member_cannot_issue_*` |
| Organisation transmise par le navigateur | `choisir` d'une agence étrangère ⇒ 404 ; agence active forgée en session ignorée ; champs `user`/`organisation` postés ignorés à la création | `tests/test_api_securite.py::IdentifiantEtAgenceDuNavigateurTests` |
| Caches | aucun cache de donnée d'agence (3 usages : limitation de débit, clés publiques OIDC, sessions) ; un usage de plus fait échouer la garde | `AgentsEtCachesTests::test_caches_hold_no_agency_data` |
| Webhooks | fermé sans signature valide, réponse sans détail | `test_acces_refus_par_defaut.py`, `ExpositionDeDonneesTests` |
| Notifications | aucune notification interne n'existe (« Aucune notification n'est envoyée », `core/taches.py`) ; e-mails de relance : POST par identifiant, balayés (outbox vide pour B et visiteur) | balayages existants |
| Assistant IA et agents | voir `19_API_SECURITY.md` §7 | `AgentsEtCachesTests` |

**Fiabilité du balayage (SEC-04-F5)** : `tests/support_matrice_acces.py::connecter` rouvre ET vérifie le profil (`_auth_user_id`, ou absence de session pour le visiteur) avant CHAQUE requête ; un écart lève `ProfilNonConnecte`. Les balayages existants (`test_balayage_inter_comptes`, `test_balayage_ecriture`) l'utilisent. Trois autres défauts de l'ancien balayage corrigés (voir fiche F5).

## 3. Fiches de vulnérabilités

### SEC-04-F1 — Pas de droit financier distinct : toute personne pouvant *lire* lit et exporte toute la finance de l'agence
- Composant : contrôle d'accès horizontal (BFLA) — `core/middleware.py`, `core/catalogue.py`, `md_cptable`, `md_finance`, `md_locative.views_finance|views_solde|views_pilotage`, loyers/relances de `md_locative.views`, accueil.
- Criticité : **Moyenne** (confidentialité intra-agence ; l'exigence du cahier des charges demande un gestionnaire « sans droit financier »).
- Preuve initiale (assainie) : agence A, membre portant un rôle d'agence `donnees.lire + donnees.ecrire` ; GET relevés CSV/XLSX/PDF, trésorerie, rapprochement, rentabilité, solde, liste des loyers ⇒ 200 ; GET quittance ⇒ 302 ; accueil affiche le montant marqué. 11 échecs au premier passage du scénario (10 routes + accueil).
- Impact : un membre en lecture seule ou à rôle restreint obtient chiffres de loyers, arriérés, grand livre, prêts et exports.
- Cause racine : le catalogue n'a qu'une permission de lecture (`donnees.lire`) pour toutes les données ; le périmètre d'agence est bien appliqué mais aucun attribut « financier » n'est évalué.
- Correction : permission `finance.consulter` (portée par les trois rôles système, donc comportement inchangé pour eux ; **déléguable** aux rôles d'agence) ; `RolesMiddleware` refuse toute méthode sur les routes financières sans ce droit (modules `md_cptable.`, `md_finance.`, `md_locative.views_finance|views_solde|views_pilotage` + 13 noms de routes de `md_locative.views`) ; l'accueil (`annonces/home.py`, `indicateurs.py`) retire indicateurs, alertes et encaissements financiers ; migration `core.0017` (réversible) accorde le droit aux rôles d'agence existants pour ne rien retirer sans décision.
- Fichiers : `core/catalogue.py`, `core/middleware.py`, `core/roles_agence.py`, `core/migrations/0017_droit_financier_des_roles_d_agence.py`, `annonces/home.py`, `annonces/indicateurs.py` ; tests mis à jour : `tests/test_permissions_iam.py`, `tests/test_roles.py` (un compte sans adhésion reçoit désormais 403 en lecture de la comptabilité, 200 avant).
- Tests : `tests/test_isolation_scenario.py` (RED : 11 échecs, GREEN : 0), `tests/test_droit_financier.py` (4), `tests/test_acces_refus_par_defaut.py::test_every_financial_route_name_is_really_a_route…` (une route de loyers/règlements/relances non classée financière fait échouer).
- Résultat : GREEN. Risque résiduel : (a) les rôles d'agence existants gardent l'accès financier jusqu'à décision du gérant ; (b) la contrainte porte sur la route : une nouvelle page affichant un montant hors modules financiers doit être classée (le balayage « aucun chiffre » la détecte pour les pages atteintes) ; (c) le décompte des baux/prêts suivis reste visible (nombres, pas de montants) ; (d) les exports d'un autre module que ceux balayés ne sont pas couverts.
- Statut : **FIXED AND VERIFIED** (SQLite).

### SEC-04-F2 — Révocation d'un accès externe sans droit restant : erreur 500
- Fichier : `md_locative/views_portail.py::revoquer_acces`. Criticité : Faible (disponibilité, cas limite).
- Preuve : POST `revoquer_acces` sur un accès sans `DroitAcces` ⇒ `NoReverseMatch … 'pk': None` (exception non gérée). Trouvée en jouant la matrice avec des données rattachées à l'agence.
- Cause : `redirect("acces_du_bail", pk=None)`. Correction : retour à `liste_baux` quand aucun bail n'est lié.
- Test : `test_revoking_an_external_access_without_any_right_redirects_instead_of_crashing` (erreur puis OK). Risque résiduel : aucun connu. Statut : **FIXED AND VERIFIED**.

### SEC-04-F3 — Prestataire d'une autre agence lisible par identifiant (reprend SEC-12 de `04_SECURITY_ASSESSMENT.md`)
- Fichier : `core/views_graphe.py::contexte`. Criticité : Faible (nom d'un artisan, annuaire sans propriétaire).
- Preuve : Bob (agence B) `GET /XXL-IMMO/graphe/contexte/?vue=prestataire&fournisseur=<id cité par A>` ⇒ l'intitulé « Biens liés à marqueur429 » (nom du prestataire d'A) apparaît.
- Cause : `FICHE_FOURNISSEUR.objects.filter(pk=…)` sans périmètre. Correction : résolution parmi `fournisseurs_de_l_agence(user)` uniquement.
- Test : `test_a_supplier_cited_only_by_agency_a_is_not_readable_by_identifier_from_agency_b` (RED puis GREEN, témoin : Alice voit le nom). Risque résiduel : l'annuaire reste global en base (décision d'architecture : ajouter une colonne d'agence si les noms deviennent sensibles). Statut : **FIXED AND VERIFIED**.

### SEC-04-F4 — Oracle d'existence des identifiants d'agence et de bien (trésorerie)
- Fichiers : `md_locative/tresorerie.py`, `md_locative/views_finance.py`. Criticité : Faible.
- Preuve : `?agence=<A>` par B ⇒ « Agence introuvable. » mais `?agence=987654` (inexistant) ⇒ « Ce filtre ne correspond à rien dans vos agences. » (idem « Bien introuvable. »). Différence = existence de l'identifiant.
- Correction : message unique `FILTRE_INTROUVABLE`. Test : `test_an_agency_or_property_filter_of_another_agency_is_indistinguishable_from_a_missing_one` (2 échecs puis OK). Risque résiduel : le temps de réponse n'a pas été mesuré. Statut : **FIXED AND VERIFIED**.

### SEC-04-F5 — Le balayage d'isolation déclarait « sûr » sans exercer certaines routes
- Fichiers : `tests/test_balayage_inter_comptes.py`, `tests/test_balayage_ecriture.py`, `tests/support_matrice_acces.py`. Criticité : Moyenne (fausse assurance).
- Défauts : (1) client connecté une seule fois : une route qui ferme la session faisait tourner la suite en visiteur ; (2) les paramètres UUID et nommés (`decision`, `operation`) recevaient « x » : `taches_decider`, `maintenance_acquitter_tache`, `operation_bail` répondaient 404 à tout le monde sans que leur filtre d'agence soit exercé ; (3) les modèles portant directement une clé `organisation` (tâches, rôles, accès externes, abonnement…) étaient créés par la fabrique dans une AUTRE organisation, jamais celle d'Alice.
- Correction : `connecter` (reconnexion vérifiée avant chaque requête) ; `valeurs_speciales` (UUID réels, décisions et opérations connues) ; `rattacher_a_l_agence_d_alice` (hors 4 journaux en ajout seul, listés).
- Preuve par mutation : filtre d'agence retiré de `operation_bail` ⇒ `test_another_account_reads_nothing_by_identifier` échoue (fuite détectée) ; filtre restauré ⇒ vert. Avant correction, `operation="x"` aurait produit 404 (lecture du code, mutation non rejouée sur l'ancien balayage).
- Résultat : GREEN (`test_balayage_inter_comptes` 10 tests, `test_balayage_ecriture` 8 tests). Risque résiduel : les routes à jeton (`portail`, `invitation`, `rejoindre`) reçoivent « x » dans les balayages ; leur isolation est prouvée par les tests dédiés du scénario. Statut : **FIXED AND VERIFIED**.

## 4. Défauts recherchés et non trouvés (avec preuve)

| Sujet | Résultat | Preuve |
|---|---|---|
| Isolation inter-agences par identifiant (BOLA) sur 231 routes applicatives | aucune fuite après correction du balayage | 17 + 10 + 8 tests verts |
| Affectation de masse | aucun `ModelForm` n'expose `user`, `organisation`, rôle ni privilège (seul `password` à l'inscription, par conception) ; création avec `user`/`organisation` postés : agence et auteur de l'appelant | `test_every_modelform_leaves_ownership_and_privilege_fields_out`, `test_posted_ownership_fields_are_not_trusted_on_a_create_route` |
| Agence active forgée | ignorée sans adhésion | `test_a_forged_active_agency_in_the_session_is_ignored` |
| Rôle d'une autre agence attribué | refusé | `test_the_financial_right_cannot_be_granted_to_another_agency_role`, `tests/test_roles_agence.py` |
| Administration | 299 routes refusent visiteur et compte non « staff » | `test_every_admin_route_refuses_a_visitor_and_a_non_staff_member` |

## 5. Décisions humaines attendues
1. Garder l'accès financier aux rôles d'agence existants (migration 0017) ou les retirer par défaut ?
2. L'annuaire des prestataires (`FICHE_FOURNISSEUR`) doit-il rester global ?
3. Nouveau comportement : un compte sans adhésion reçoit 403 (au lieu de 200 vide) sur la comptabilité : à confirmer.
4. Conflit de numéro de migration possible : `core.0017` (un autre agent peut créer une migration `core` : fusion à prévoir).
