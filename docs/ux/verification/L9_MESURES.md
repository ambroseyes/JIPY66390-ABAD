# Lot L9 — mesures d'accessibilité, de clavier et de performance

Date : 2026-12-07. Données : base de démonstration fictive (agence « Cabinet Démo Immobilier »), compte gérant. Aucune donnée réelle.
Outils : `docs/ux/verification/navigateurs/` (Playwright 1.62.1, axe-core 4.x) ; `docs/ux/verification/mesure_mobile.py` (défilement horizontal et cibles de moins de 44 px).

## Ce qui a été mesuré

| Mesure | Navigateur | Résultat |
|---|---|---|
| axe-core, règles WCAG 2.0/2.1/2.2 niveaux A et AA + bonnes pratiques, 74 motifs de page, thèmes clair et sombre | Chromium 151 | **0 violation** après correction (3 trouvées, voir ci-dessous) |
| Idem | WebKit 26.5 | **0 violation** (un faux positif transitoire de contraste, disparu avec 500 ms d'attente : la transition de couleur du bouton était en cours) |
| Défilement horizontal à 320 et 768 px, 74 pages | Chromium, WebKit | 0 |
| Défilement horizontal et cibles < 44 px à 320 / 375 / 768 px, 125 motifs de page | Chromium | 0 / 0 |
| Clavier : 12 pages, Tab de bout en bout | Chromium | lien d'évitement en premier partout, le focus fait le tour sans piège, **0 arrêt sans indicateur de focus visible** |
| Performance avant/après (voir tableau) | Chromium | voir ci-dessous |

## Défauts trouvés et corrigés pendant ce lot

1. **Clavier** : le premier Tab sautait le lien d'évitement, la marque et les premiers liens du menu. Cause : `scrollIntoView` sur le lien courant du menu fait partir la navigation clavier du navigateur après ce lien. Corrigé en réglant le défilement de la barre elle-même (test : `PremierTabTests`).
2. **axe `label-content-name-mismatch` (WCAG 2.5.3), 148 pages** : l'avatar affichait « CM » mais son nom accessible était « Mon compte (…) ». Les initiales sont désormais du décor (CSS), le nom accessible reste l'étiquette.
3. **axe `region` (296 nœuds) et `landmark-unique` (28 pages)** : le menu latéral n'était pas un repère, et la recherche globale et la recherche de liste portaient le même nom. Le menu est un `aside` nommé, chaque recherche a un nom propre.
4. **CLS de la page de connexion (0,055 mesuré sur 1 chargement sur 3)** : le bouton « Afficher le mot de passe » apparaissait après le chargement et poussait le formulaire de 48 px. Sa place est maintenant réservée (CLS 0,008).

## Performance, avant (commit précédant le lot L0) et après (cette branche)

Même machine, même base, Chromium sans limitation de réseau ni de processeur, médiane de 7 chargements à froid (contexte neuf, aucun cache). **Ce sont des mesures locales : elles ne disent rien du terrain.**

| Page | Requêtes | FCP/LCP (ms) | CLS | Temps de blocage | Éléments DOM |
|---|---|---|---|---|---|
| Connexion | 8 → 7 | 76 → 60 | 0,004 → 0,008 | 0 → 0 | 38 → 63 |
| Accueil | 4 → 8 | 40 → 52 | 0 → 0 | 0 → 0 | 151 → 229 |
| Liste des locataires | 4 → 8 | 20 → 24 | 0 → 0 | 0 → 0 | 113 → 196 |
| Formulaire locataire | 4 → 8 | 16 → 24 | 0 → 0 | 0 → 0 | 81 → 164 |
| Liste des baux | 4 → 8 | 20 → 28 | 0 → 0 | 0 → 0 | 128 → 211 |

Poids de l'accueil, sans compression (serveur de développement) : **32,8 Ko → 115,2 Ko** (feuille de style 20 → 40 Ko ; police Inter auto-hébergée 48 Ko, absente avant ; scripts 3,4 → 12,4 Ko). En production la compression réduit surtout la feuille de style et les scripts ; la police est déjà compressée (woff2).
Lecture honnête : la refonte coûte quelques millisecondes et environ 80 Ko de plus au premier chargement (cache ensuite). La police est la plus grande part.

## Ce qui n'a PAS été mesuré

- **Firefox** : ne démarre pas dans cet environnement (le navigateur reste bloqué au lancement, erreur de compositeur graphique du bac à sable). Non testé.
- **Lecteur d'écran** (VoiceOver, NVDA) : non testé. axe ne détecte qu'une partie des défauts ; une revue manuelle avec lecteur d'écran reste à faire.
- **Clavier sous WebKit** : non concluant (Safari et Playwright WebKit ne passent par défaut qu'aux contrôles de formulaire avec Tab).
- **Zoom 200 %** : couvert par le test à 320 px (équivalent à 640 px à 200 %), pas mesuré séparément ; texte agrandi seul non testé.
- **Terrain** (réseau mobile, appareils réels), **mouvements réduits** et **contraste forcé** (Windows) : non mesurés.
- Pages hors des 74 motifs atteints en suivant les liens depuis l'accueil (états d'erreur rares, pages nécessitant des données absentes de la démonstration).
- Rôles autres que gérant (collaborateur, lecture seule) : même gabarits, mais non rejoués dans axe.
