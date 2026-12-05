# Documents juridiques versionnés

Les conditions générales et les autres textes juridiques ne sont pas écrits dans les gabarits : ils sont des **documents versionnés** (`core.models.DocumentJuridique`), pour pouvoir les mettre à jour, les figer et prouver ce qui a été présenté.

## Cycle de vie

1. **Brouillon.** `python manage.py charger_documents_juridiques` lit `core/documents_juridiques/<type>-<version>.<langue>.md` (première ligne `# Titre`) et crée ou met à jour des **brouillons**. La commande ne publie jamais ; elle est rejouable ; elle refuse d'écraser une version publiée dont le fichier a changé.
2. **Relecture.** Dans l'administration (`/admin/`, « Documents juridiques »), relire le texte ; il peut encore être modifié tant qu'il est brouillon (l'empreinte SHA-256 suit).
3. **Publication.** Action « Publier les documents sélectionnés ». Elle est **refusée tant que le texte porte une marque de brouillon** : « Projet soumis à validation », « Lorem ipsum », « À COMPLÉTER ». Elle enregistre la date de publication et la date d'entrée en vigueur (immédiate par défaut).
4. **Version figée.** Une version publiée ne change plus : ni son texte, ni son titre, ni ses dates, ni sa suppression (refusé par le modèle, y compris en masse, et dans l'administration). Une évolution est une **nouvelle version** (`2.0`…), à charger puis à publier.

## Ce que les pages publiques affichent

Six pages, une par document : `/conditions-generales/`, `/conditions-generales-de-vente/`, `/mentions-legales/`, `/politique-de-confidentialite/`, `/dpa/`, `/politique-cookies/` (`core/juridique.py`). Chacune affiche la version publiée **en vigueur** (date atteinte, la plus récente).

- **Un brouillon n'est jamais montré au public** : il porte ses marques de projet (« [À COMPLÉTER] », « [À VÉRIFIER] »…). Seuls le voient le personnel (`is_staff`) et toute personne quand la plateforme est en démonstration ou en développement (`DEMO_MODE`, `DEBUG`), avec un bandeau « Projet soumis à validation : ce texte n'a pas de valeur contractuelle définitive ». Pour le public, sans version publiée : « Ce document n'est pas encore publié ».
- Une version publiée dont la date d'entrée en vigueur est future n'est jamais présentée comme en vigueur.
- Le pied de page des pages d'accès liste les documents que **le demandeur** peut lire (aucun lien vers une page vide) ; la liste n'est calculée que par les pages qui l'utilisent (aucune requête de plus ailleurs).
- Le texte est mis en page par `core/texte_juridique.py` (titres, paragraphes, listes, gras) sans jamais produire de HTML : aucun balisage saisi n'est interprété.
- La fenêtre « Détails » de la création de compte, qui affichait du faux texte (lorem ipsum), renvoie vers la page des CGU. Un test interdit tout « lorem ipsum » dans les gabarits.

## Le dossier V1.0 (fourni, non validé)

| Document | Fichier chargé | Marques de projet encore présentes |
|---|---|---|
| Conditions générales d'utilisation | `cgu-1.0.fr.md` (= `01-CGU.md`) | oui |
| Conditions générales de vente et d'abonnement | `cgv-1.0.fr.md` (= `02-CGV.md`) | oui |
| Mentions légales | `mentions_legales-1.0.fr.md` (= `03-…`) | oui (16 champs à compléter) |
| Politique de confidentialité | `confidentialite-1.0.fr.md` (= `04-…`) | oui |
| Accord de traitement des données (DPA) | `dpa-1.0.fr.md` (= `05-…`) | oui (20 champs à compléter) |
| Politique relative aux cookies | `cookies-1.0.fr.md` (= `06-…`) | oui |

Les fichiers sont repris **sans modification** (le texte stocké est exactement celui du fichier, après son titre ; un test le vérifie). **Aucun n'est publiable en l'état** : la publication refuse tout texte qui porte « [À COMPLÉTER] », « [À VÉRIFIER] », « Projet à valider », « Projet v… », « Projet soumis à validation », « Lorem ipsum » ou une note de rédaction. Ces marques ne se retirent pas pour simuler une validation : on complète le texte avec les pièces demandées par le guide, on le fait valider, puis on publie.

Le guide (`docs/juridique/00-LIRE-AVANT-PUBLICATION.md`) liste les pièces manquantes (justificatif RNE/Kbis, coordonnées, médiateur, tarifs, encadré D.211-4, hébergeur, cartographie RGPD, réversibilité…) et les sources officielles. Le cahier des charges du développeur (`docs/juridique/07-INSTRUCTIONS-DEVELOPPEUR.md`) définit la suite ci-dessous.

## Ce qui reste à faire (cahier des charges 07)

| Lot | Contenu | Scénarios |
|---|---|---|
| Acceptation à l'inscription | Case CGU non précochée, version et empreinte envoyées et revérifiées côté serveur, compte et preuve en une transaction, conflit si la version a changé, double soumission ; **blocage des inscriptions publiques tant qu'aucune CGU validée n'est publiée** | LEG-01 à 04, 10 |
| Versions suivantes | Nouvelle version obligatoire contrôlée à la connexion et sur les requêtes métier, parcours de sortie toujours accessibles ; verrou des voies d'écriture (admin, API, jobs, bulk) | LEG-05 à 09 |
| Cookies | Inventaire des traceurs, consentement séparé par finalité seulement s'il existe des traceurs non exemptés | CK-01, CK-02 |
| Lecture seule | Fait au lot H3 (interface désactivée, refus serveur prouvé) ; compléter : appels API directs, import, validation, autre espace client | ACL-01 à 04 |
| Thème | Clair / Sombre / Système, `data-theme`, persistance, sans clignotement, compatible CSP | UI-01 à 03 |
| Réseaux sociaux | Cinq liens (ajouter YouTube), hôtes exacts autorisés, variables dans `deploy/` | SOC-01 |
| Dérive de migration | Comparer base et branche, `showmigrations auth`, ticket indépendant si l'écart `auth.User` est identique | MIG-01 |

Restent aussi à renseigner par l'exploitant : identité complète (raison sociale, SIREN, RCS, capital, siège, directeur de publication), médiateur, tarifs, hébergeur.
