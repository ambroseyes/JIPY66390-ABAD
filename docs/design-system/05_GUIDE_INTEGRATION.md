# 05 — Guide d'intégration

```django
{% load xxl_icons %}
<a class="xxl-icon-label" href="{% url 'liste_baux' %}">{% xxl_icon "bail" size=24 %}<span>Baux</span></a>
<button type="button" class="xxl-icon-container" aria-label="Rechercher">{% xxl_icon "rechercher" size=20 %}</button>
<button type="button" class="xxl-icon-container">{% xxl_icon "fermer" label="Fermer" %}</button>
{% xxl_icon "immeuble" variant="clair" size=40 %}   {# illustration sur fond clair #}
{% xxl_icon "immeuble" variant="sombre" size=40 %}  {# sur fond nuit #}
```

- `variant` : `mono` (défaut, suit la couleur du texte), `clair`, `sombre`. `size` : entier 12–96 (24 par défaut, 44 px de cible via `.xxl-icon-container`).
- Identifiant, variante ou taille invalides : `TemplateSyntaxError` explicite en DEBUG, en test ou avec `XXL_ICONS_STRICT = True` ; sinon rien n'est rendu et un avertissement est journalisé.
- La balise historique `{% icone "nom" "classe" %}` (barre latérale) reste valide, avec ses alias.
- CSS : ajouter dans `templates/base_app.html` (et `base_acces.html` si besoin) `<link rel="stylesheet" href="{% static 'css/design-system/icons.css' %}">`.
- Statiques à noms versionnés : le gabarit passe par `{% static %}`, donc `collectstatic` doit avoir collecté `xxl-icons/`.
- Tailles : 24–40 px pour les modules, 20–24 px pour les actions, 16 px seulement après contrôle, en mono.
- Tests : `manage.py test tests.test_xxl_icons`.
