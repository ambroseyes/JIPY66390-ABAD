# Tableau des droits sur le code (STRAT-DEC-07, risque R-04)

**But.** Savoir, pour chaque partie du dépôt, **qui l'a écrite ou fournie** et **sur quelle base** vous pouvez l'utiliser, la
montrer et la vendre. Tant que ce tableau n'est pas rempli et signé, ne partagez pas le code, n'ouvrez pas de démonstration à
l'extérieur et ne signez aucun contrat qui promet « vous êtes propriétaire de la solution » (voir `docs/DECISION_LOG.md`, D7).

**Ce document n'est pas un avis juridique.** Il prépare la conversation avec un juriste si, et seulement si, une partie pose
problème (voir « Quand consulter un juriste »).

**Comment lire les colonnes.** Les colonnes « Constaté dans le dépôt » sont remplies d'après l'historique Git et les fichiers
(fait vérifiable). Les colonnes « À remplir par vous » sont des affirmations que seule la personne responsable peut faire : le
dépôt ne les prouve pas.

## 1. Le code de l'application

Historique Git : 123 commits, du 2022-10-15 au 2026-11-25, sous **trois identités Git** (23, 85 et 15 commits). Rien dans le
dépôt n'indique si ces trois identités sont la même personne.

| Partie du dépôt | Nature | Premier commit | Fichiers suivis | Auteur(s) (à remplir par vous) | Accord écrit (oui / non / sans objet) | Statut |
|---|---|---|---|---|---|---|
| `accounts/` | comptes, agences, rôles | 2022-10-15 | 115 | | | À remplir |
| `annonces/` | gabarits, styles, images du site | 2022-11-09 | 252 | | | À remplir |
| `md_cptable/` | comptabilité | 2022-10-15 | 37 | | | À remplir |
| `md_etat_lieu/` | états des lieux | 2022-10-15 | 8 | | | À remplir |
| `md_extranet/` | extranet propriétaires | 2022-10-15 | 20 | | | À remplir |
| `md_finance/` | prêts | 2022-10-15 | 23 | | | À remplir |
| `md_GED/` | documents | 2022-10-15 | 22 | | | À remplir |
| `md_locative/` | gestion locative | 2022-10-15 | 27 | | | À remplir |
| `md_reg/` | registre des mandats | 2022-10-15 | 231 | | | À remplir |
| `md_syndic/`, `md_transaction/` | modèles sans écran | 2022-10-15 / 2022-10-21 | 8 / 6 | | | À remplir |
| `md_travaux/` | travaux | 2022-10-21 | 22 | | | À remplir |
| `core/`, `audit/` | périmètre d'agence, audit, invitations | 2026-11-24 | 33 / 17 | | | À remplir |
| `src/`, `scripts/`, `deploy/`, `tests/`, `docs/` | configuration, outils, tests, documentation | 2026 pour l'essentiel | | | | À remplir |

**Ligne à remplir en priorité** : les parties datées de 2022 (tout sauf `core/`, `audit/`, `tests/` et `docs/`). Un code écrit
en 2022 par un prestataire, un associé ou un salarié n'est pas automatiquement à vous. Le code de 2026 a été produit dans le
cadre de ce projet : à rattacher à la personne ou à la société qui le détient (une seule ligne à remplir).

Pour chaque partie, écrivez une de ces trois réponses :
- **« Écrit par moi seul, hors de tout contrat de travail ou de prestation. »** Rien d'autre à faire.
- **« Écrit par moi dans le cadre d'un contrat (employeur, client, société). »** Il faut lire ce contrat : la clause sur la
  propriété intellectuelle dit qui détient le code.
- **« Écrit par une autre personne. »** Il faut un accord écrit de cette personne (modèle au point 5).

## 2. Les images, polices et fichiers visuels

Constaté : **109 images** (png, jpg, webp) et **350 fichiers svg** sont suivis. Les dossiers `md_reg/static/img` et
`annonces/static/img` contiennent chacun **198 fichiers visuels identiques en nombre**, et `accounts/static/images` en contient
57. Une image copiée depuis un site, un thème acheté ou une banque d'images **ne se réutilise pas librement**.

| Dossier | Contenu constaté | Source (à remplir) | Licence ou preuve d'achat (à remplir) |
|---|---|---|---|
| `md_reg/static/img` et `annonces/static/img` | 198 fichiers chacun (svg, png) | | |
| `accounts/static/images` | 57 fichiers | | |
| `static/webfonts` | 15 fichiers de police | | |
| `static/slick/fonts` | 4 fichiers de police | | |

**Test simple** : pour chaque dossier, si vous ne retrouvez ni l'auteur ni la page d'achat ou de téléchargement, notez
« source inconnue ». Remplacer ces fichiers par des images dont vous détenez les droits est souvent plus rapide que de
retrouver leur origine.

## 3. Les bibliothèques embarquées dans `static/`

D'après leurs noms de fichiers, ce sont des bibliothèques publiques courantes. **La licence habituelle est indiquée à titre de
repère ; elle doit être confirmée dans l'en-tête de chaque fichier**, car je n'ai pas relu ces en-têtes.

| Fichier | Bibliothèque | Licence habituelle | À confirmer |
|---|---|---|---|
| `static/css_root/bootstrap.min.css`, `static/js_root/bootstrap.min.js` | Bootstrap | MIT | en-tête du fichier |
| `static/js_root/jquery.min.js` | jQuery | MIT | en-tête du fichier |
| `static/js_root/htmx.min.js` | htmx | BSD à 2 clauses | en-tête du fichier |
| `static/css_root/all.min.css`, `fontawesome.css`, `static/webfonts/` | Font Awesome | polices SIL OFL, icônes CC BY 4.0 (mention d'attribution), code MIT | version gratuite ou payante ? |
| `static/slick/` | Slick | MIT | en-tête du fichier |

Font Awesome demande une **mention d'attribution** pour les icônes en version gratuite : vérifier qu'elle figure dans le fichier
CSS conservé (elle y est en général, en commentaire d'en-tête).

## 4. Les dépendances Python

Elles viennent de `requirements.txt`. Pour obtenir la liste exacte des licences, lancer dans l'environnement du projet :

```
pip install pip-licenses
pip-licenses --from=mixed --format=markdown --with-urls
```

Licences habituelles, **à confirmer par cette commande** : Django, sqlparse, asgiref, reportlab, gunicorn, whitenoise, et les
paquets `django-*` sont permissives (BSD ou MIT) ; `phonenumbers` est sous Apache 2 ; Pillow sous HPND ; **`psycopg` est sous
LGPL 3** : utilisable sans condition particulière tant qu'on ne le modifie pas, mais à signaler dans la liste des composants
tiers. Le paquet `xxl-webdesign-django` qui apparaît dans les commentaires de `requirements.txt` est **le nom du projet
lui-même**, pas une dépendance externe.

## 5. Modèle de courriel d'accord (à envoyer aux auteurs de la section 1)

> Objet : accord sur l'utilisation du code écrit pour [nom du projet]
>
> Bonjour [prénom],
>
> Tu as écrit [décris la partie : par exemple « les modules de comptabilité et de registre »] entre [date] et [date] pour
> [nom du projet]. Je prépare l'exploitation du projet et j'ai besoin de ton accord écrit.
>
> Peux-tu me répondre par courriel avec cette phrase : « Je confirme que [soit : j'ai écrit ce code à titre bénévole / dans le
> cadre de ma prestation du [date] / de mon contrat de travail], que tu peux l'utiliser, le modifier, le montrer et le
> commercialiser, et que je ne réclame aucun droit supplémentaire. » ?
>
> Si tu préfères signer un document, je te l'envoie. Merci.

Conservez les réponses dans un dossier **hors du dépôt**, avec la date. Une réponse par courriel est une preuve utile mais pas
toujours suffisante pour la cession de droits d'auteur sur un code écrit sous contrat de prestation : voir ci-dessous.

## 6. Quand consulter un juriste

- Un auteur **refuse**, **ne répond pas** ou **réclame** quelque chose.
- Le code a été écrit **sous un contrat de travail ou de prestation** et vous ne savez pas à qui il appartient.
- Vous voulez **vendre le code** ou lever des fonds : l'acquéreur ou l'investisseur demandera une cession écrite.
- Une image, une police ou un thème sont de **source inconnue** et vous voulez les garder.

Sinon, un tableau complet et des courriels d'accord suffisent pour commencer un pilote privé. Un pilote privé avec un client,
c'est déjà un partage : **ne commencez pas avant que la section 1 soit à « oui » ou « sans objet »**.

## 7. Ce qui lève le blocage

Le blocage de D7 pour les droits est levé quand **chaque ligne** de la section 1 est à « oui » ou « sans objet », **et** que les
sections 2 et 3 n'ont plus de ligne « source inconnue » non traitée. C'est vous qui le déclarez ; ce document ne le fait pas.
La rotation des secrets (`docs/ops/ROTATION_SECRETS.md`) et le choix de l'hébergement (D4) restent des conditions séparées.

---

## 8. Réponses du responsable du 26/11/2026, et constats du même jour

**Déclarations** (réponses en session, non étayées par une pièce à ce jour) :

| Question | Réponse déclarée | Effet sur le tableau |
|---|---|---|
| Les trois identités Git (`ambroseyes`, `Ambrose-Yves`, `Ambrose-Yves TOUKO`) sont-elles la même personne ? | **Oui, toutes moi** | Constat : aucune autre identité n'apparaît dans l'historique (119 + 34 + 15 commits, toutes branches). |
| Qui a écrit le code importé le 15/10/2022 (246 fichiers, 19 847 lignes) ? | **Moi seul, hors de tout contrat** | Section 1 : toutes les parties de 2022 passent à « écrit par moi seul, hors contrat » ; le code de 2026 aussi. **Statut proposé : « sans objet » (déclaré)**. |
| Accès en écriture de `komsihon` au dépôt | **Garder l'accès** | Rôle à noter ci-dessous ; cette personne devra recloner après la rotation (SEC-04) et, si elle contribue, signer l'accord du § 5 **avant** sa première contribution. |
| Origine des images | **Mélange** (créées pour le projet, achetées, inconnues) | Tri fichier par fichier : `docs/ops/INVENTAIRE_VISUELS.csv`. |

**Point à réconcilier avant de déclarer la section 1 levée.** Le dossier stratégique (`RIGHTS_CLARIFICATION_DOSSIER.md`, dépôt
documentaire, hors Git) relève une lettre du 12/04/2025 d'une société tierce indiquant que le projet « a été entièrement réglé selon
notre accord initial » et demandant l'accès au code. La réponse « hors de tout contrat » et cette lettre ne disent pas la même chose.
Il est possible que la lettre ne concerne que les dépôts Vue et FastAPI, ou une prestation postérieure à 2022 : c'est à établir par
une pièce, ou par le juriste. **Tant que ce point n'est pas réglé, la section 1 reste « déclarée », pas « levée »** ; c'est vous qui
la déclarerez levée (§ 7).

**Constats sur les bibliothèques (§ 3), en-têtes lus le 26/11/2026 :**

| Fichier | Constat |
|---|---|
| `bootstrap.min.css`, `bootstrap.min.js` | Bootstrap **4.4.1**, MIT, en-tête présent |
| `jquery.min.js` | jQuery **3.4.1**, licence jQuery (MIT), en-tête présent |
| `htmx.min.js` | htmx **1.8.0**, **aucun en-tête de licence** dans le fichier minifié : ajouter la mention BSD-2 dans la liste des composants tiers |
| `fontawesome.css` | Font Awesome **Free** 5.15.4, mention d'attribution présente |
| `all.min.css` | même bibliothèque, **sans** la mention d'attribution : si seul ce fichier est servi, l'attribution CC BY 4.0 des icônes manque |
| `slick/` | Slick **1.8.0** (Ken Wheeler), MIT |

Remarque : les versions de Bootstrap 4.4.1 et jQuery 3.4.1 sont anciennes (failles publiées corrigées dans les versions suivantes) :
c'est un sujet de sécurité, pas de droits, à suivre dans `docs/audit/03_SECURITY_AUDIT.md`.

**Constats sur les visuels (§ 2) :** les dossiers `md_reg/static/img` et `annonces/static/img` sont **identiques fichier pour fichier**
(même empreinte) : un seul tri suffit. Les noms (`image-28@2x.png`, `vector-132@2x.svg`, `wrapper-logo-text@2x.svg`) sont ceux d'un
**export de maquette** : l'origine réelle dépend de la maquette et de ce qu'on y a importé. Dix fichiers portent le nom d'icônes
**Akar Icons** (jeu publié sous MIT, à confirmer) ; un fichier porte un numéro de catalogue et la marque d'un détourage remove.bg
(probablement une banque d'icônes). Tri : 274 lignes dans `INVENTAIRE_VISUELS.csv`, dont 244 « à trier ».

**Pour lever le blocage (rappel du § 7, à cocher par vous) :**
- [ ] Lettre du 12/04/2025 réconciliée avec la réponse « hors contrat » (pièce ou avis du juriste)
- [ ] Rôle de `komsihon` noté ici : ……
- [ ] `INVENTAIRE_VISUELS.csv` : plus aucune ligne « inconnue » non traitée (remplacée ou retirée)
- [ ] Mention BSD-2 de htmx et attribution Font Awesome ajoutées à une liste des composants tiers
- [ ] Liste des licences Python produite (`pip-licenses`, § 4) : **non faite le 26/11/2026** (commande refusée par la politique d'outils de la session)
