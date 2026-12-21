# Intégration des icônes « Façades 2.0 » — phase 1 : audit

Branche `ui/audit-icones`. Lecture seule sur le code ; seuls ces fichiers sont écrits. Date de l'audit : 2026-12-21.

| Fichier | Contenu |
|---|---|
| `01_AUDIT_ICONOGRAPHIQUE.md` | Constats, bibliothèques réellement utilisées, écrans à traiter par priorité, ce qui n'a pas pu être déterminé |
| `02_INVENTAIRE_EXISTANT.md` | Tous les emplacements d'icônes, comptages, commandes de vérification |
| `03_MATRICE_CORRESPONDANCE.md` | Module / écran / icône actuelle / nouvelle icône / variante / taille / statut, puis besoins sans icône |

Kit source : `catalogue.json` du kit Façades (56 identifiants, variantes `clair`, `sombre`, `mono`, sprite `sprite.svg`, gabarit `xxl_icon.html`).

Conventions : « fichier:ligne » est relatif à la racine du dépôt (worktree `audit-icones`). Les comptages sont reproductibles par les commandes de `02_INVENTAIRE_EXISTANT.md`. Exclus de tous les comptages : `XXL-LOCKIMMO_UI_Premium_V2/`, `docs/`, `tests/`, `.git/`.
