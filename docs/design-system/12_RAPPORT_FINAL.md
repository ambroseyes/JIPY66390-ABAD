# Rapport final — intégration de la collection Façades 2.0

Date : 2026-12-21. Branche locale `fix/login-button-and-lint`. Rien n'est poussé ni déployé.
Suite complète sur l'état fusionné : 3057 tests, 0 échec, 19 ignorés.

## Décision : GO CONDITIONNEL
L'intégration est opérationnelle et testée au niveau du code et des gabarits. Aucun rendu n'a été vu dans un navigateur : Playwright n'est pas installé dans ce dépôt.

| Contrôle | Résultat | Preuve |
|---|---|---|
| Inventaire des écrans | Fait | `01_AUDIT_ICONOGRAPHIQUE.md`, `02_INVENTAIRE_EXISTANT.md`, `03_MATRICE_CORRESPONDANCE.md` |
| Intégration des icônes | Fait pour le menu, la barre haute, le tableau de bord, les listes, les états vides, travaux, finance, conformité, documents | `tests/test_xxl_icons.py`, `tests/test_coque_v2.py`, suite complète |
| Cohérence artistique | NON ÉVALUÉ | aucun rendu visuel ; 6 icônes ajoutées vues en aperçu 240 px seulement |
| Respect de la charte | Fait par calcul | `docs/charte_couleurs_contrastes.md`, `tests/test_charte_contrastes.py` |
| Mode sombre | Partiel | jetons testés ; rendu non vu |
| Responsive | NON ÉVALUÉ | aucune capture |
| Accessibilité | Partiel | noms accessibles, cibles 44 px, `prefers-reduced-motion` testés ; clavier et lecteur d'écran non vérifiés |
| Performance | Partiel | sprite local, aucune dépendance ajoutée ; Font Awesome (2,7 Mo) n'est plus chargé mais reste dans le dépôt |
| Non-régression | Fait | suite complète 3057 OK |
| Documentation | Partielle | 00 à 07 et 12 présents ; 08 à 11 non écrits |

## Reste à faire
- Captures avant/après à 8 résolutions (Playwright à installer, accord requis).
- Écrans des biens, types de bail et lieux : seul le gabarit générique `referentiel_liste` est traité.
- Formulaires : aucune icône fonctionnelle posée (tests de balisage à adapter).
- Quatre correspondances approximatives à valider : `reglages` (types de bail), `historique` (maintenance), `automatisation` (tâches), `valider` (qualité des données).
- Retrait de Font Awesome et Bootstrap : à décider après démonstration qu'aucun écran ne les charge.
- Retirer le `!important` de `tableau.css` en passant aux classes `.carte--interactive`.

## Retour arrière
Chaque lot est un commit de fusion distinct sur la branche locale : `git revert -m 1 <fusion>`. Aucune migration de base n'a été ajoutée par ce travail d'interface.
