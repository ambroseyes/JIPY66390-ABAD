# Plateforme de démonstration

Objectif : que **chaque type d'utilisateur** puisse essayer **chaque module** sur des données **fictives**, sans rien risquer.

La démo n'est pas un second logiciel : c'est la même application, avec un jeu de données de démonstration et un bandeau « Plateforme de démonstration : toutes les données sont fictives ».

## Principe : on ajoute, on ne supprime jamais

La commande `seed_demo` **n'efface et ne modifie rien**. Elle ajoute ce qui manque (agences, comptes, données de chaque module) et se **relance sans effet** : une donnée déjà présente, éditée à la main par un testeur ou sans rapport avec la démo, reste intacte. Pour repartir de zéro, il faut une base neuve : il n'existe volontairement aucune commande de remise à zéro.

## Lancer

```sh
# En local (mode développement) ou sur une plateforme de démo (DJANGO_DEMO_MODE=true)
python manage.py migrate
python manage.py seed_demo                  # crée les comptes et les données
python manage.py seed_demo --with-admin     # + un administrateur du site /admin/
```

- La commande **refuse de s'exécuter** hors mode démo ou développement. Ne jamais définir `DJANGO_DEMO_MODE=true` sur une vraie production.
- **Mots de passe :** générés au hasard pour chaque compte **créé**, affichés **une seule fois** à l'écran, jamais écrits dans le dépôt. Pour un mot de passe commun, définir `DEMO_PASSWORD` (12 caractères minimum, validé comme n'importe quel mot de passe ; une valeur vide est ignorée). Relancer ne réaffiche rien et ne change aucun mot de passe existant.
- **E-mails :** en mode démo, les e-mails (invitations) s'affichent dans la **console du serveur**, avec leur lien, au lieu de partir vers de vraies boîtes. `DJANGO_EMAIL_BACKEND` permet de choisir un autre moteur.
- Toutes les adresses sont sur le domaine réservé `demo.example` : aucune vraie boîte, aucune donnée personnelle.

## Les comptes

| Compte | Rôle | Agence | Ce qu'il peut faire |
|---|---|---|---|
| `gerant@demo.example` | gérant | Cabinet Démo Immobilier | tout : créer, modifier, **supprimer**, gérer l'équipe (inviter, changer les rôles, désactiver un accès) |
| `collaborateur@demo.example` | collaborateur | Cabinet Démo Immobilier | créer et modifier ; **ni supprimer, ni gérer l'équipe** |
| `lecteur@demo.example` | lecture seule | Cabinet Démo Immobilier | tout consulter ; **aucune écriture** |
| `agence-b@demo.example` | gérant | Agence Témoin | son agence seulement ; **ne voit rien** de la première |
| `admin@demo.example` | administrateur du site | (aucune) | `/admin/` (si `--with-admin`) |

## Parcours à essayer, par type d'utilisateur

**Gérant.** Ouvrir l'accueil : des alertes s'affichent (« 1 mandat expiré », « 1 échéance de prêt non réglée », « 1 dossier de travaux en retard », « 2 loyers impayés », puis, à préparer, « 1 mandat arrive à échéance d'ici 30 jours » « 3 échéances de prêt à régler d'ici 30 jours » et « 3 loyers à encaisser d'ici 30 jours »). L'alerte « loyers impayés » mène aux **relances** : ouvrir le brouillon de première relance du mois en retard, le lire, le télécharger en PDF, le marquer comme envoyé (l'envoi par e-mail est désactivé sur la démo). Dans « Baux » puis « Loyers », télécharger la **quittance PDF** d'un mois réglé ; essayer sur un mois en retard : refusé avec explication. Le collaborateur et le lecteur voient les mêmes alertes (même agence) ; l'agence témoin n'a qu'une alerte de travaux. Parcourir chaque module (propriétaires, **locataires, baux**, mandats, documents, comptabilité, **prêts**, travaux, espace propriétaires). Dans « Prêts », ouvrir les échéances d'un prêt : réglées, une en retard, à venir. Créer une classe comptable puis la **supprimer** (page de confirmation, puis suppression). Ouvrir **Équipe** : inviter une personne (le lien d'invitation s'affiche dans la console du serveur), changer le rôle du collaborateur, **désactiver** puis réactiver son accès.

**Collaborateur.** Créer et modifier des fiches dans les mêmes modules. Essayer de **supprimer** : la page « Accès refusé » explique que seul le gérant le peut. Essayer d'ouvrir **Équipe** : refus.

**Lecteur.** Tout consulter. Essayer d'ajouter une fiche : « Accès refusé », avec l'explication « lecture seule ». Aucune donnée ne peut être modifiée.

**Autre agence.** Se connecter avec `agence-b@demo.example` : la liste des propriétaires montre d'autres noms (Mme Béatrice Témoin, SCI Horizon Témoin). Essayer d'ouvrir une fiche de la première agence par son adresse : **404**. C'est l'isolation entre clients.

**Administrateur.** `/admin/` : la piste d'audit (événements de connexion, suppressions, changements de rôle…) est consultable en lecture seule. La clé privée de paiement n'y apparaît pas.

## Ce que la démo contient

Agence principale : 5 propriétaires, **4 locataires** (dont un sans e-mail et un sans téléphone, champs facultatifs), **4 baux** (en cours, avec colocataire, terminé, à venir) et leurs **échéanciers de loyers** (une soixantaine de mois : réglés, un en retard, un règlement partiel, un acompte, à venir), 5 mandats ou projets (dont 1 expiré, 1 qui expire bientôt, 1 projet), 3 classeurs et 5 documents (de petits fichiers texte fictifs), 6 classes comptables et 11 comptes, 4 journaux, 3 opérations diverses, une clé de paiement **fausse** (`sk_demo_…`, tirée au hasard, jamais affichée), 2 prêts et 18 échéances (réglées, en retard, à venir), 3 dossiers de travaux (en cours en retard, terminé, prévu), 2 espaces propriétaires. Agence témoin : un jeu réduit, avec d'autres noms (dont un locataire et un bail). Les téléphones fictifs sont dans la tranche 01 99 00 réservée à la fiction.

## Limites connues

- **Lieux, biens, types de bail et types de travaux sont communs à toutes les agences** (ces tables n'ont pas de propriétaire en base) : les valeurs neutres de démo y sont visibles de tous.
- **Les dates sont relatives au jour de la création.** Relancer plus tard n'actualise pas les dates des objets déjà créés (on ne modifie rien) : les alertes de l'accueil vieillissent.
- **Les locataires, les baux, les loyers, les quittances (PDF, mois entièrement réglés) et les relances (brouillons à relire, PDF, deux niveaux) existent ; pas d'indexation ni de relance par SMS ou courrier recommandé.** L'envoi réel par e-mail est désactivé Les quittances portent la mention que leur contenu n'a pas été validé juridiquement (Phase 6, en cours : GO du responsable le 2026-11-24, sans entretiens clients) ; l'inscription au portail propriétaire est désactivée (décision D5).
- **Réserve avant d'ouvrir la démo à des personnes extérieures :** la rotation des secrets de l'historique (SEC-04), la clarification des droits sur le code et le choix d'un hébergeur (D4) ne sont pas faits. Cet outil prépare la démo ; il ne la met pas en ligne.
