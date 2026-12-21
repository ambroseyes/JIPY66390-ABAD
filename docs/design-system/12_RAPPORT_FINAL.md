# Rapport final — intégration de la collection Façades 2.0

Date : 2026-12-21. Branche locale `fix/login-button-and-lint`. Rien n'est poussé ni déployé.
Suite complète : 3061 tests, 0 échec, 19 ignorés (avant les corrections visuelles du 21 décembre, revérifiées par 167 tests ciblés puis par une suite complète finale, voir ci-dessous).

## Décision : GO CONDITIONNEL
L'intégration est opérationnelle et testée au niveau du code et des gabarits. Un rendu a été vu avec Playwright et Chromium sur 10 captures seulement (voir `10_TESTS_VISUELS.md`) ; 70 captures n'ont pas été ouvertes.

| Contrôle | Résultat | Preuve |
|---|---|---|
| Inventaire des écrans | Fait | `01_AUDIT_ICONOGRAPHIQUE.md`, `02_INVENTAIRE_EXISTANT.md`, `03_MATRICE_CORRESPONDANCE.md` |
| Intégration des icônes | Fait pour le menu, la barre haute, le tableau de bord, les listes, les états vides, travaux, finance, conformité, documents | `tests/test_xxl_icons.py`, `tests/test_coque_v2.py`, suite complète |
| Cohérence artistique | Partiel | connexion et tableau de bord regardés ; autres écrans non regardés |
| Respect de la charte | Fait par calcul | `docs/charte_couleurs_contrastes.md`, `tests/test_charte_contrastes.py` |
| Mode sombre | Partiel | jetons testés ; rendu non vu |
| Responsive | Partiel | 8 résolutions pour connexion et tableau de bord ; débordement à 320 px corrigé sur le tableau de bord, non contrôlé ailleurs |
| Accessibilité | Partiel | noms accessibles, cibles 44 px, `prefers-reduced-motion` testés ; clavier et lecteur d'écran non vérifiés |
| Performance | Partiel | sprite local, aucune dépendance ajoutée ; Font Awesome (2,7 Mo) n'est plus chargé mais reste dans le dépôt |
| Non-régression | Fait | suite complète 3057 OK |
| Documentation | Partielle | 00 à 07 et 12 présents ; 08 à 11 non écrits |

## Reste à faire
- Ouvrir et juger les 70 captures restantes ; contrôler le débordement à 320 px sur les autres écrans.
- Décision métier : 30 ou 45 jours d'essai affichés sur la connexion.
- Courriel `accounts/templates/email-login/send-login.html` : il charge encore Font Awesome (voir 11).
- Icônes de champ (`icone_champ`) : disponibles mais posées nulle part ; icône « alerte » à ajouter au catalogue pour le résumé d'erreurs.
- Quatre correspondances approximatives à valider : `reglages` (types de bail), `historique` (maintenance), `automatisation` (tâches), `valider` (qualité des données).
- Retrait de Font Awesome et Bootstrap : à décider après démonstration qu'aucun écran ne les charge.
- Retirer le `!important` de `tableau.css` en passant aux classes `.carte--interactive`.

## Retour arrière
Chaque lot est un commit de fusion distinct sur la branche locale : `git revert -m 1 <fusion>`. Aucune migration de base n'a été ajoutée par ce travail d'interface.
