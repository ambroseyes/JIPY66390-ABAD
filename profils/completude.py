"""Complétude progressive du profil : quels champs, et SURTOUT pour quelle fonctionnalité.

Liste déclarative (`CHAMPS`) ; `evaluer` et `manquants_pour` sont purs (des valeurs en entrée, des dataclasses figées en sortie) ;
`progression(user)` et `exiger(user, fonctionnalite)` lisent les valeurs de l'utilisateur sans rien écrire. Un compte reste utilisable :
`exiger` ne réclame que ce que CETTE opération exige.
"""
from collections.abc import Mapping
from dataclasses import dataclass

ALERTES_SMS = "alertes_sms"
SOUSCRIRE_OFFRE = "souscrire_offre"
COMPTE_PROFESSIONNEL = "compte_professionnel"
CREER_ORGANISATION = "creer_organisation"

SECTION_PERSONNELLE = "personnelle"
SECTION_PROFESSIONNELLE = "professionnelle"
TYPES_PROFESSIONNELS = frozenset({"professionnel", "equipe", "entreprise"})


@dataclass(frozen=True)
class Champ:
    nom: str
    libelle: str
    section: str
    fonctionnalites: tuple[str, ...] = ()
    professionnel_seulement: bool = False       # compté dans la progression seulement pour un type d'utilisateur professionnel


@dataclass(frozen=True)
class Fonctionnalite:
    code: str
    libelle: str
    champs: tuple[str, ...]


@dataclass(frozen=True)
class ChampManquant:
    nom: str
    libelle: str
    section: str
    fonctionnalites: tuple[str, ...]            # libellés des fonctionnalités qui en ont besoin


@dataclass(frozen=True)
class Progression:
    pourcentage: int
    renseignes: int
    total: int
    restants: tuple[ChampManquant, ...]

    @property
    def complet(self) -> bool:
        return not self.restants


_P, _PRO = SECTION_PERSONNELLE, SECTION_PROFESSIONNELLE
_IDENTITE = (SOUSCRIRE_OFFRE, COMPTE_PROFESSIONNEL)
_ADRESSE = (SOUSCRIRE_OFFRE,)
_ORGANISATION = (COMPTE_PROFESSIONNEL, CREER_ORGANISATION)

CHAMPS: tuple[Champ, ...] = (
    Champ("prenom", "Prénom", _P, _IDENTITE),
    Champ("nom", "Nom", _P, _IDENTITE),
    Champ("telephone", "Téléphone", _P, (ALERTES_SMS, COMPTE_PROFESSIONNEL)),
    Champ("adresse", "Adresse", _P, _ADRESSE),
    Champ("code_postal", "Code postal", _P, _ADRESSE),
    Champ("ville", "Ville", _P, _ADRESSE),
    Champ("pays", "Pays", _P, _ADRESSE + (CREER_ORGANISATION,)),
    Champ("type_utilisateur", "Type d'utilisateur", _PRO, _ORGANISATION),
    Champ("type_activite", "Type d'activité", _PRO, _ORGANISATION),
    Champ("raison_sociale", "Nom de l'activité ou de l'entreprise", _PRO, _ORGANISATION, professionnel_seulement=True),
    Champ("identifiant_entreprise", "Numéro d'immatriculation", _PRO, (CREER_ORGANISATION,), professionnel_seulement=True),
    Champ("fonction", "Fonction", _PRO, (), professionnel_seulement=True),
)
CHAMPS_PAR_NOM: Mapping[str, Champ] = {champ.nom: champ for champ in CHAMPS}

_LIBELLES_FONCTIONNALITES = {
    ALERTES_SMS: "Recevoir des alertes par SMS",
    SOUSCRIRE_OFFRE: "Souscrire une offre",
    COMPTE_PROFESSIONNEL: "Passer en compte professionnel",
    CREER_ORGANISATION: "Créer une organisation",
}
FONCTIONNALITES: Mapping[str, Fonctionnalite] = {
    code: Fonctionnalite(code, libelle, tuple(champ.nom for champ in CHAMPS if code in champ.fonctionnalites))
    for code, libelle in _LIBELLES_FONCTIONNALITES.items()
}


def _renseigne(valeurs: Mapping[str, str], nom: str) -> bool:
    return bool(str(valeurs.get(nom) or "").strip())


def _manquant(champ: Champ) -> ChampManquant:
    libelles = tuple(FONCTIONNALITES[code].libelle for code in champ.fonctionnalites)
    return ChampManquant(champ.nom, champ.libelle, champ.section, libelles)


def evaluer(valeurs: Mapping[str, str]) -> Progression:
    """Progression à partir des valeurs : les champs propres aux professionnels ne comptent que pour un type d'utilisateur professionnel."""
    pro = str(valeurs.get("type_utilisateur") or "") in TYPES_PROFESSIONNELS
    comptes = [champ for champ in CHAMPS if pro or not champ.professionnel_seulement]
    restants = tuple(_manquant(champ) for champ in comptes if not _renseigne(valeurs, champ.nom))
    renseignes = len(comptes) - len(restants)
    return Progression(round(100 * renseignes / len(comptes)), renseignes, len(comptes), restants)


def manquants_pour(valeurs: Mapping[str, str], fonctionnalite: str) -> tuple[ChampManquant, ...]:
    """Champs indispensables à cette fonctionnalité qui ne sont pas encore renseignés (`KeyError` si la fonctionnalité n'existe pas)."""
    exigee = FONCTIONNALITES[fonctionnalite]
    return tuple(_manquant(CHAMPS_PAR_NOM[nom]) for nom in exigee.champs if not _renseigne(valeurs, nom))


def progression(user) -> Progression:
    from profils.valeurs import lire_valeurs
    return evaluer(lire_valeurs(user))


def exiger(user, fonctionnalite: str) -> tuple[ChampManquant, ...]:
    from profils.valeurs import lire_valeurs
    return manquants_pour(lire_valeurs(user), fonctionnalite)
