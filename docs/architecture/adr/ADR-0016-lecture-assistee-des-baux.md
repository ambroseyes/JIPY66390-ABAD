# ADR-0016 — Lecture assistée d'un bail déposé (INV-05)

**Statut :** ACCEPTÉ pour le pilote · **Date :** 2026-12-21 · **Complète :** ADR-0011 (OCR différé), ADR-0012 (passerelle IA différée)

## Contexte
ADR-0011 différait l'OCR faute de besoin confirmé. Le lot pilote L1 exige le dépôt privé d'un bail (PDF ou scan) avec valeurs proposées, page et extrait source, champs incertains, correction et confirmation explicite.

## Décision
- Traitement **local uniquement** : aucun service externe, aucune donnée personnelle ne quitte l'application.
- PDF numérique : lecture de la **couche texte** par la bibliothèque standard (flux Flate/ASCII85). Aucune dépendance ajoutée.
- Image (PNG/JPEG) : OCR par Tesseract **seulement s'il est installé** (`pytesseract` + programme `tesseract`). Sinon statut « lecture indisponible » et saisie manuelle assistée.
- Cinq champs : début, fin, loyer, charges, dépôt de garantie. Plusieurs valeurs distinctes ou recoupement suspect : « incertain ». Aucune valeur : « à saisir ».
- Le bail n'est écrit que par la **confirmation** d'une personne autorisée ; l'ancienne valeur, l'auteur et la date sont conservés.

## Limites honnêtes
- Aucun moteur d'OCR n'est installé dans l'environnement de développement : le chemin Tesseract est testé par contrat avec un moteur simulé, **non vérifié sur un vrai scan**.
- Un PDF scanné sans couche texte nécessiterait en plus un outil de rasterisation (non installé) : il est traité comme « moteur absent ».
- « Page » = rang du flux de contenu portant du texte dans le fichier (approximation pour un PDF généré page par page).
- Les motifs sont français et prudents ; un bail aux formulations inhabituelles donnera « à saisir », jamais une valeur inventée.
- Traçabilité : portée par le champ confirmé (qui, quand, valeur précédente) ; une action d'audit dédiée exigerait une migration de l'application `audit` (dette D-L1-03).

## Déclencheur de réévaluation
Moteur d'OCR installé et jeu de vrais scans fictifs disponible : qualifier la précision, puis envisager la rasterisation des PDF scannés.
