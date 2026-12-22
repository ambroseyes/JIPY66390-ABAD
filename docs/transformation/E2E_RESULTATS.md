# Résultats E2E navigateur (exécution réelle)

- Date : 2026-12-22
- Navigateur : Chromium 161.0.8219.4, headless, via Playwright ; largeurs mesurées : 360, 390, 768, 1024, 1440 px
- Serveur : `runserver` Django (DEBUG) sur 127.0.0.1, port libre, SQLite temporaire supprimée à la fin
- Captures (non versionnées) : `/private/tmp/claude-502/s/623464540556/scratchpad/caps`

Rejouer : `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/e2e/lancer.py --rapport docs/transformation/E2E_RESULTATS.md`

## Parcours

- **inscription** : URL après envoi : http://127.0.0.1:61138/XXL-IMMO ; titre : 'Se connecter · XXL-immo' ; session ouverte : False
- **connexion** : URL après envoi : http://127.0.0.1:61138/XXL-IMMO/accueil ; session ouverte : True
- **déconnexion** : URL : http://127.0.0.1:61138/XXL-IMMO ; session ouverte : False
- **accès à une page protégée après déconnexion** : HTTP 200 ; URL finale http://127.0.0.1:61138/XXL-IMMO?next=/XXL-IMMO/accueil (redirigé vers la connexion avec ?next=)

## Pages publiques

| Page | URL | HTTP | Titre | h1 | 360 px | 390 px | 768 px | 1024 px | 1440 px |
|---|---|---|---|---|---|---|---|---|---|
| accueil (connexion) | `/` | 200 | 'Se connecter · XXL-immo' | 'Connectez-vous à votre espace' | OK | OK | OK | OK | OK |
| choix du type de compte | `/creation-comptes/` | 200 | 'Choisir un type de compte · XXL-immo' | 'Choisissez votre type de compte' | OK | OK | OK | OK | OK |
| inscription particulier | `/creer-comptes/particulier` | 200 | 'Créer un compte particulier · XXL-immo' | 'Créez votre compte particulier' | OK | OK | OK | OK | OK |
| conditions générales | `/conditions-generales/` | 200 | "Conditions générales d'utilisation · XXL-immo" | "Conditions générales d'utilisation" | OK | OK | OK | OK | OK |

## Pages d'un compte connecté

| Page | URL | HTTP | Titre | h1 | 360 px | 390 px | 768 px | 1024 px | 1440 px |
|---|---|---|---|---|---|---|---|---|---|
| tableau de bord | `/XXL-IMMO/accueil` | 200 | 'Accueil · XXL-immo' | 'Bonjour' | OK | OK | OK | OK | OK |
| mon compte | `/XXL-IMMO/mon-compte/` | 200 | 'Mon compte · XXL-immo' | 'Mon compte' | OK | OK | OK | OK | OK |
| organisation | `/compte/organisation/` | 200 | 'Organisation · XXL-immo' | 'Organisation' | OK | OK | OK | OK | OK |
| md_locative biens | `/XXL-IMMO/md_locative/biens/` | 200 | 'Biens · XXL-immo' | 'Biens' | OK | OK | OK | OK | OK |
| md_locative locataires | `/XXL-IMMO/md_locative/locataires/` | 200 | 'Locataires · XXL-immo' | 'Locataires' | OK | OK | OK | OK | OK |
| md_finance prêts | `/XXL-IMMO/md_finance/prets/` | 200 | 'Prêts · XXL-immo' | 'Prêts' | OK | OK | OK | OK | OK |
| md_conformite échéances | `/XXL-IMMO/md_conformite/echeances/` | 200 | 'Échéances de conformité · XXL-immo' | 'Échéances de conformité' | OK | OK | OK | OK | OK |
| md_travaux | `/XXL-IMMO/md_travaux/` | 200 | 'Travaux · XXL-immo' | 'Travaux' | OK | OK | OK | OK | OK |
| md_GED | `/XXL-IMMO/md_GED/` | 200 | 'Documents · XXL-immo' | 'Documents' | OK | OK | OK | OK | OK |
| md_cptable grand livre | `/XXL-IMMO/md_cptable/grand-livre/` | 200 | 'Balance du grand livre · XXL-immo' | 'Balance du grand livre' | OK | OK | OK | OK | OK |

## Anomalies (preuves)

- Aucune anomalie mesurée sur les pages ci-dessus.

## Contrôle négatif (les mesures détectent-elles un défaut ?)

Page fabriquée avec `set_content` : détection de TOUS les défauts introduits (titre à balise, h1 absent, débordement, erreur console).

- titre invalide : '{% block titre %}<b>x</b>'
- aucun <h1> visible
- débordement horizontal : scrollWidth 2008 > innerWidth 360 ; candidats : ['div (droite=2008)']
- console : erreur volontaire

## Clavier sur la page de connexion

| # | Élément | name | focus visible (:focus-visible) | contour | ombre |
|---|---|---|---|---|---|
| 1 | `a` 'Aller au contenu' | — | True | True | False |
| 2 | `a` 'XXL-LOCKIMMO, connexion' | — | True | True | False |
| 3 | `a` 'Connexion' | — | True | True | False |
| 4 | `a` 'Créer un compte' | — | True | True | False |
| 5 | `button` 'Clair' | — | True | True | False |
| 6 | `button` 'Sombre' | — | True | True | False |
| 7 | `button` 'Système' | — | True | True | True |
| 8 | `input` '' | email | True | True | False |
| 9 | `input` '' | password | True | True | False |
| 10 | `button` 'Afficher le mot de passe' | — | True | True | False |
| 11 | `a` 'Mot de passe oublié ?' | — | True | True | False |
| 12 | `button` 'Se connecter' | — | True | True | False |
| 13 | `a` 'Créer un compte' | — | True | True | False |
| 14 | `a` "Conditions générales d'utilisation" | — | True | True | False |

Ordre e-mail → mot de passe → bouton : **conforme**.
## Ce qui n'a PAS été mesuré

- Accessibilité automatisée (axe-core) : aucun paquet axe-core (pip ou npm) n'est présent localement, rien n'a été installé ; seuls le titre, le h1 et le clavier de la page de connexion ont été contrôlés. UX-17 (lecteur d'écran, Firefox/WebKit) reste ouvert.
- Navigateur : Chromium seul (Chromium complet en mode headless via `channel="chromium"` : le « headless shell » de Playwright n'est pas dans le cache local). Ni Firefox ni WebKit.
- Largeur 320 px (UX-16 la demande) : non mesurée ici (360 à 1440 px).
- Base vide : un compte « particulier » neuf, sans bien, bail ni locataire. Les tableaux remplis, tiroirs, modales, formulaires de bail et rôles autres que le compte créé ne sont pas exercés ; seule la page d'organisation d'un compte neuf est vue.
- Pages 404/500, impression, thème sombre forcé, connexion fédérée : non parcourus.
- Les captures (390 et 1440 px) ont été relues à l'œil pour le tableau de bord, la connexion, l'inscription, Biens et le grand livre seulement ; les autres ne sont pas relues.

## Observations visuelles (captures relues)

- Connexion 1440 px : mise en page propre, deux colonnes, focus et boutons lisibles.
- Tableau de bord 390 px : empilement correct, aucune coupure horizontale ; 1440 px : barre latérale + contenu corrects.
- Nom d'agence créé automatiquement à partir de l'e-mail (« Agence de e2e-…@exemple.test ») : dans la barre latérale à 1440 px, l'adresse est coupée en milieu de mot (« …exemple.tes / t »). Cosmétique, constaté sur la capture ; sans effet sur les mesures (pas de débordement).
- Les pages sont vides (compte neuf) : états vides affichés, pas de tableau réel.
