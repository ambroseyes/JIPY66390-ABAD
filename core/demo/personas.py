"""Les types d'utilisateurs de la démo et les deux agences qui les accueillent."""
from dataclasses import dataclass

from core.models import Role

DOMAINE = "demo.example"  # domaine réservé (RFC 2606) : aucune vraie boîte aux lettres
AGENCE_PRINCIPALE = "Cabinet Démo Immobilier (données fictives)"
AGENCE_TEMOIN = "Agence Témoin (données fictives)"


@dataclass(frozen=True)
class Persona:
    identifiant: str
    prenom: str
    nom: str
    role: str
    agence: str

    @property
    def email(self):
        return f"{self.identifiant}@{DOMAINE}"


GERANT = Persona("gerant", "Gaëlle", "Gérante-Démo", Role.GERANT, AGENCE_PRINCIPALE)
COLLABORATEUR = Persona("collaborateur", "Colin", "Collaborateur-Démo", Role.COLLABORATEUR, AGENCE_PRINCIPALE)
LECTEUR = Persona("lecteur", "Léa", "Lectrice-Démo", Role.LECTURE_SEULE, AGENCE_PRINCIPALE)
GERANT_TEMOIN = Persona("agence-b", "Bruno", "Témoin-Démo", Role.GERANT, AGENCE_TEMOIN)
ADMINISTRATEUR = Persona("admin", "Alix", "Admin-Démo", "", "")

PERSONAS = (GERANT, COLLABORATEUR, LECTEUR, GERANT_TEMOIN)
