# Choix de l'hébergement (D4, REQ-DEC-11) — dossier de décision

**Statut : hébergeur CHOISI le 26/11/2026 (Scalingo) ; reste de la décision ouvert (§ 4).** Aucun compte n'est créé, rien n'est déployé. Les choix restants vous reviennent. Les prix
de la section 3 seront remplis à partir des pages de tarif officielles, lues le jour de la comparaison, jamais de mémoire.

## 1. Le besoin, tel que le dépôt le décrit

| Élément | Constat dans le dépôt |
|---|---|
| Application | une image de conteneur (gunicorn, utilisateur non root, `/healthz/`), testée (`docs/ops/CONTENEUR.md`) |
| Base | PostgreSQL 16, TLS exigé pour une base distante, deux rôles (propriétaire, exécution) ; piste d'audit protégée par déclencheurs (`docs/ops/POSTGRESQL.md`) |
| Fichiers | documents privés téléversés (`DJANGO_MEDIA_ROOT`) : **données personnelles**, à sauvegarder avec la base |
| Sauvegarde | scripts de sauvegarde et de restauration testés (`docs/ops/SAUVEGARDE.md`) ; point de départ proposé : quotidienne, 30 jours (D11, à confirmer) ; chiffrée et hors site, dans l'UE (D12) |
| E-mail | variables d'environnement en place ; hôte SMTP encore écrit dans le code (Gmail) : à remplacer par un service d'envoi transactionnel |
| Kit existant | `deploy/demo/` suppose **une machine Linux avec Docker Compose** et un nom de domaine (Caddy, HTTPS automatique) |
| Charge | premier pilote : quelques cabinets, moins de 50 utilisateurs |

## 2. Critères (dans l'ordre d'importance proposé)

1. **Données en France ou dans l'UE, opérateur européen** (RGPD ; accord de traitement des données disponible en ligne).
2. **Peu d'administration** : 6 h par semaine pour tout le projet ; chaque heure d'exploitation est prise sur les entretiens et le code.
3. **Sauvegardes de la base fiables et restaurables**, en plus des nôtres (D11, D12).
4. **Coût** : plafond 300 € par mois (REQ-DEC-23), cible bien inférieure pour un pilote.
5. **Réversibilité** : l'image et les scripts restent agnostiques ; on doit pouvoir partir en une journée.

## 3. Options comparées (tarifs lus le 26/11/2026)

Prix HT par mois, calculés pour environ 10 Go de base et 5 Go de fichiers. Les totaux sont des additions faites à partir des lignes de
tarif ; **à reconfirmer dans le configurateur du fournisseur avant de souscrire**. Les sources sont listées au § 3.3.

| Option | Configuration minimale | Prix HT/mois | Région, opérateur | Sauvegardes de la base | Administration restante |
|---|---|---|---|---|---|
| **A1. Scalingo** | conteneur M (512 Mo) + PostgreSQL Starter 512M (10 Go) + stockage objet externe | **21,60 €** (43,20 € avec conteneur L et Starter 1G) | France, société française | quotidiennes, 10 accessibles, **retour à un instant précis inclus** | très faible |
| **A2. Clever Cloud** | instance nano ou XS + PostgreSQL XXS + stockage objet Cellar | **environ 11 à 23 €** | France (Paris), société française | quotidiennes, 7 conservées ; retour à un instant précis non mentionné | très faible |
| B1. Scaleway (conteneurs sans serveur) | conteneur + base DB-DEV-S + stockage objet | environ 15 à 41 € | Paris, société française | 1 par jour, 7 jours | faible, mais 3 ou 4 services à assembler |
| B2. Scaleway (instance) | DEV1-S + IPv4 + DB-DEV-S + stockage objet | environ 25 € | Paris, société française | idem | moyenne |
| C1. OVHcloud VPS + kit `deploy/demo/` | VPS-1 + sauvegarde Premium + stockage objet | environ 5 € (prix d'appel) | France, société française | image de la machine seulement ; **sauvegarde de la base à votre charge** | élevée |
| C2. OVHcloud VPS + PostgreSQL géré | VPS-1 + base Essential | environ 58 € (catalogue, à confirmer) | France | retour à un instant précis, continu | moyenne à élevée |
| C3. Hetzner (repère) | CX23 + sauvegardes (+ stockage objet) | environ 7 à 14 € | Allemagne ou Finlande, société allemande | image de la machine seulement | élevée |

Toutes les options tiennent très largement sous le plafond de 300 €. La différence réelle porte sur **le temps d'exploitation** et sur
**qui garantit la sauvegarde de la base**.

### 3.1 Recommandation (PROPOSITION, à trancher par vous)

**A1, Scalingo**, pour le pilote : c'est la seule offre où le retour à un instant précis de la base est inclus dès le premier plan, son
accord de traitement des données a été lu, les données restent en France, et il ne reste presque rien à administrer, ce qui protège vos
6 h hebdomadaires. Il faut lui adjoindre un stockage objet européen pour les fichiers (moins de 1 € par mois pour 5 Go, par exemple chez
Scaleway). **Alternative moins chère : A2, Clever Cloud**, qui inclut le stockage objet mais sans retour à un instant précis annoncé.

**Écartée pour le pilote : C1 (VPS)**, malgré son prix et le kit déjà prêt : les correctifs du système, le TLS, la supervision et toute
la sauvegarde de la base reposeraient sur vous. Le kit `deploy/demo/` reste utile pour une démo à données fictives.

**Conséquence technique** d'un choix A1 ou A2 : le déploiement ne passe plus par Docker Compose ni Caddy (la plateforme fournit le
HTTPS) ; les fichiers téléversés doivent aller dans un stockage objet au lieu du disque du conteneur. C'est un **incrément de code à
part** : **préparé et testé en local le 26/11/2026**, procédure dans `docs/ops/SCALINGO.md` (non déployé).

### 3.2 E-mail transactionnel

| Service | Gratuit | Premier prix lu | Opérateur |
|---|---|---|---|
| Scaleway Transactional Email | 300 e-mails | 0,25 € HT les 1 000, sans abonnement | Scaleway SAS (France) |
| Brevo | 300 e-mails par jour | 9 $ par mois (prix en euros non lu) | lieu d'hébergement non lu |
| Mailjet | 6 000 e-mails par mois | 7,20 € par mois (annuel) | hébergement non lu |

Proposition : **Scaleway Transactional Email**, le seul dont l'opérateur et le pays sont établis par la page lue ; le volume d'un pilote
reste dans la gratuité ou à quelques centimes.

### 3.3 Sources et points non vérifiés

Pages lues : scalingo.com/pricing et scalingo.com/data-processing-agreement ; API publique de prix de Clever Cloud (la page de tarifs
n'affiche ses prix qu'en JavaScript) ; scaleway.com/en/pricing (serverless, virtual-instances, managed-databases, storage,
managed-services) et sa documentation des sauvegardes ; ovhcloud.com/fr/vps et le catalogue public de commande d'OVH ;
hetzner.com/cloud ; brevo.com/fr/pricing ; mailjet.com/fr/tarifs.

Non vérifié : disponibilité de **PostgreSQL 16** chez chaque fournisseur ; statut ISO 27001 de Scalingo ; accord de traitement des
données de Scaleway et de Hetzner ; prix Clever Cloud « HT » supposé ; prix et caractéristiques de la base gérée OVH ; prix sans
engagement du VPS OVH ; **exposition extraterritoriale** (filiales, sous-traitants), non traitée par les pages lues.

## 4. Décision à prendre (vous)

| Question | Réponse |
|---|---|
| Option retenue (A, B ou C) et fournisseur | **A1, Scalingo** · décidé par le responsable le 26/11/2026 (réponse « Scalingo ») |
| Région | À REMPLIR |
| Service d'envoi d'e-mails transactionnels (européen) | À REMPLIR |
| D11 : fréquence et durée de conservation des sauvegardes | proposé : quotidienne, 30 jours · À CONFIRMER |
| D12 : lieu de la copie chiffrée hors site | À REMPLIR |
| Date de la décision | 26/11/2026 (fournisseur seulement) |

Le choix de l'hébergeur ne suffit pas à ouvrir une démo extérieure : la rotation des secrets (`ROTATION_SECRETS.md`) et la levée du
tableau des droits (`TABLEAU_DROITS_CODE.md`, § 7 et § 8) restent des conditions séparées.
