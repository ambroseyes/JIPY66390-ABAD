# IAM — modèle et décision d'accès (état après IAM-1)

## Modèle (existant et ajouté)

```mermaid
erDiagram
    Organisation ||--o{ Membre : "a"
    User ||--o| Membre : "est (OneToOne, levé en IAM-3)"
    Organisation ||--o{ Invitation : "émet"
    Organisation ||--o{ RoleDefini : "définit (rôle d'agence, IAM-2)"
    RoleDefini }o--o{ Permission : "accorde"
    Membre }o..o| RoleDefini : "role (code) -> rôle système (IAM-2 : clé étrangère)"
    Membre { string role "gerant | collaborateur | lecture_seule" }
    RoleDefini { string code "unique par agence ; unique parmi les rôles système" 
                 bool systeme "vrai seulement sans organisation" }
```

## Décision `peut(user, permission, organisation=None)`

```mermaid
flowchart TD
    A[peut] --> B{utilisateur authentifié, actif, permission non vide ?}
    B -- non --> X[REFUS]
    B -- oui --> C{membre d'une agence ?}
    C -- non --> X
    C -- oui --> D{agence demandée différente de celle du membre ?}
    D -- oui --> X
    D -- non --> E{le rôle système du membre accorde la permission ?}
    E -- non, ou rôle absent de la base --> X
    E -- oui --> OK[ACCORDÉ]
```

Le contrôle central (`core.middleware.RolesMiddleware`) l'applique avant la vue : écriture exige `donnees.ecrire`, toute route dont le nom contient « supprim » exige `donnees.supprimer`. Les écrans d'équipe exigent `equipe.gerer` (`core.permissions.gerant_requis`). Chaque refus est inscrit dans la piste d'audit.
