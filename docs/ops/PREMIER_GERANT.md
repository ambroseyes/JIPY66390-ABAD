# Créer le premier gérant d'une installation

L'inscription publique est **fermée par défaut en production** (`DJANGO_PUBLIC_SIGNUP`). Personne ne peut donc créer la première
agence depuis la page de connexion : on la crée par une commande, **sans aucun mot de passe en clair**.

## Procédure

À lancer sur le serveur, dans l'environnement de l'application (mêmes variables que le site), après `migrate` :

```
python manage.py creer_gerant --email gerant@exemple.fr --agence "Nom de l'agence" --base-url https://le-site.exemple.fr
```

| Option | Rôle |
|---|---|
| `--email` (obligatoire) | adresse du gérant ; elle sert d'identifiant de connexion (150 caractères au plus) |
| `--agence` | nom de l'agence (sinon un nom est tiré de l'adresse) |
| `--prenom` | prénom (facultatif) |
| `--base-url` | adresse publique du site, **en https** et sans chemin ; sert à afficher un lien complet (sans elle, seul le chemin est affiché) |

La commande crée le compte avec un mot de passe **inutilisable** et son agence (le compte en est le gérant), puis affiche **un lien
d'activation à usage unique**, valable 3 jours. Il n'existe aucune option pour fournir un mot de passe : il ne passe ni par la
ligne de commande, ni par l'environnement, ni par un fichier, ni par l'historique du terminal.

## Après la commande

1. Transmettre le lien à la personne par un **canal sûr** (pas un message public). Quiconque détient le lien peut choisir le mot de passe.
2. La personne ouvre le lien, choisit son mot de passe (les règles de robustesse s'appliquent), puis se connecte avec son adresse.
3. Le lien n'est conservé nulle part (ni base, ni journal, ni piste d'audit). S'il est perdu ou expiré : « mot de passe oublié » sur la page de connexion (le compte existe déjà, la commande ne peut pas être relancée avec la même adresse).

## Ce que la commande refuse

- une adresse vide, invalide ou de plus de 150 caractères ;
- une adresse qui a déjà un compte (sans tenir compte de la casse) : rien n'est créé ;
- un `--base-url` qui n'est pas en https, ou qui contient un chemin.

## Traçabilité

Un événement `gerant_cree` est ajouté à la piste d'audit (identifiant du compte et de l'agence ; ni l'adresse ni le lien).

## Les gérants suivants

Les autres membres se créent par **invitation** depuis l'application (rôles collaborateur ou lecture seule), pas par cette commande. Chaque appel de la commande crée une **nouvelle agence** avec son gérant : elle ne sert pas à ajouter un gérant à une agence existante (le rôle gérant n'est pas invitable aujourd'hui).
