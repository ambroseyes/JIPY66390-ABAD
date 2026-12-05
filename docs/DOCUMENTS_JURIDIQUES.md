# Documents juridiques versionnés

Les conditions générales et les autres textes juridiques ne sont pas écrits dans les gabarits : ils sont des **documents versionnés** (`core.models.DocumentJuridique`), pour pouvoir les mettre à jour, les figer et prouver ce qui a été présenté.

## Cycle de vie

1. **Brouillon.** `python manage.py charger_documents_juridiques` lit `core/documents_juridiques/<type>-<version>.<langue>.md` (première ligne `# Titre`) et crée ou met à jour des **brouillons**. La commande ne publie jamais ; elle est rejouable ; elle refuse d'écraser une version publiée dont le fichier a changé.
2. **Relecture.** Dans l'administration (`/admin/`, « Documents juridiques »), relire le texte ; il peut encore être modifié tant qu'il est brouillon (l'empreinte SHA-256 suit).
3. **Publication.** Action « Publier les documents sélectionnés ». Elle est **refusée tant que le texte porte une marque de brouillon** : « Projet soumis à validation », « Lorem ipsum », « À COMPLÉTER ». Elle enregistre la date de publication et la date d'entrée en vigueur (immédiate par défaut).
4. **Version figée.** Une version publiée ne change plus : ni son texte, ni son titre, ni ses dates, ni sa suppression (refusé par le modèle, y compris en masse, et dans l'administration). Une évolution est une **nouvelle version** (`2.0`…), à charger puis à publier.

## Ce que la page publique affiche

`/conditions-generales/` affiche la version publiée **en vigueur** (date atteinte, la plus récente). À défaut, le dernier brouillon, avec un bandeau « Projet soumis à validation : ce texte n'a pas de valeur contractuelle définitive ». S'il n'y a rien : « pas encore publiées ». Une version publiée dont la date d'entrée en vigueur est future n'est jamais présentée comme en vigueur. Le texte est mis en page par `core/texte_juridique.py` (titres, paragraphes, listes, gras) sans jamais produire de HTML : aucun balisage saisi n'est interprété.

La fenêtre « Détails » de la page de création de compte, qui affichait du faux texte (lorem ipsum), renvoie désormais vers cette page. Un test interdit tout « lorem ipsum » dans les gabarits.

## État

| Document | Fichier | État |
|---|---|---|
| Conditions générales d'utilisation | `cgu-1.0.fr.md` | **Brouillon** : texte fourni, « Version 1.0 — Projet soumis à validation ». Non publiable tel quel. |
| Conditions générales de vente | — | Non fournies (modèle économique à définir). |
| Politique de confidentialité | — | Non fournie. |
| Mentions légales | — | Non fournies ; l'article 2 des CGU y renvoie. |
| Politique relative aux cookies | — | Non fournie (à évaluer). |
| Accord de traitement des données (DPA) | — | Non fourni. |

## Ce qui reste à faire

- **Avant de publier les CGU** : faire valider le texte par l'exploitant et son conseil, retirer la ligne « Projet soumis à validation », renseigner l'identité de l'exploitant (raison sociale, forme juridique, immatriculation, siège, e-mail) dans les mentions légales vers lesquelles l'article 2 renvoie. Aucune identité, coordonnée ni clause commerciale n'est inventée ici.
- **Traçabilité des acceptations** (lot suivant) : enregistrer, à l'inscription, quelle version (identifiant et empreinte) quelle personne a acceptée et quand ; n'enregistrer une acceptation que pour une version **publiée** (on n'accepte pas un brouillon).
- **Modifications contractuelles** : demander une nouvelle acceptation d'une nouvelle version publiée (article 15 des CGU).
- Distinguer l'acceptation des CGU du consentement à des traitements facultatifs de données personnelles.
