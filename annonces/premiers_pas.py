"""Premiers pas d'un nouvel utilisateur : au plus quatre étapes, adaptées à son type de compte, chacune menant à un écran qui existe.

Aucune fonctionnalité n'est inventée : chaque étape pointe une route de `core/navigation.py` ou de `profils/`. Une étape de création n'est
proposée qu'à qui peut écrire ; celle de l'équipe, qu'à qui peut la gérer. Fonction pure : ce que le compte sait faire entre, les étapes sortent.
"""
from dataclasses import dataclass

TYPE_PARTICULIER, TYPE_PROFESSIONNEL, TYPE_ENTREPRISE = "personnel", "professionnel", "entreprise"
ETAPES_MAX = 4


@dataclass(frozen=True)
class Etape:
    cle: str
    titre: str
    detail: str
    url_name: str
    action: str
    faite: bool = False
    icone: str = ""


@dataclass(frozen=True)
class PremiersPas:
    titre: str
    introduction: str
    etapes: tuple[Etape, ...]


_BIEN = Etape("bien", "Ajouter un premier bien", "Un logement, un immeuble ou un lot : le reste du suivi s'y rattache.", "add_bien", "Ajouter un bien", icone="maison")
_LOCATAIRE = Etape("locataire", "Ajouter un locataire", "Enregistrez la personne qui occupe le bien, puis son bail.", "add_locataire", "Ajouter un locataire", icone="locataire")
_MANDAT = Etape("mandat", "Enregistrer un mandat", "Le mandat lie un propriétaire à votre gestion : baux et loyers en découlent.", "add_mandat_reg", "Ajouter un mandat", icone="signature")
_DOCUMENT = Etape("document", "Déposer un premier document", "Bail, diagnostic, assurance : gardez-les au même endroit.", "add_docGD", "Ajouter un document", icone="fichier")
_EQUIPE = Etape("equipe", "Inviter votre équipe", "Chaque membre reçoit le rôle que vous choisissez (lecture seule, collaborateur, gérant).", "equipe_membres", "Gérer l'équipe", icone="equipe")

_INTRODUCTIONS = {
    TYPE_PARTICULIER: ("Bienvenue : démarrez avec vos biens", "Quelques étapes suffisent pour suivre votre patrimoine. Rien n'est obligatoire : avancez à votre rythme."),
    TYPE_PROFESSIONNEL: ("Bienvenue : démarrez avec vos mandats", "Commencez par un mandat et un bien ; vos clients et leurs locataires s'y rattacheront ensuite."),
    TYPE_ENTREPRISE: ("Bienvenue : mettez votre entreprise en route", "Créez vos premières données, puis invitez votre équipe : vous pourrez affiner les droits plus tard."),
}
_INTRODUCTION_PAR_DEFAUT = ("Bienvenue : démarrez", "Quelques étapes suffisent pour commencer. Rien n'est obligatoire : avancez à votre rythme.")
_CREATIONS = {
    TYPE_PARTICULIER: (_BIEN, _LOCATAIRE, _DOCUMENT),
    TYPE_PROFESSIONNEL: (_MANDAT, _BIEN, _LOCATAIRE),
    TYPE_ENTREPRISE: (_MANDAT, _BIEN),
}
_CREATIONS_PAR_DEFAUT = (_MANDAT, _BIEN, _DOCUMENT)


def _etape_profil(type_compte: str, profil_complet: bool) -> Etape:
    professionnel = type_compte in (TYPE_PROFESSIONNEL, TYPE_ENTREPRISE)
    return Etape("profil", "Compléter votre profil", "Vos informations servent à préremplir les formulaires et à débloquer certaines fonctions.",
                 "profils_professionnel" if professionnel else "profils_informations", "Compléter le profil", faite=profil_complet, icone="utilisateur")


def premiers_pas(type_compte: str, *, profil_complet: bool, peut_ecrire: bool, peut_gerer_equipe: bool) -> PremiersPas:
    """Les étapes proposées à un compte de ce type (« personnel », « professionnel », « entreprise » ou vide pour un compte venu d'ailleurs)."""
    titre, introduction = _INTRODUCTIONS.get(type_compte, _INTRODUCTION_PAR_DEFAUT)
    etapes = [_etape_profil(type_compte, profil_complet)]
    if peut_ecrire:
        etapes += _CREATIONS.get(type_compte, _CREATIONS_PAR_DEFAUT)
    if type_compte == TYPE_ENTREPRISE and peut_gerer_equipe:
        etapes.append(_EQUIPE)
    return PremiersPas(titre, introduction, tuple(etapes[:ETAPES_MAX]))
