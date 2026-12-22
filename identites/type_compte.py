"""Type de compte choisi à l'étape 1 (particulier, professionnel, entreprise) : gardé en session pendant l'aller-retour chez le fournisseur,
puis posé sur l'agence et le profil du compte créé. Une valeur inconnue est ignorée ; un compte existant n'est jamais modifié par ce choix."""
from core.models import Membre, TypeCompte
from profils.models import TypeUtilisateur

CLE_SESSION = "identites_type_compte"
CHOIX = {
    "particulier": (TypeCompte.PERSONNEL, TypeUtilisateur.PERSONNEL), "personnel": (TypeCompte.PERSONNEL, TypeUtilisateur.PERSONNEL),
    "professionnel": (TypeCompte.PROFESSIONNEL, TypeUtilisateur.PROFESSIONNEL), "pro": (TypeCompte.PROFESSIONNEL, TypeUtilisateur.PROFESSIONNEL),
    "entreprise": (TypeCompte.ENTREPRISE, TypeUtilisateur.ENTREPRISE), "entrep": (TypeCompte.ENTREPRISE, TypeUtilisateur.ENTREPRISE),
}


def normaliser(valeur) -> str:
    """Le type de compte canonique (valeur de `TypeCompte`) ou une chaîne vide : jamais une valeur non reconnue."""
    choix = CHOIX.get(str(valeur or "").strip().lower())
    return choix[0].value if choix else ""


def memoriser(request) -> None:
    """Appelé au départ d'une connexion : le paramètre `type` de l'URL remplace le choix précédent (ou l'efface s'il est absent ou inconnu)."""
    valeur = normaliser(request.GET.get("type"))
    if valeur:
        request.session[CLE_SESSION] = valeur
    else:
        request.session.pop(CLE_SESSION, None)


def retirer(request) -> str:
    return normaliser(request.session.pop(CLE_SESSION, ""))


def libelle(type_compte: str) -> str:
    return TypeCompte(type_compte).label if type_compte else ""


def appliquer(user, type_compte: str) -> None:
    """Pose le type sur l'agence créée avec le compte et sur son profil initial. Sans type reconnu : défauts inchangés."""
    if not type_compte:
        return
    choix = next(c for c in CHOIX.values() if c[0].value == type_compte)
    adhesion = Membre.objects.select_related("organisation").filter(user=user).order_by("pk").first()
    if adhesion is not None and adhesion.organisation.type_compte != choix[0]:
        adhesion.organisation.type_compte = choix[0]
        adhesion.organisation.save(update_fields=["type_compte"])
    from profils.services import assurer_profil
    profil = assurer_profil(user)
    profil.type_utilisateur = choix[1]
    profil.save(update_fields=["type_utilisateur", "modifie_le"])
