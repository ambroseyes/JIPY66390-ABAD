# 11 — XSS, injection SQL et CSP (SEC-07)

Base : `45b1c07`. Aucune vulnérabilité trouvée ; aucun code applicatif modifié.

## IN-01 — XSS — FIXED AND VERIFIED (aucun défaut ; garde ajoutée)
- Recherche : `mark_safe` (constantes d'icônes et sous-gabarits échappés), `|safe` (un seul, `templates/champ_compte_saisie.html:2`), `autoescape` (aucun), `innerHTML`/`insertAdjacentHTML`/`document.write` dans `static/js` et `accounts/static/js` (aucun ; `design/` et `docs/` sont hors application), URLs `href` issues d'une saisie (`URLField.site_web` jamais rendu), exports CSV/XLSX (`cellule_sure`, cellules texte forcées).
- Preuve : `test_a_payload_stored_in_every_text_field_is_rendered_escaped_on_every_page` pose `"'><svg onload=alert(1)><script>alert(1)</script>` dans chaque champ texte libre (+ suffixe de clé primaire) de chaque modèle puis ouvre toutes les routes (sans paramètre et avec identifiants) : aucune charge brute ; la charge est bien affichée échappée sur plus de 15 pages (le détecteur n'est pas vide).
- Mutation : remplacer `|linebreaksbr` par `|safe` dans `md_conformite/echeance_detail.html` fait échouer le test (RED, 2 pages signalées) ; revenu à l'état initial ensuite (GREEN).
- Fiche IN-02 (faible) : `|safe` sur `help_text`. Aujourd'hui des textes statiques ; reste un piège si un `help_text` devient dynamique. Non corrigé : décision humaine (retirer `|safe`, ce qui échappe les éventuelles balises des textes d'aide).

## IN-03 — Injection SQL — FIXED AND VERIFIED (aucun défaut ; garde ajoutée)
- Aucun `.raw()`, `.extra()`, `RawSQL`. `cursor.execute` : requête constante (`core/health.py`) ou noms de table issus du modèle (`controler_valeurs_financieres`, `controler_montants_operations`), jamais d'une saisie. `core/listes.py` : liste autorisée pour le tri.
- Test : `test_sql_payloads_in_query_parameters_change_nothing` envoie 3 charges (`' OR '1'='1`, `"; DROP TABLE auth_user; --`, `%`) dans 13 paramètres (`q`, `tri`, `sens`, `page`, `jours`, `bail`, `fournisseur`, `type`, `statut`, `niveau`, `agence`, `bien`, `suite`) sur chaque route : aucune erreur 5xx, aucune ligne en plus par rapport à un terme sans correspondance, tables intactes. Durée : environ 90 s.
- Hors preuve : les 8 charges initiales ont été réduites à 3 pour tenir le temps de la suite ; les imports de fichiers n'existent pas dans le code applicatif.

## IN-10 — CSP : préparation de l'application stricte — PARTIALLY FIXED
Politique actuelle : `Content-Security-Policy-Report-Only` (`src/middleware_en_tetes.py`), non basculée.
Violations réelles inventoriées (gabarits servis) :
| Type | Occurrences | Détail |
|---|---|---|
| Script en ligne | 0 | seul `reinitialisation-du-mot-de-passe.html` (orphelin, non servi) |
| Gestionnaire `on*=` / `javascript:` | 0 | |
| Ressource d'une autre origine | 0 | favicon externe dans le gabarit orphelin seulement |
| `style=` en ligne | 5 | `profils/_progression.html` (largeur calculée), `code-messages/{error,info,success,warning}.html` |
| Balise `<style>` | 2 | `400.html`, `500.html` |
Conclusion : `script-src 'self'` peut être appliquée sans nonce. Pour appliquer `style-src 'self'` : remplacer ces 7 sites par des classes (jauge : classes par pas), puis passer l'en-tête en mode bloquant (décision humaine, après période de rapport en production).
Test : `InventaireCspTests` (aucun script en ligne, aucun gestionnaire, aucune ressource externe, liste fermée des styles en ligne, politique restée en rapport seul sans origine externe).
