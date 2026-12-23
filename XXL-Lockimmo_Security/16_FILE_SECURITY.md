# 16 — Sécurité des fichiers et documents (SEC-12)

Périmètre : envoi, stockage, lecture et téléchargement de fichiers. Base : `securite/secure-by-design` (45b1c07). Les audits de SEC-11 (octets magiques) restent valables et sont conservés. Matrice : `matrices/files_vulnerabilities.csv`.

**Point de vigilance.** Aucun moteur antivirus n'est installé ni livré : **aucune analyse antivirale n'existe** (FILE-11, BLOCKED). Les contrôles de contenu décrits ci-dessous ne sont pas un antivirus.

## 1. Cartographie des chemins de fichiers

| Usage | Envoi (vue / service) | Stockage | Lecture (URL) | Qui peut lire |
|---|---|---|---|---|
| Documents GED (RIB, identité, factures, quittances : documents rangés par l'utilisateur) | `md_GED.views._formulaire_document` | `PRIVATE_MEDIA_ROOT/moduleGED/<compte>/<uuid>.<ext>` ou compartiment S3 privé | `docsGD/<id>/telecharger/` | Membre de l'agence avec `donnees.lire`, fichier « validé » |
| Pièces d'échéance de conformité | `md_conformite.views.detail_echeance_conformite` (même modèle `FICHE_DOCUMENT`) | idem | idem (téléchargement GED) | idem |
| Documents du portail locataire/propriétaire | aucun envoi (documents choisis dans la GED) | idem | `portail/<jeton>/document/<id>` | Porteur d'un jeton valide, relu à chaque téléchargement ; fichier « validé » |
| Dépôt de bail (OCR) | `md_locative.ocr.deposer` | privé `moduleGED/...` | `telecharger_depot_bail` | Agence + `donnees.lire`, « validé » |
| Photos d'état des lieux | `md_etat_lieu.service.ajouter_photo` | privé `etats_des_lieux/<agence>/<uuid>` | `photo_etat_lieux` | Agence + `donnees.lire`, « validé » |
| Logo extranet | `md_extranet.forms` (ImageField) | `MEDIA_ROOT/extranet/` (public par nature) | `/media/extranet/<nom>` en DEBUG seulement (route restreinte) ; en production l'application ne sert rien | Public (logo de présentation) ; le gabarit ne l'affiche pas aujourd'hui |
| Photos/types d'incident, dossier travaux (`md_travaux`) | **aucun** formulaire ni vue | `MEDIA_ROOT/sinistre/…`, `type-incident/…`, `dossier-travaux/` | aucune | personne (non servi) — FILE-13 |
| RIB / pièces d'identité | aucun champ dédié (seulement la GED) | — | — | NOT APPLICABLE |
| Exports (CSV d'état des lieux, XLSX de relevé, PDF dossier de preuve) | générés à la demande, rien n'est stocké | — | vues d'export, `Content-Disposition: attachment` | rôles de leurs modules (autorisation par objet : autre agent) |
| Archives | sauvegardes chiffrées (`scripts/`, hors application) | hors application | aucune | exploitation |

Vérifications faites : `MEDIA_URL=/media/` mais `static()` ne servait que sous DEBUG ; Caddy (local et démo) ne définit aucune route `/media` et transmet tout à l'application ; `StockagePrive.url` et `StockagePriveS3.url` lèvent `ValueError` : aucune URL permanente d'un document privé n'existe. Aucun stockage objet n'expose d'URL signée, donc rien à raccourcir (FILE-15, NOT APPLICABLE). Aucun code serveur n'ouvre ni n'exécute un fichier envoyé (le seul lecteur de contenu est la lecture de la couche texte d'un PDF, bornée, en bibliothèque standard).

## 2. Fiches

Preuves initiales assainies : réponses de tests exécutés (aucun nom, secret ni contenu réel).

### FILE-01 — Téléchargements sans type forcé ni en-têtes durcis
- Composant : GED, dépôts de baux, photos EDL, portail. Fichiers : `md_GED/views.py`, `md_locative/views_ocr.py`, `views_portail.py`, `md_etat_lieu/views.py`. Criticité : moyenne.
- Preuve initiale (RED) : un document stocké `piege.html` était servi avec `Content-Type: text/html` ; aucun `Cache-Control` ni CSP sur la réponse (`'text/html' != 'application/octet-stream'`, `KeyError: 'cache-control'`).
- Impact : un fichier ancien ou importé avec extension active pouvait s'afficher dans le domaine de l'application ; mise en cache de documents privés.
- Cause racine : `FileResponse` devine le type depuis le nom.
- Correction : `core/fichiers.py::reponse_telechargement` : type par liste d'autorisation selon l'extension STOCKÉE (sinon `application/octet-stream`), `attachment`, `nosniff`, `Cache-Control: private, no-store`, `CSP: default-src 'none'; sandbox`.
- Test : `tests/test_securite_telechargements.py::EnTetesTests`. RED puis GREEN (7 tests). Statut : **FIXED AND VERIFIED**.
- Risque résiduel : le nom proposé au navigateur vient du nom saisi (slugifié).

### FILE-02 — Droit de lecture non contrôlé sur GED et photos EDL
- Preuve initiale (RED) : un membre dont le rôle d'agence n'a pas `donnees.lire` recevait 200 (`200 != 403`) sur `telecharger_docGD` et `photo_etat_lieux` ; le dépôt de bail le contrôlait déjà.
- Correction : `core/fichiers.lecture_permise` (membre d'agence : `peut(DONNEES_LIRE)` ; compte sans agence : ses seules fiches, comportement du périmètre existant) + `refuser_lecture` (403 et trace d'audit `refus_acces`, résultat « refus », motif, sans nom ni contenu).
- Tests : `AutorisationTests` (visiteur → 302, autre agence → 404, lecture seule → 200, rôle sans lecture → 403, trace d'audit). Statut : **FIXED AND VERIFIED**.
- Résiduel/DÉCISION : un compte sans aucune agence garde l'accès à ses propres fichiers.

### FILE-03 — `/media/` servait tout `MEDIA_ROOT` à tout visiteur (DEBUG)
- Preuve initiale (RED) : un visiteur obtenait 200 sur `/media/secret.txt`, `/media/sinistre/…/photo.png`, un `.html` et un `.svg` placés sous `MEDIA_ROOT`.
- Correction : `core/media_publics.py` remplace `static()` : seulement `extranet/` + extensions d'image (png, jpg, jpeg, gif, webp), type forcé, `nosniff`, CSP sandbox, refus de tout parcours (`..`, `%2e%2e`, `%2f`).
- Test : `tests/test_securite_media_publics.py` (4 tests, RED 8 échecs, puis GREEN). Statut : **FIXED AND VERIFIED**.
- Résiduel : en production l'application ne sert aucun média ; le service des logos dépend d'un front non versionné (À VÉRIFIER, DÉCISION).

### FILE-04 — Images : bombes et fausses images
- Preuve initiale (RED) : un PNG « signature + 16 octets de bourrage » était accepté ; un PNG dont l'en-tête déclare 30 000 × 30 000 pixels l'était aussi.
- Correction : `controle_contenu._image_raisonnable` : Pillow ouvre l'en-tête (aucun pixel décodé), taille ≤ 40 millions de pixels ; `Image.MAX_IMAGE_PIXELS` aligné. Fichier existant `tests/test_ged.py` : sa fausse photo PNG a été remplacée par une vraie image (l'ancienne ne prouvait qu'une signature).
- Test : `tests/test_securite_envois.py::ImagesTests`. **FIXED AND VERIFIED**.

### FILE-05 — Archives OOXML/ODF
- Preuve initiale (RED) : taille décompressée illimitée, entrées chiffrées et `vbaProject.bin` / `Scripts/` acceptés.
- Correction : somme des tailles déclarées ≤ 100 Mo, taux de compression ≤ 200 au-delà d'1 Mo, entrée chiffrée refusée, macros (`vbaProject.bin`, `vbaData.xml`, `activeX/`, `macrosheets/`, `Basic/`, `Scripts/`, `Macros/`) refusées. Aucune décompression n'est faite par le serveur (Zip Slip : aucune extraction ; les noms `..` et absolus étaient déjà refusés).
- Test : `ArchivesTests`. **FIXED AND VERIFIED**. Résiduel : les tailles sont celles déclarées par l'archive.

### FILE-06 — Contenu actif des PDF · FILE-07 — Macros des anciens formats
- **Correction après relecture** : la première version cherchait `/js` et `/aa` dans les octets bruts, flux compressés compris : des PDF binaires pseudo-aléatoires de 1, 5 et 9 Mo étaient refusés (RED mesuré : 20 des 24 PDF générés refusés, 8 graines × 3 tailles). Les marqueurs ne sont désormais cherchés que HORS des segments `>> stream … endstream` ; `/OpenAction` s'ajoute aux marqueurs. GREEN : les 24 PDF binaires sont acceptés, les PDF actifs (`/JavaScript`, `/JS`, `/Launch`, `/EmbeddedFile`, `/RichMedia`, `/AA`, `/OpenAction`, `/Encrypt`) hors flux restent refusés, avant ou après un flux. Limites : un marqueur dans un flux d'objets compressé (`/ObjStm`) n'est pas vu ; un faux `>> stream` placé exprès avant un vrai dictionnaire peut en masquer un.
- Preuve initiale (RED) : un PDF contenant `/JavaScript`, `/JS`, `/Launch`, `/EmbeddedFile`, `/RichMedia`, `/AA` ou `/Encrypt` était accepté ; un `.doc` contenant `_VBA_PROJECT_CUR` aussi.
- Correction : recherche de marqueurs sur tout le fichier (≤ 32 Mo), noms PDF échappés (`/J#61vaScript`) normalisés avant recherche ; PDF chiffré refusé (non analysable) ; chaînes de macros OLE refusées.
- Tests : `ContenusActifsTests`. Statut : **PARTIALLY FIXED** : une recherche par marqueurs ne voit pas un marqueur caché dans un flux d'objets compressé ni un `.doc` chiffré ; une vraie neutralisation exigerait un moteur dédié.

### FILE-08 — Noms de fichiers
- Preuve initiale (RED) : `bail\x00.pdf`, `bail\x07.pdf`, `dir\bail.pdf`, nom avec retour à la ligne acceptés par le validateur. Django retire déjà les répertoires (`/`).
- Correction : `controler_nom` (caractères de contrôle, NUL, barre oblique inverse) sur les cinq points d'envoi. Noms Windows réservés, Path Traversal : sans objet, le chemin disque est `uuid` + extension de la liste d'autorisation.
- Test : `NomsTests`, `AutresPointsDEnvoiTests`. **FIXED AND VERIFIED**.

### FILE-09 — Quotas contournés
- Preuve initiale (RED) : avec un quota `documents=1`, une seconde pièce de conformité était acceptée (302) ; avec `stockage_mo=0`, dépôts de baux et photos EDL étaient acceptés ; le compteur de stockage ignorait ces fichiers (0 au lieu de 1).
- Correction : `verifier_depot` sur les pièces de conformité ; `verifier_stockage` (nouveau, `abonnements/services.py`) sur dépôts et photos ; compteur `stockage_mo` étendu.
- Test : `tests/test_securite_quotas_fichiers.py`. **FIXED AND VERIFIED**. Résiduel : le compteur relit les fichiers (coût linéaire, existant).

### FILE-10 — Quarantaine
- Constat : aucun statut ; tout fichier enregistré était téléchargeable.
- Conception : `statut_controle` (`en_attente` / `valide` / `refuse`) sur `FICHE_DOCUMENT`, `DepotBail`, `PhotoEtatDesLieux` (mixin abstrait `core.models.FichierControle`). Migrations additives et réversibles (`md_GED 0008`, `md_etat_lieu 0004`, `md_locative 0019` ; `sqlmigrate --backwards` vérifié) ; lignes existantes « validées ». Le contrôle de contenu précède tout enregistrement sur tous les chemins ; « en attente » apparaît quand un moteur configuré ne répond pas (fail secure) ; « refusé » après nouvelle analyse infectée. Téléchargement d'un fichier non validé : 403 + audit (`fichier_non_valide`) ; la liste GED n'offre plus de lien.
- Commande : `manage.py analyser_fichiers_en_attente` (rien sans moteur ; affiche des nombres, jamais de nom).
- Tests : `tests/test_securite_quarantaine.py`. **FIXED AND VERIFIED**.
- DÉCISION HUMAINE : défaut « validé » (et non « en attente ») pour ne pas bloquer tout chemin qui crée une ligne sans passer par ces contrôles ; un défaut « en attente » est plus strict mais impose de revoir chaque fabrique et chaque import.

### FILE-11 — Antivirus
- Constat : `which clamscan clamd clamdscan freshclam` → introuvables. Rien n'est analysé.
- Livré : `core/antivirus.py` : interface `analyser(flux) → Verdict`, moteurs `clamd` (INSTREAM, TCP ou socket Unix) et `clamscan` (sous-processus), `ANTIVIRUS_BACKEND` vide par défaut, `ANTIVIRUS_FAIL_SECURE` vrai par défaut (moteur muet ou réponse inconnue : INDISPONIBLE, jamais PROPRE). Variables : `DJANGO_ANTIVIRUS`, `DJANGO_ANTIVIRUS_FAIL_SECURE`, `DJANGO_CLAMD_HOST`/`PORT`/`SOCKET`.
- Tests : faux serveur clamd local et faux sous-processus : prouvent le contrat et le refus par défaut, **pas la détection d'un virus réel**. Statut : **BLOCKED**. Décision : installer ClamAV (ou équivalent) sur l'hôte de production, puis valider avec le fichier de test EICAR.

### FILE-12 — Taille du corps
- Preuve initiale (RED) : un corps `multipart` annonçant 50 Mo était traité (302) ; aucun `request_body` dans les Caddyfile.
- Correction : `core/limite_corps.py` (413 au-delà de taille maximale + 2 Mo, 400 si la longueur est absente ou illisible, avant lecture) ; `request_body { max_size 12MB }` dans `deploy/local/Caddyfile` et `deploy/demo/Caddyfile`.
- Tests : `tests/test_securite_taille_corps.py`. Application : **FIXED AND VERIFIED** ; Caddy : **FIXED — TEST PENDING** (aucun binaire Caddy ici ; la syntaxe n'a pas été exécutée).

### FILE-13 — `md_travaux` : ImageField sous `MEDIA_ROOT`
- Constat : trois champs d'image, jamais écrits ni lus par une vue ; stockage public par défaut. Plus servis par la route restreinte. **NOT VERIFIED** (usage via l'admin non examiné). DÉCISION : stockage privé et vue contrôlée, ou suppression.

### FILE-14 — Journalisation
- Existant : `TELECHARGEMENT_DOCUMENT` (succès) sur les quatre téléchargements. Ajouté : refus de lecture et refus « fichier non validé » (`REFUS_ACCES`, résultat « refus », motif et route, jamais le contenu ni le nom). Absent : un événement dédié au dépôt, car une nouvelle valeur d'`Action` impose une migration de l'audit (hors périmètre). **PARTIALLY FIXED**.

## 3. Fichiers modifiés (partagés : changement minimal)
`src/settings.py` (6 réglages antivirus, 1 middleware) ; `src/urls.py` (route média) ; `core/models.py` (mixin abstrait) ; `abonnements/services.py` (`verifier_stockage`) ; `md_GED/apps.py` (compteur) ; `deploy/*/Caddyfile`. `docs/conception_v2/CHIFFRES_MESURES.md` régénéré (un modèle abstrait, 3 migrations, fichiers de test en plus).

## 4. Non prouvé
Antivirus réel ; syntaxe Caddy exécutée ; comportement sur S3 des nouveaux contrôles (le code lit via l'interface de stockage, aucun test S3) ; PostgreSQL pour les trois migrations (testé sur SQLite) ; usage de `md_travaux` par l'admin.

## 5. Refus qui peuvent gêner des usages légitimes (décision à soumettre à l'utilisateur)
Message d'erreur désormais explicite sur la cause, sans détail exploitable (le nom du marqueur n'est jamais cité). Aucun refus n'a été assoupli : rien ne le justifie par un test.

| Refus | Usage légitime touché | Message affiché | Politique proposée |
|---|---|---|---|
| PDF chiffré (`/Encrypt`) | PDF protégé par mot de passe envoyé par un tiers | « protégé par un mot de passe ou chiffré : retirez la protection » | Garder le refus (non analysable) ; l'utilisateur retire la protection avant l'envoi |
| `/EmbeddedFile` | Factur-X, PDF/A-3 (XML de facture embarqué) | « contenu actif (script, lancement automatique ou pièce intégrée) » | Si les factures électroniques sont attendues : n'autoriser `/EmbeddedFile` que pour un PDF sans JavaScript, sans `/Launch` ni `/OpenAction`, avec pièce embarquée `text/xml` ; test à écrire avec un Factur-X fictif avant d'ouvrir |
| Image > 40 millions de pixels | Photos de très haute définition, scans à plus de 600 ppp | « dépasse 40 mégapixels : réduisez sa définition » | Relever `PIXELS_MAX` (par exemple 80 Mpx) si le besoin est constaté ; la bombe reste bornée par Pillow au-delà |
| ActiveX / feuilles de macros / `vbaProject` | Classeurs `.xlsx` hérités d'un `.xlsm` renommé | « contient des macros : enregistrez-le sans macros » | Garder le refus |
| Archive > 100 Mo décompressée ou taux > 200 | Gros classeurs très répétitifs | « chiffré ou trop volumineux une fois décompressé » | Ajuster `ZIP_DECOMPRESSE_MAX` si besoin |

## 6. Limites connues et points de coordination
- **Collision de migration** : `md_locative/0019_controle_du_fichier` porte le même numéro qu'une migration de la branche finance. Je ne renumérote pas : la résolution se fait à la fusion (migration de fusion ou renumérotation par le coordinateur).
- **Quotas** : `verifier_quota` lit le compteur puis la base écrit ensuite, sans verrou : deux envois simultanés peuvent chacun passer sous la limite et la dépasser ensemble de peu (course lecture-écriture, existante, non corrigée ici). Le compteur `stockage_mo` compte désormais aussi les dépôts de baux et les photos d'états des lieux : **à confirmer** — des agences proches de leur limite de stockage peuvent la dépasser plus tôt qu'avant.
- **Pillow** : plus aucun réglage global (`Image.MAX_IMAGE_PIXELS` n'est plus touché) ; la limite de 40 Mpx est un contrôle local de l'en-tête.
- **Antivirus** : chaque verdict « indisponible » est journalisé (`core.antivirus`, niveau WARNING : moteur et type d'erreur seulement). `analyser_fichiers_en_attente` compte à part les fichiers illisibles (« illisibles : N »).
