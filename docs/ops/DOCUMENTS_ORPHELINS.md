# Documents sans propriétaire : les rattacher à la main

**Pourquoi.** Avant la migration `md_GED.0002`, un document pouvait être créé sans propriétaire de compte. La migration
`md_GED.0004` reprend le propriétaire d'un document quand **tous** ses liens concordent (classeur, propriétaire, bail). Les autres
restent sans propriétaire : ils sont **invisibles** dans l'application, et ils **bloquent la suppression du compte** qui possède
l'un de leurs objets liés. Aucun code ne devine à votre place à quelle agence ils appartiennent.

## 1. Voir ce qu'il reste

```
python manage.py rattacher_documents --lister
```

La commande affiche un numéro par document et ses liens, jamais le nom ni le fichier. Exemple de sortie :

```
2 document(s) sans propriétaire :
  document n°41 : proprietaire n°7 (compte n°3), bail n°12 (compte n°5)
  document n°58 : bien n°9 (non vérifiable : sans compte)
```

- `compte n°X` : l'agence à laquelle appartient ce lien. Deux comptes différents sur un même document, comme le n°41 ci-dessus,
  est le cas « conflit » que la migration n'a pas pu trancher : décidez, au besoin avec la personne concernée.
- `non vérifiable` : le bien, le contact, l'immeuble et l'autre utilisateur n'ont pas de compte dans la base ; la commande ne peut
  pas contrôler l'agence. Regardez le document dans l'administration avant de décider.

## 2. Rattacher un document

```
python manage.py rattacher_documents --document 41 --utilisateur gerant@agence.fr
```

La commande refuse, sans rien changer, dans ces cas :
- le document a déjà un propriétaire (jamais d'écrasement, y compris si quelqu'un le rattache entre-temps) ;
- l'adresse ne correspond à aucun compte, ou à plusieurs ;
- un lien vérifiable (classeur, propriétaire, bail, copropriété) appartient à **une autre agence** que ce compte : un document
  ne doit pas passer dans une agence différente de ses liens ;
- un document du même nom existe déjà dans ce compte (le nom est unique par compte).

En cas de succès, un événement d'audit « Document sans propriétaire rattaché à un compte » est écrit (numéro du document et du
compte, sans nom ni adresse).

## 3. Cas qu'il faut traiter hors de la commande

- Document dont le nom existe déjà dans l'agence : le renommer dans l'administration, puis relancer.
- Document sans aucun lien et sans trace de son origine : si personne ne le reconnaît, ne le supprimez pas sans l'avoir ouvert ;
  le rattacher à un gérant est plus sûr que le perdre.
- Après chaque série de rattachements, relancez `--lister` jusqu'à obtenir « Aucun document sans propriétaire ».
