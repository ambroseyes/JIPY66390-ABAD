# XXL-LOCKIMMO — Lot conformité, UX et exploitation

Date : 5 décembre 2026. Spécification proposée ; code et infrastructure non inspectés. Adapter les noms et conventions au dépôt Django réel. Les fichiers 01 à 05 sont repris sans modification du dossier juridique V1.0 ; 06 complète le dossier. Aucun texte n'est validé pour publication. Le guide 00 reste applicable et est complété par le présent document.

## 1. Audit et prérequis
- Identifier version Django, dépendances verrouillées, AUTH_USER_MODEL, apps, templates/frontend, permissions par espace client, API, imports, actions asynchrones, administration, CI, déploiement et tests.
- Conserver les modèles existants s'ils couvrent les exigences ; pas de refonte non justifiée.
- Relever le commit de référence, commandes et résultats avant toute modification.

## 2. Versionnement juridique et preuve
- LegalDocument : type, langue et périmètre d'application. LegalDocumentVersion : identifiant unique, version, contenu exact figé, SHA-256 calculé côté serveur sur une représentation UTF-8 définie et archivée, état DRAFT/PUBLISHED/ARCHIVED, publication, entrée en vigueur, auteur, requires_acceptance, résumé des changements. Archiver également le rendu et les éléments externes contractuels pertinents si nécessaires à la preuve.
- LegalAcceptance : utilisateur issu de la session ou du compte créé, version (FK protégée), empreinte exacte, horodatage UTC serveur, contexte (signup/update/checkout), identifiant de requête, client contractant si pertinent. Pour CGV/DPA, conserver identité/qualité du représentant et rattachement au contrat. Ne pas collecter IP ou user-agent sans nécessité documentée. Définir durée de conservation, politique de suppression/pseudonymisation et accès restreint aux preuves. Conserver une identification proportionnée après fermeture du compte si nécessaire à la preuve.
- Unicité de (utilisateur, version) pour CGU ; adapter la clé d'unicité aux engagements par contrat/client pour CGV/DPA. Les acceptations sont des événements non modifiables par les utilisateurs ; correction exceptionnelle tracée sans réécriture historique. Interdire l'effacement des versions encore nécessaires à la preuve. L'empreinte seule ne suffit pas : conserver le contenu et les journaux de publication, contrôler les droits d'écriture et sauvegarder les preuves.
- Publication transactionnelle par personnel autorisé : contrôle des champs obligatoires, approbation juridique et produit, validation de l'inventaire/annexes selon le document. Rejeter placeholders et marqueurs de projet tant que présents ; ne pas retirer ces marqueurs pour simuler une validation. Verrouiller contenu, identité, empreinte et paramètres contractuels de la version publiée dans toutes les voies d'écriture (admin, API, jobs, bulk). Pour toute correction, créer une version. Autoriser les changements de statut et journaliser les événements. Garantir qu'une version applicable est déterminée sans ambiguïté pour chaque périmètre, notamment lors de publications concurrentes.
- À l'inscription, afficher la version applicable et une case CGU non précochée. Envoyer identifiant de version et empreinte affichée ; vérifier côté serveur correspondance, état PUBLISHED et date d'effet, identité et acceptation explicite. Créer le compte et la preuve dans une transaction atomique, ou maintenir le compte inactif sans preuve jusqu'à finalisation. En cas de version devenue obsolète, retourner un conflit (409 pour API) et représenter le document. Ne jamais accepter un brouillon ou une version non applicable. Sécuriser CSRF pour session web.
- À la connexion et sur les requêtes métier authentifiées, contrôler la dernière version applicable nécessitant une acceptation. Pour une simple correction sans nouvelle acceptation requise, conserver le lien vers la dernière version contractuelle acceptée ; ne jamais inventer d'acceptation de la version éditoriale. Notifier avant la date d'effet avec résumé et accès au texte. Laisser accessibles le document, la déconnexion, le support, les droits RGPD, la résiliation et les parcours de récupération légitimes ; traiter les refus selon le contrat et les droits impératifs, sans effacement ni modification rétroactive automatique. Prévoir le cas des sessions et jetons déjà actifs. Si aucune CGU validée n'est disponible, bloquer les nouvelles inscriptions publiques plutôt que simuler une acceptation ; préserver les parcours nécessaires des clients existants.
- Mettre en œuvre un service transactionnel partagé pour publication et acceptation (transaction.atomic, verrou cohérent sur l'identité du document ou mécanisme équivalent selon la base). Recalculer l'applicabilité dans la transaction. Gérer l'idempotence et les doubles soumissions ; ne pas écraser la date initiale. Vérifier les courses avec la base réelle, pas seulement SQLite. En cas de rollback applicatif, ne jamais supprimer les preuves enregistrées ni rétrograder silencieusement les conditions.
- CGU : utilisateur ; CGV : contractant lors de la souscription ; DPA : représentant habilité ; politique de confidentialité et mentions légales : information ; cookies facultatifs : consentement séparé par finalité. Aucun consentement global RGPD obligatoire. Les CGV ne sont pas appliquées rétroactivement ; prévoir rétractation/résiliation et garanties selon le dossier 00.

## 3. Cookies
Auditer les traceurs et compléter 06. Ne pas installer de gestionnaire marketing par défaut. Si des traceurs non exemptés existent : consentement préalable, acceptation/refus symétriques, choix par finalité, retrait permanent, blocage des scripts et appels tiers avant consentement. Journaliser de manière proportionnée la preuve des choix, la version d'information et les finalités. Ne pas bloquer l'accès normal en cas de refus. Si seuls les mécanismes exemptés sont présents, publier l'information adaptée sans bandeau inutile. Préférer les liens sociaux ordinaires aux widgets tiers.

## 4. Dérive Django
Exécuter dans deux worktrees ou environnements identiques (base et branche du lot), avec versions et settings identiques :

```sh
python -m django --version
python manage.py check
python manage.py makemigrations --check --dry-run --verbosity 3
python manage.py showmigrations auth
python manage.py migrate --plan
```

Comparer sorties, code retour et diff proposé. Exécuter `makemigrations <app_juridique> --check --dry-run` avec le vrai label. Tester les migrations sur base neuve et copie anonymisée/staging. Ouvrir un ticket indépendant si le diff auth.User est réellement identique avant/après, en joignant la preuve, dépendances et hypothèses (version, paramètres, modèle utilisateur, migrations). Ne pas modifier site-packages, ne pas utiliser --fake, ne pas masquer globalement l'échec CI. Un écart préexistant documenté n'est pas une validation globale ; corriger ou approuver explicitement le risque avant livraison selon politique de release.

## 5. Thème
Préférences light/dark/system, défaut system. `data-theme` sur html contient le thème résolu ; stocker la préférence distinctement. Script minimal avant premier rendu, autorisé par CSP (nonce/hash ou fichier bloquant local), fallback si localStorage inaccessible. Écouter matchMedia uniquement pour system et synchroniser onglets si nécessaire. Réutiliser les jetons CSS sémantiques, définir color-scheme, traiter graphiques, modales, formulaires, focus, tableaux et impressions. Sélecteur accessible, libellé explicite et utilisable clavier. Contrastes WCAG AA applicables (4,5:1 texte normal, 3:1 grand texte, 3:1 composants concernés). Éviter tout clignotement initial sur connexion et pages publiques. Pas d'outil tiers pour mémoriser le thème. Vérifier la préférence dans l'inventaire des traceurs.

## 6. Consultation en lecture seule
Réutiliser formulaires. `fieldset disabled` pour contrôles standards, `readOnly` ou texte pour données copiables, neutralisation des composants custom (édition riche, calendrier, upload, raccourcis), masquer sauvegarde et autres mutations. Ne pas déduire les droits depuis le DOM. Django doit vérifier identité, permission métier, périmètre client et ressource pour toutes mutations (y compris POST de formulaire, PATCH/PUT/DELETE API, import, bulk, validation et jobs). Contrôler lecture/export séparément ; ne jamais exposer un objet d'un autre client. Refus authentifié 403 ou 404 si politique de non-divulgation. Vérifier absence de modification en base et d'effets secondaires (fichiers, emails, événements, jobs). Les contrôles CSRF et authentification ne remplacent pas les autorisations. Les écritures de sécurité internes (journalisation, session) ne sont pas des mutations métier interdites.

## 7. Réseaux sociaux
Décision proposée : conserver Twitter/X et ajouter YouTube, cinq liens facultatifs (Facebook, Instagram, LinkedIn, X, YouTube) ; conserver noms actuels pour compatibilité, mapping éventuel Twitter/X. Exemple à adapter : SOCIAL_FACEBOOK_URL, SOCIAL_INSTAGRAM_URL, SOCIAL_LINKEDIN_URL, SOCIAL_TWITTER_URL, SOCIAL_YOUTUBE_URL. Déclarer dans deploy/, fichiers d'exemple et settings ; exposer uniquement configuration publique nécessaire. Valeurs vides par défaut, aucune URL inventée. Valider HTTPS et hôtes exacts autorisés (pas de correspondance suffixe naïve, pas de credentials), masquer lien vide/invalide. Liens externes avec rel=noopener noreferrer si nouvel onglet et libellé accessible. Pas de widgets ni requêtes vers plateformes au chargement. Tests configuration manquante, URL malveillante, chaque réseau et changement d'environnement.

## 8. Matrice de tests minimale
| ID | Scénario | Résultat attendu |
|---|---|---|
| LEG-01 | Inscription version publiée applicable + case cochée | Compte et preuve exacts, UTC serveur |
| LEG-02 | Case absente, brouillon, version future ou hash différent | Refus, aucune preuve |
| LEG-03 | Publication concurrente entre affichage et envoi | Conflit et nouvelle présentation |
| LEG-04 | Double soumission | Une preuve, date initiale conservée |
| LEG-05 | Modification/suppression d'une version publiée via admin/API/bulk | Refus, historique intact |
| LEG-06 | Nouvelle version obligatoire et session déjà active | Accès métier contrôlé, parcours de sortie accessibles |
| LEG-07 | Nouvelle version non encore effective ou non obligatoire | Pas de blocage indu, pas de preuve fictive |
| LEG-08 | Refus | Pas de suppression, résiliation/support/droits accessibles |
| LEG-09 | Collaborateur sans pouvoir contractuel accepte CGV/DPA | Refus de l'engagement au nom du client |
| LEG-10 | Aucun texte validé | Pas d'inscription publique fictivement conforme |
| CK-01 | Visite vierge, refus, consentement sélectif, retrait | Aucun traceur facultatif non autorisé |
| CK-02 | Consentement marketing absent | Aucun blocage des CGU ni du service |
| ACL-01 | Lecture seule, DOM modifié puis soumission | Refus backend et base intacte |
| ACL-02 | Appel direct authentifié sur mutation, import ou validation | Refus, aucun effet métier |
| ACL-03 | Ressource autre espace, lecture/export/écriture | Refus selon politique |
| ACL-04 | Utilisateur autorisé, mêmes opérations | Succès nominal |
| UI-01 | Clair/sombre/système, refresh et changement OS | Persistance et résolution correctes |
| UI-02 | Premier rendu, CSP et stockage indisponible | Pas de flash évitable, pas d'erreur bloquante |
| UI-03 | Contrastes, focus, tableaux et impression | Accessibilité et lisibilité |
| SOC-01 | Liens vides, valides et invalides | Masquage ou lien autorisé, aucun tracker tiers |
| MIG-01 | Baseline contre branche, base neuve et upgrade | Pas de dérive introduite, preuve de l'écart historique |

## 9. Livraison
Livrer diff des fichiers, migrations, tests, rapport des commandes et résultats réels, captures des thèmes, inventaire cookies, documentation deploy et liste des blocages. Séparer commits légaux, UX/ACL, configuration et éventuelle correction historique auth. Déploiement staging avant production. Critères de release publique : textes approuvés et complets, parcours commerciaux obligatoires vérifiés, pas de risque de migration non traité ou non approuvé, tests de sécurité et de non-régression réussis. Ne pas prétendre avoir exécuté des tests sans preuve.
