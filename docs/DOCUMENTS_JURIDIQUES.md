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
| Conditions générales d'utilisation | `cgu-1.0.fr.md` (= `01-CGU.md`) | non : validée le 21/12/2026, publiable |
| Conditions générales de vente et d'abonnement | `cgv-1.0.fr.md` (= `02-CGV.md`) | oui |
| Mentions légales | `mentions_legales-1.0.fr.md` (= `03-…`) | oui (16 champs à compléter) |
| Politique de confidentialité | `confidentialite-1.0.fr.md` (= `04-…`) | oui |
| Accord de traitement des données (DPA) | `dpa-1.0.fr.md` (= `05-…`) | oui (20 champs à compléter) |
| Politique relative aux cookies | `cookies-1.0.fr.md` (= `06-…`) | oui |

Les fichiers sont repris **sans modification** (le texte stocké est exactement celui du fichier, après son titre ; un test le vérifie). **Aucun n'est publiable en l'état** : la publication refuse tout texte qui porte « [À COMPLÉTER] », « [À VÉRIFIER] », « Projet à valider », « Projet v… », « Projet soumis à validation », « Lorem ipsum » ou une note de rédaction. Ces marques ne se retirent pas pour simuler une validation : on complète le texte avec les pièces demandées par le guide, on le fait valider, puis on publie.

Le guide (`docs/juridique/00-LIRE-AVANT-PUBLICATION.md`) liste les pièces manquantes (justificatif RNE/Kbis, coordonnées, médiateur, tarifs, encadré D.211-4, hébergeur, cartographie RGPD, réversibilité…) et les sources officielles. Le cahier des charges du développeur (`docs/juridique/07-INSTRUCTIONS-DEVELOPPEUR.md`) définit la suite ci-dessous.

## Acceptation des CGU à l'inscription (lot H5)

**Preuve.** `AcceptationJuridique` : identifiant de l'utilisateur, version exacte (clé étrangère protégée), empreinte SHA-256 du texte publié, date et heure UTC fixées par le serveur, contexte (`signup`, `update`, `checkout`), identifiant de requête, client contractant lorsque l'acceptation l'engage. Elle est **écrite une fois, jamais modifiée ni supprimée** (modèle immuable : `save`, `delete` et `update`/`delete` en masse sont refusés ; l'administration la montre en lecture seule). Aucune adresse IP ni agent utilisateur n'est conservé : aucune nécessité documentée. À la suppression d'un compte, la preuve reste, rattachée au seul identifiant numérique, sans donnée d'identité. Une version qui porte des preuves ne peut pas être supprimée. Unicité : une preuve par utilisateur et version sans client contractant ; une par utilisateur, version et client pour un engagement de client (CGV, DPA).

**Cycle de vie des versions.** Brouillon, publié, **archivé** (plus en vigueur, conservé, figé). Une version publiée fige aussi son exigence d'acceptation (`requiert_acceptation`, faux pour une simple correction éditoriale), son résumé des changements et son auteur de publication.

**Service transactionnel** (`core/acceptations.py`). Une acceptation n'est enregistrée que pour une version **publiée, dont la date d'entrée en vigueur est atteinte, qui exige une acceptation, qui est encore la version applicable** de son type et de sa langue, et dont l'empreinte présentée est celle du texte publié. Tout est recalculé dans la transaction, sur la ligne du document verrouillée (`select_for_update`) : une publication concurrente entre l'affichage et l'envoi est vue (« obsolète »). Rejouée, l'acceptation renvoie la preuve existante sans toucher à sa date. L'empreinte enregistrée est toujours celle du texte stocké, jamais une valeur fournie par le navigateur. Le code ne cite aucun numéro d'article des CGU (la numérotation du texte peut changer).

**Formulaires d'inscription** (particulier, professionnel, entreprise). Case **non précochée**, version et empreinte présentées en champs cachés, liens vers le texte et vers la politique de confidentialité (information, pas un consentement). À l'envoi, le serveur relit tout ; le compte, son profil et la preuve sont créés dans **une seule transaction** (un refus de la preuve annule le compte). Case absente : le formulaire est réaffiché avec l'explication. Version devenue obsolète, brouillon, version future ou empreinte différente : **409**, la version à jour est représentée, ni compte ni preuve. Double envoi : un compte, une preuve, la date initiale conservée.

**Sans CGU publiée en vigueur, l'inscription publique est fermée (503, « momentanément fermées »)**, pages d'inscription et page de choix comprises : on ne crée pas de compte en simulant une acceptation. Les comptes existants et la connexion ne changent pas. Conséquence à connaître : **tant que le texte des CGU est un brouillon, plus personne ne peut s'inscrire, y compris en démonstration et en développement** (les comptes de démonstration existants restent utilisables). Pour rouvrir l'inscription, publier une version propre des CGU.

Preuves : 36 tests (preuve exacte, refus de chaque cas, jamais de preuve à moitié écrite, immuabilité, clés uniques, suppression de compte, aucune IP, administration) et mutations détectées (version applicable non vérifiée, empreinte non vérifiée, preuve hors de la transaction du compte, case précochée, formulaire ouvert sans CGU). Les tests d'inscription existants publient désormais une CGU de test et envoient les champs d'acceptation.

Non fait ici : case facultative d'actualités et d'offres commerciales (aucune fonction d'envoi n'existe encore), acceptation des CGV et du DPA (le service accepte déjà un client contractant, aucun parcours de souscription n'existe), nouvelle acceptation à la connexion (lot suivant).

## Ce qui reste à faire (cahier des charges 07)

| Lot | Contenu | Scénarios |
|---|---|---|
| ~~Acceptation à l'inscription~~ | Fait (lot H5), voir ci-dessus | LEG-01 à 04, 10 |
| Versions suivantes | Nouvelle version obligatoire contrôlée à la connexion et sur les requêtes métier (sessions déjà actives comprises), parcours de sortie toujours accessibles, notification avant la date d'effet ; verrou des voies d'écriture (admin, API, jobs, bulk : déjà couvert pour le modèle) | LEG-05 à 09 |
| Cookies | Inventaire des traceurs, consentement séparé par finalité seulement s'il existe des traceurs non exemptés | CK-01, CK-02 |
| Lecture seule | Fait au lot H3 ; compléter : appels API directs, import, validation, autre espace client | ACL-01 à 04 |
| Thème | Clair / Sombre / Système, `data-theme`, persistance, sans clignotement, compatible CSP | UI-01 à 03 |
| Réseaux sociaux | Cinq liens (ajouter YouTube), hôtes exacts autorisés, variables dans `deploy/` | SOC-01 |
| Dérive de migration | Comparer base et branche, `showmigrations auth`, ticket indépendant (XXL-TECH-001) si l'écart `auth.User` est identique | MIG-01 |

Restent aussi à renseigner par l'exploitant : identité complète (raison sociale, SIREN, RCS, capital, siège, directeur de publication), médiateur, tarifs, hébergeur.
