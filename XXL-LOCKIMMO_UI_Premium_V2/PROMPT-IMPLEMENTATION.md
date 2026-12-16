# XXL-LOCKIMMO — Master prompt UX/UI · Premium SaaS V2

## Mission et rôle

Tu es Lead Product Designer, UX Architect, Senior Frontend Engineer et référent accessibilité. Transforme les interfaces existantes de XXL-LOCKIMMO en une expérience SaaS immobilière premium, sobre, intuitive, conviviale, attrayante et exceptionnellement cohérente. Vise le degré de finition, de clarté et de fiabilité des meilleurs produits Apple, Google et Microsoft, sans copier leur identité ni reproduire leurs interfaces à l'identique. L'identité de XXL-LOCKIMMO est le vert et ses nuances. Le résultat doit rester un produit professionnel de gestion, pas un site de démonstration visuelle.

Références jointes : `maquettes/`, `apercus/`, `assets/design.css`, `design-tokens.json`. Elles définissent la direction visuelle, pas les fonctionnalités métier ni l'architecture cible. Les données, le pictogramme de marque, les textes contractuels d'exemple et les profils sociaux des maquettes ne sont pas des données de production. Remplacer le pictogramme provisoire par le véritable logo lorsqu'il est disponible. Conserver les textes juridiques approuvés sans les réécrire.

## 1. Audit préalable et préservation du produit

1. Inspecte le dépôt de travail réel : version Django, templates, composants et éventuel framework frontend, CSS, JavaScript, i18n, formulaires, permissions, routes, modules, pages et tests existants. Établis une cartographie des interfaces et de leurs états.
2. Recense doublons, couleurs codées en dur, défauts de contraste, incohérences de composants, écrans denses, débordements, navigations complexes, formulaires ambiguës, états manquants. Capture les écrans avant modification (bureau, tablette, mobile, clair et sombre si existant).
3. Propose un plan par petits lots : fondations design system, composants, application aux six parcours prioritaires, extension aux modules existants, contrôles transverses. Réutilise les technologies déjà retenues. N'introduis pas React, Tailwind, Bootstrap, HTMX ou une autre dépendance simplement parce qu'une maquette est écrite en HTML autonome.
4. Préserve les contrats API, URLs, règles métier, schéma de données, contrôles de permissions, CSRF, logique d'acceptation juridique, mécanismes de facturation, exports, accessibilité existante et compatibilité des clients. Ne transforme pas les données fictives en données réelles, ne remplace pas les services métier par des simulations et ne réécris pas le backend pour une raison purement esthétique. Toute modification fonctionnelle nécessaire est documentée et testée.
5. N'écrase pas les changements non commités. Ne publie ni ne déploie sans autorisation. Ne modifie pas les fichiers de Django dans site-packages ; traite les dérives historiques dans un ticket séparé.

## 2. Direction artistique : simplicité maîtrisée

- Surfaces neutres, contrastées et lumineuses. Vert profond pour la marque et les zones à forte identité ; vert émeraude pour les actions principales ; sauge et menthe pour la sélection et les surfaces secondaires. Les grandes zones de travail restent principalement blanches ou légèrement teintées. Aucun arc-en-ciel, aucun bleu dominant, aucune couleur aléatoire pour les cartes. Réserve les couleurs d'alerte aux significations nécessaires : erreur, avertissement, succès, avec libellé ou icône ; jamais la couleur seule.
- Hiérarchie : une action principale par zone logique, titre orienté tâche, sous-titre seulement s'il clarifie, actions secondaires visuellement moins fortes. Évite badges décoratifs, capitales omniprésentes, grands blocs d'introduction vides, icônes inutiles et cartes imbriquées. Densité adaptée aux usages administratifs.
- Typographie : Inter ou police système compatible ; texte courant 14–16 px, labels 13–14 px, titres de page 28–36 px, titres de section 18–22 px, chiffres à chasse fixe pour montants et métriques. Respecte le zoom, les préférences utilisateur et les licences. Pas de téléchargement de police externe non nécessaire.
- Grille d'espacement 4/8 px : 4, 8, 12, 16, 24, 32, 40, 48, 64. Rayon boutons et champs 8–10 px ; panneaux 12–16 px ; grandes surfaces illustratives 20–24 px. Bordures discrètes, ombres très légères seulement pour la profondeur fonctionnelle. Évite glassmorphism, néons, dégradés décoratifs, 3D gratuite, animation permanente.
- Icônes vectorielles cohérentes, épaisseur homogène, 16–24 px, labels accessibles pour les boutons icône seuls. Illustration immobilière réservée aux parcours d'accueil, états vides pertinents et communication, jamais au détriment du contenu métier. Conserve les proportions du véritable logo.
- Micro-interactions utiles : feedback instantané, transitions de 120–200 ms si pertinentes, réduction du mouvement respectée. Pas de faux succès, de temps d'attente artificiel ni d'animations décoratives qui ralentissent les opérations.

## 3. Design system centralisé

Utilise les jetons sémantiques du JSON et adapte-les aux primitives CSS existantes. Au minimum : background, surface, surface-subtle, foreground, foreground-secondary, border, brand, brand-hover, on-brand, selected, focus, success, warning, danger, chart-primary/secondary, ombres, rayons, espacements et typographie. Aucun code hex isolé dans les composants ordinaires. Les graphiques, cartes géographiques et bibliothèques tierces doivent utiliser les mêmes rôles visuels lorsque possible.

Crée ou harmonise les composants réutilisables : AppShell, Sidebar, Topbar, PageHeader, Breadcrumb, Button, IconButton, Input, Select, Checkbox, Radio, Switch, SegmentedControl, FieldGroup, Card, Table, Badge, Alert, Toast, Modal/Dialog, Drawer, Tabs, Pagination, EmptyState, Skeleton et ErrorState. Chaque composant a ses états normal, hover, focus-visible, actif, disabled, loading, erreur et succès selon pertinence. Documente les variantes et les usages interdits. Évite d'ajouter une couche de composants si l'existant peut être adapté.

## 4. Parcours prioritaires — exigences vérifiables

### A. Inscription et acceptation CGU (01)
- Formulaire court, labels au-dessus des champs, instructions utiles, validation accessible, focus sur erreur, possibilité de montrer/masquer le mot de passe, coller et utiliser les gestionnaires de mots de passe. Ne change pas la politique de mot de passe du produit sans validation.
- Case d'acceptation CGU non précochée, lien vers la version publiée présentée, politique de confidentialité informative, opt-in marketing distinct et facultatif si applicable. Pas de consentement global forcé. Sur mobile, retirer l'illustration latérale plutôt que réduire le formulaire.
- Utiliser la logique juridique du serveur : preuve d'identité, identifiant de version, empreinte calculée côté serveur, date UTC, statut publié et version applicable. Ne pas simuler une acceptation réelle. Gérer version devenue obsolète et erreurs réseau sans perdre inutilement les champs non sensibles.

### B. Nouvelle version CGU (02)
- Document intégral approuvé, version et date effective lisibles, résumé fidèle des modifications validé, accès au téléchargement ou autre support durable si requis. Colonne de décision sur grand écran ; flux vertical mobile dans un ordre logique.
- Demande explicite d'acceptation lorsque nécessaire. En cas de refus, dialogue de confirmation non coercitif et parcours de sortie (support, droits, résiliation, restitution selon situation). Ne pas modifier les engagements commerciaux par la seule UI. Le serveur applique les règles aux sessions actives et aux appels directs. Pas de texte juridique fictif en production.

### C. Cookies et préférences (03)
- N'afficher le mécanisme de consentement que lorsque des traceurs soumis au consentement sont utilisés. Utiliser l'inventaire réel. Boutons Tout refuser / Tout accepter équivalents en visibilité, taille et effort ; accès direct à Personnaliser. Aucune case facultative préactivée.
- Distinguer finalités nécessaires et facultatives ; exposer prestataires et durées selon la politique validée. Persister les choix de façon appropriée, offrir un accès permanent au retrait, ne charger les traceurs concernés qu'après choix valide. Aucun widget réseau social ou vidéo tiers avant consentement lorsque requis. Ne pas imiter la simulation locale de la maquette en production.

### D. Fiche en consultation et modification (04)
- Réutiliser les formulaires existants ; regrouper les champs par sections métier, afficher titre, référence, statut, libellés, informations de contexte. En consultation, conserver des données lisibles et copiables lorsque approprié ; utiliser disabled/readOnly ou texte statique selon le composant.
- Afficher un indicateur de lecture seule, masquer les actions interdites. Le sélecteur Consultation/Modification fourni dans la maquette sert uniquement à illustrer deux états : ne jamais exposer un interrupteur qui accorde une permission. En production, les droits proviennent du serveur ; proposer Modifier seulement si autorisé. Confirmer les actions destructrices, signaler les changements non enregistrés, traiter les erreurs et conflits de modification.
- Contrôles serveur par opération et ressource ; isoler les données des clients. Tester les modifications du DOM et les appels directs non autorisés sur staging ; vérifier absence de changement en base et d'effets secondaires. Ne pas confondre champ désactivé et sécurité.

### E. Tableau de bord, clair/sombre/système (05)
- Navigation métier claire, contexte d'espace, page d'accueil avec métriques existantes, graphiques libellés avec unités, actions prioritaires et accès aux biens. Aucun KPI inventé. Ne change pas les calculs financiers pour reproduire l'exemple visuel. États sans données, chargement, erreurs et données obsolètes explicites.
- Implémenter `data-theme` et `data-theme-preference` sur la racine, initialisation avant rendu compatible CSP, jetons clair/sombre, mode Système par défaut, préférence locale persistante, écoute de `prefers-color-scheme` seulement effective en mode Système. Synchroniser les préférences entre onglets si souhaité et gérer les exceptions de stockage. Éviter le clignotement évitable ; ne pas bloquer l'application si stockage indisponible. Assurer le rendu des graphiques, calendriers, menus, notifications, cartes, modales, formulaires, impressions et exports.
- Afficher les données numériques alignées et formatées selon la locale ; les tableaux restent lisibles, avec pagination ou virtualisation seulement si nécessaire. Sur mobile, adapter les colonnes et fournir défilement local lorsque nécessaire, pas de défilement horizontal global.

### F. Pied de page et réseaux sociaux (06)
- Organisation concise : Produit, Assistance, Informations légales, identité d'entreprise ; liens fonctionnels vers les documents approuvés. Bouton de gestion des cookies si nécessaire. Footer adapté aux pages publiques et à l'application sans répéter inutilement les informations.
- Facebook, Instagram, LinkedIn, X/Twitter et YouTube configurables dans `deploy/` et les paramètres existants. Valider HTTPS et domaines de destination autorisés. Masquer les profils non renseignés ou invalides. Pas de lien social fictif ni bouton de démonstration en production ; ouverture sécurisée des liens externes. Utiliser des icônes officielles selon conditions applicables.

## 5. Étendre à l'ensemble du produit

Appliquer les mêmes règles aux modules réellement présents dans le dépôt : authentification, accueil, patrimoine, locations, contrats, contacts, finances, copropriété, interventions, paramètres, utilisateurs, administration et rapports. Ne pas créer de nouveaux modules sur la seule base de cette liste. Reprendre les workflows complexes par groupes logiques, conserver les raccourcis des utilisateurs experts, ne pas cacher les actions fréquentes derrière une cascade de menus. Les filtres doivent être explicites, réinitialisables, et leur état prévisible. Tous les écrans doivent avoir un titre pertinent, des états vides et d'erreur utiles et une navigation cohérente.

## 6. Responsive, accessibilité, performance et qualité

- Valider 360, 390, 768, 1024, 1280, 1440 et 1920 px. Aucun débordement horizontal global ; clavier virtuel, orientation et zoom à 200 % utilisables ; tables complexes dans régions de défilement identifiées. Préférer une zone tactile de 44×44 px lorsque possible.
- Cible WCAG 2.2 AA : contraste texte normal 4,5:1, texte grand 3:1, contraste non textuel pertinent 3:1 ; labels explicites, erreurs associées aux champs, focus visible et non masqué, ordre de tabulation logique, navigation clavier, dialogues avec focus restauré, annonces adaptées des mises à jour, alternative textuelle aux graphiques, pas de dépendance à la couleur seule. Tests automatisés (axe ou équivalent) et tests manuels clavier/lecteur d'écran. Aucun score automatisé ne vaut preuve exhaustive de conformité.
- Performance : minimiser JS et CSS ajoutés, optimiser SVG/images, éviter le blocage inutile du rendu et les changements de mise en page. Mesurer avant/après sur même environnement ; objectifs indicatifs LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1 au 75e percentile lorsque données terrain disponibles ; ne pas inventer les mesures ni présenter Lighthouse comme données réelles d'utilisateurs. Pas de régression importante des performances par rapport au baseline.
- Exécuter les tests existants, ajouter les tests unitaires et d'intégration pertinents, tests E2E des parcours A–F et tests d'autorisation backend. Captures visuelles par thème et viewport, états actif/disabled/erreur/vide/loading et test d'absence de flash de thème. Vérifier Firefox, Chromium et Safari/WebKit si disponibles. Documenter tout navigateur non testé.

## 7. Méthode de livraison et Definition of Done

Livrer par lots réversibles, avec diff lisible, captures avant/après, inventaire des composants adaptés, documentation des jetons, liste des routes touchées, rapport d'accessibilité et de performance réellement mesuré, tests et résultats, risques, limites et éléments à valider. Ne pas modifier de schéma ni de configuration d'exploitation hors nécessité expliquée. Ne pas masquer les échecs de tests ou remplacer les tests par des assertions sans valeur.

Le lot est acceptable si :
- les six parcours ressemblent à un produit cohérent, non à six templates indépendants ;
- la palette verte, les hiérarchies et les composants sont uniformes, le contenu métier domine ;
- toutes les fonctionnalités antérieures restent disponibles selon les permissions réelles ;
- les six parcours, les modes clair/sombre/système, le mobile, les erreurs et les interactions clavier passent leurs tests ;
- les pages juridiques affichent uniquement les versions approuvées lorsqu'elles sont publiées ; les données et liens fictifs sont absents de la production ;
- les améliorations sont démontrées par des preuves avant/après et les limites sont explicites.

Commence par l'audit du dépôt et des maquettes. Applique ensuite les améliorations au code réel, en respectant le périmètre, la sécurité et les tests. Ne considère pas le travail comme achevé sur la seule base d'une capture esthétique. Ne déploie pas en production sans validation.
