# Index consolidé des dettes — livraison V2 Premium

Branche `livraison/v2-premium`, HEAD `067009e` (mise à jour du 22/12/2026 ; les statuts non mentionnés ci-dessous datent de `2c8973a`). Cet index **renvoie** aux fichiers sources de `docs/livraison/dettes/` : il ne reformule pas les décisions, le coût, la correction ni le test de clôture, qui restent dans la source. Rien n'est « soldé » ici.

Le classement par gravité est celui du rédacteur de l'index (sécurité, intégrité des données, exactitude juridique, preuve manquante en haut ; confort et écarts de méthode en bas). Il est à valider ; il ne figure pas dans les fichiers sources, sauf pour `R-relecture-fusion.md` qui est déjà ordonné par priorité.

Statuts d'intervention du 22/12/2026 (à utiliser pour toute mise à jour) : CONFIRMÉ (prouvé par un journal ou une mesure lue), VÉRIFIÉ (contrôle réel fait, réserves écrites), À VÉRIFIER, BLOQUÉ, REPORTÉ, DÉCISION ATTENDUE.

Statuts : TODO, BLOCKED (externe), DEFERRED (décision prise de reporter), DÉCISION (attend un humain), LEVÉE (levée selon la source), À RÉVISER (la source est périmée, voir la note).

## Sources

| Fichier | Lot | Dettes |
|---|---|---|
| `docs/livraison/dettes/L1-pilote.md` | L1 pilote | D-L1-01 à 08 |
| `docs/livraison/dettes/L2-ui.md` | L2 interface | D-L2-01 à 08 |
| `docs/livraison/dettes/L3-gerance.md` | L3 gérance | D-L3-01 à 09 |
| `docs/livraison/dettes/L4-pilotage.md` | L4 pilotage | D-L4-01 à 08 |
| `docs/livraison/dettes/P1-auth.md` | P1 authentification | D-P1-01 à 07 |
| `docs/livraison/dettes/R-relecture-fusion.md` | relecture de `ff6236d..5dca8e8` | D-R-01 à 11 |
| (pas de fichier dédié) `docs/livraison/avancement/P-parcours.md` § « Décisions à valider » | P-parcours | voir « Sans fichier de dettes » |
| (pas de fichier dédié) `docs/livraison/avancement/P2-responsive.md` § « Non vérifié / limites » | P2 responsive | voir « Sans fichier de dettes » |

Total indexé : 8 + 8 + 9 + 8 + 7 + 11 = **51 dettes** numérotées, plus les éléments sans fichier de dettes.

## Gravité élevée

| ID | Objet | Statut | Source |
|---|---|---|---|
| D-P1-01 | Aucun identifiant réel Google / Microsoft / Apple : conformité aux vrais fournisseurs non prouvée | BLOCKED | `dettes/P1-auth.md` |
| D-R-01 | Accès externe (portail) non revérifié après émission | TODO | `dettes/R-relecture-fusion.md` |
| D-R-02 | État des lieux : écritures lues sans verrou, une écriture peut passer après validation | TODO | `dettes/R-relecture-fusion.md` |
| D-R-03 | Énumération d'adresses e-mail, inscription non limitée en débit, fusion sur e-mail Microsoft non vérifié | PARTIEL : inscription par e-mail VÉRIFIÉ par tests (`23d4a38`, `067009e`), DÉPLOYÉ le 22/12/2026 ; écart de durée CONFIRMÉ (1,45 s contre 0,05 s), NON CORRIGÉ ; TODO : fusion sur e-mail fournisseur non vérifié, unicité annoncée par le profil | `dettes/R-relecture-fusion.md` |
| D-P1-03 | Inscription par e-mail : un refus visible permet de déduire une adresse prise | DEFERRED | `dettes/P1-auth.md` |
| D-P1-05 | Limitation de débit absente des 3 routes d'inscription par e-mail | DEFERRED | `dettes/P1-auth.md` |
| D-P1-07 | Unicité de l'e-mail seulement en mémoire, pas en base (décision écrite dans la source) | DEFERRED, DÉCISION | `dettes/P1-auth.md` |
| D-R-10 | Limitation en cache local sans Redis, pas de CSP, flux expirés non purgés, `urllib` suit les redirections | TODO | `dettes/R-relecture-fusion.md` |
| D-L3-01 | Aucune règle légale de bail contrôlée (préavis, durée, plafond de révision, délai de restitution) | DÉCISION (juriste) | `dettes/L3-gerance.md` |
| D-L1-08, D-L3-09, D-L4-08 | « Suite complète jamais lancée » | À RÉVISER : une suite complète de 3804 tests est OK sur `e924999` ; son résultat sur `2c8973a` est inconnu ; PostgreSQL et CI complète non rejoués. Les sources n'ont pas été modifiées. | `dettes/L1-pilote.md`, `L3-gerance.md`, `L4-pilotage.md` |

## Gravité moyenne

| ID | Objet | Statut | Source |
|---|---|---|---|
| D-P1-04 | Pas de vérification d'adresse e-mail par jeton à l'inscription | DEFERRED | `dettes/P1-auth.md` |
| D-P1-06 | `etat_profil` ne restreint aucune opération | DEFERRED | `dettes/P1-auth.md` |
| D-R-04 | Échéances postérieures à la sortie du locataire toujours dues | TODO (décision métier) | `dettes/R-relecture-fusion.md` |
| D-R-05 | Lien de portail renouvelé affiché via `messages`, écriture à chaque requête, pas de limitation sur le portail | TODO | `dettes/R-relecture-fusion.md` |
| D-R-06 | Export relevé : entrée invalide répond 503 | TODO | `dettes/R-relecture-fusion.md` |
| D-R-07 | `lever_reserve_etat_lieux` : comparaison de message, photo lue avant contrôle de taille | TODO | `dettes/R-relecture-fusion.md` |
| D-R-09 | Suppression d'un bail : message trompeur pour les relations protégées | TODO | `dettes/R-relecture-fusion.md` |
| D-R-11 | Rentabilité en Python, période non bornée, liste non paginée | TODO | `dettes/R-relecture-fusion.md` |
| D-L1-01 | Moteur d'OCR absent (scans non lus) | BLOCKED (externe) | `dettes/L1-pilote.md` |
| D-L1-04 | Aucun lien stocké bail-bien ni échéance de conformité-bien | TODO | `dettes/L1-pilote.md` |
| D-L1-05 | Tests alignés sur la propriété par agence des biens : décision à valider | DÉCISION | `dettes/L1-pilote.md` |
| D-L1-07 | Langage libre indisponible (fournisseur de modèle non configuré) | BLOCKED (externe) | `dettes/L1-pilote.md` |
| D-L2-01 | Opt-in marketing : aucune fonction d'envoi, décision produit | DÉCISION | `dettes/L2-ui.md` |
| D-L2-02 | Comptes sans preuve d'acceptation jamais bloqués par une nouvelle version | DÉCISION | `dettes/L2-ui.md` |
| D-L2-03 | Pas de verrou optimiste, champs désactivés parfois non copiables | TODO | `dettes/L2-ui.md` |
| D-L2-05 | Pas de lien d'assistance public (aucun contact validé) | BLOCKED (mentions légales) | `dettes/L2-ui.md` |
| D-L2-06 | Aucune preuve visuelle (captures, zoom 200 %, clavier) | TODO | `dettes/L2-ui.md` |
| D-L2-07 | Pas de notification avant la date d'effet d'une version | TODO | `dettes/L2-ui.md` |
| D-L3-02 | Restitution du dépôt : décision seule, aucune écriture comptable | TODO | `dettes/L3-gerance.md` |
| D-L3-03 | Un avenant ne réécrit pas l'échéancier existant | TODO | `dettes/L3-gerance.md` |
| D-L3-04 | Lien d'accès externe non envoyé par e-mail | TODO | `dettes/L3-gerance.md` |
| D-L3-05 | État des lieux : pas de PDF signé ni signature horodatée | TODO (décision de preuve) | `dettes/L3-gerance.md` |
| D-L3-06 | `md_syndic` : modèle sans agence ni vue | DÉCISION | `dettes/L3-gerance.md` |
| D-L3-07 | `md_transaction` : aucun modèle, aucune vue | DÉCISION | `dettes/L3-gerance.md` |
| D-L4-01 | Aucune valeur d'acquisition : « rentabilité » = taux d'encaissement | TODO | `dettes/L4-pilotage.md` |
| D-L4-02 | Aucune devise stockée | TODO | `dettes/L4-pilotage.md` |
| D-L4-03 | `Releve.encaisse/annule/net` additionnent toutes les devises | TODO | `dettes/L4-pilotage.md` |
| D-L4-05 | Simulation de portefeuille : hypothèses saisies à la main | TODO | `dettes/L4-pilotage.md` |

## Gravité faible

| ID | Objet | Statut | Source |
|---|---|---|---|
| D-R-08 | Trois `post()` d'inscription quasi identiques, URL de portail en dur | PARTIEL : D-R-08b (URL via `reverse`) VÉRIFIÉ par test (`ed5b809`), DÉPLOYÉ le 22/12/2026 ; D-R-08a : le code a une classe de base unique (`c32ffd9`), statut de la source À VÉRIFIER | `dettes/R-relecture-fusion.md` |
| D-L1-02 | Un brouillon de relance périmé est invalidé, jamais réécrit | TODO | `dettes/L1-pilote.md` |
| D-L1-03 | Pas d'action d'audit dédiée à la confirmation d'un champ de bail | TODO | `dettes/L1-pilote.md` |
| D-L1-06 | Marquage « envoyée à la main » possible sur brouillon périmé | DÉCISION prise, aucune correction | `dettes/L1-pilote.md` |
| D-L2-04 | Fichiers orphelins avec ressources tierces (non servis) | TODO | `dettes/L2-ui.md` |
| D-L2-08 | Fenêtre de vérification de 60 s des nouvelles CGU | Constante réglable | `dettes/L2-ui.md` |
| D-L3-08 | `makemigrations --check` signale des altérations de `User` préexistantes | TODO | `dettes/L3-gerance.md` |
| D-L4-04 | Tests INV-02 écrits après le service | Écart de méthode, sans correction prévue | `dettes/L4-pilotage.md` |
| D-L4-06 | PDF du relevé : police latin-1 | TODO | `dettes/L4-pilotage.md` |
| D-L4-07 | Format des montants à l'écran selon la langue d'interface | Non validé par locale | `dettes/L4-pilotage.md` |

## Levée

| ID | Objet | Statut | Source |
|---|---|---|---|
| D-P1-02 | Boutons fournisseur absents des pages d'inscription par type | LEVÉE : boutons présents, test `tests/test_inscription_federee_boutons.py`, commit `2c8973a`. Le tableau de la source indique encore DEFERRED ; la mise à jour est dans le même fichier, section « Mise à jour : D-P1-02 levée ». La preuve contre de vrais fournisseurs reste D-P1-01. | `dettes/P1-auth.md` |

## Sans fichier de dettes

Éléments restés dans les fichiers d'avancement ; aucune dette numérotée n'a été créée pour eux.

| Objet | Statut | Source |
|---|---|---|
| Bouton « Détails » du choix de type : ouvre la fenêtre des CGU au lieu de détailler le type | DEFERRED (des tests le figent) | `avancement/P-parcours.md` § « Décisions à valider » |
| Script `mot-de-passe-force.js` non exécuté par la suite (présence et masquage testés seulement) | IMPLEMENTED | `avancement/P-parcours.md`, ligne P-05 |
| Champs nus des 3 pages `/compte/*` (cibles < 44 px) | partiel | `avancement/P2-responsive.md`, défaut 4 |
| Modales non mesurées en navigateur ; pas d'empilement en cartes des tableaux ; 430 px non remesuré ; 1920 px : absence de débordement seulement | non vérifié | `avancement/P2-responsive.md` § « Non vérifié / limites » |
| Décisions sur les types de compte après inscription (redirection vers la connexion, étapes par type) | à valider | `avancement/P-parcours.md` § « Décisions à valider » |

## Ce que cet index ne dit pas

- Aucune dette n'a été corrigée ou clôturée par ce document.
- Les dettes de la relecture D-R-01 à D-R-11 sont toutes TODO à la date de rédaction ; seul le constat HAUT de la relecture (double création de bail) a été corrigé (`e924999`, mentionné dans l'en-tête de la source).
- La couverture, la CI complète et PostgreSQL ne sont documentés dans aucune source de dettes : voir `docs/livraison/AVANCEMENT.md` et `docs/livraison/RECETTE.md`.
