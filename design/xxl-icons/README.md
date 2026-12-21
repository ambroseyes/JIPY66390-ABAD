# XXL-Lockimmo | Façades 2.0

Ouvrir Galerie.html localement. Choisir la taille et le thème, puis SVG pour télécharger le dessin ou Django pour copier son appel. Les couleurs de jour et de nuit sont dessinées en aplats. Le doré est un accent illustratif, sans valeur de statut. Le téléchargement conserve une grille de 24 unités à toutes les tailles.

## Installation Django
Copier static/xxl-icons/ dans un répertoire statique du projet et templates/xxl_icon.html dans un répertoire de gabarits. Activer django.contrib.staticfiles et les chemins correspondants. En production suivre la collecte habituelle des fichiers statiques. Utiliser exclusivement les identifiants du catalogue et des tailles numériques contrôlées par le développeur.

~~~django
<button type="button">
  {% include "xxl_icon.html" with icon="bail" size=24 variant="clair" only %}
  Baux
</button>
<button type="button" aria-label="Rechercher">
  {% include "xxl_icon.html" with icon="rechercher" size=20 variant="mono" only %}
</button>
~~~

Le paramètre variant accepte clair (par défaut), sombre ou mono. Le thème est explicite. Pour une commande colorée choisir mono et régler color sur le parent. Servir le sprite depuis la même origine. Si un CDN externe est imposé, utiliser les fichiers individuels clair ou sombre. Une image mono chargée par img ne reçoit pas la couleur CSS du parent.

## HTML
~~~html
<img src="/static/xxl-icons/clair/immeuble.svg" width="24" height="24" alt=""> Immeubles
~~~

Utiliser 24 à 40 px pour les modules, 20 à 24 px pour les actions et 16 px uniquement après contrôle, de préférence en mono. Réserver 44 px de zone tactile. Le composant est décoratif. Ajouter un libellé visible ou aria-label sur le bouton. Ne jamais exprimer un état par la couleur seule.

## Sources
icons.txt définit les noms, l’ordre et les tracés monochromes. build.cjs contient les illustrations en couleur dans le même ordre. Garder les identifiants et les positions stables. Exécuter node build.cjs dans ce dossier après modification. Pour étendre la série, mettre à jour le calcul des rangées de la planche. La galerie contient une illustration décorative en PNG et fonctionne hors ligne. Seuls les fichiers static et templates sont requis dans le logiciel.
