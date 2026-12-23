# 10 — Validation serveur et assignation en masse (SEC-06)

Base : `45b1c07`, branche `securite/entrees`. Données fictives uniquement.

## Constat
Aucune vulnérabilité exploitable trouvée. Les audits `04_SECURITY_ASSESSMENT.md` restent valables et n'ont pas été refaits.

## Fiche IN-08 — valeurs hostiles — FIXED AND VERIFIED (aucun défaut ; garde ajoutée)
- Composant : toutes les routes POST. Criticité : aucune.
- Preuve initiale : un balayage envoie 9 valeurs hostiles (`abc`, `-1`, 40 chiffres, NUL, `<script>`, vide, `1e999`, date invalide, `NaN`) dans l'union de tous les champs de formulaire du projet et des clés lues dans `request.POST` (> 150 noms), sur toutes les routes, en gérant connecté. Résultat : aucune réponse 5xx ; plus de 200 réponses atteignent réellement la vue (200/302/400).
- Cause racine d'un éventuel défaut : conversions `int()`/`Decimal()` non protégées. Lues à la main : `accounts/views_reacceptation.py:46` (`ValueError` capturé), `md_locative/views.py:335,527` (`InvalidOperation` capturé).
- Test : `tests/test_securite_entrees.py::ValidationHostileTests::test_hostile_values_in_every_known_field_never_cause_a_server_error`. Pas de RED : aucun défaut à reproduire.
- Risque résiduel : le balayage n'envoie que des valeurs texte ; un envoi de fichier hostile n'est pas couvert (voir SEC-11 de l'évaluation).

## Fiche IN-09 — assignation en masse — FIXED AND VERIFIED (aucun défaut ; garde ajoutée)
- Preuve : inspection de 33 ModelForms (aucun `__all__`, aucun `exclude`) ; seul champ au nom sensible : `statut` du dossier de travaux (`md_travaux/forms.py:37`), statut métier saisi par l'utilisateur, sans effet sur un paiement ni une validation. Les boucles `setattr` (`profils/forms.py:71,77`) itèrent sur une table fixe de noms.
- Test : `test_forbidden_fields_added_to_a_post_have_no_effect` ajoute `is_superuser`, `is_staff`, `role`, `organisation(_id)`, `user(_id)`, `owner_id`, `statut`, `prix`, `solde`, `valide`, `validee_par` à chaque POST de chaque route : aucun droit d'administration accordé, aucun rôle changé, aucune ligne rattachée à un autre compte ou une autre agence.
- Décision humaine : `statut` de `DossierTravauxForm` — confirmer qu'aucune transition d'état n'est à contrôler.

## Tri et recherche
`core/listes.py` : seule une clé déclarée choisit le champ trié, sens normalisé, terme borné à 100 caractères.
