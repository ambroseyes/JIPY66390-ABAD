"""Valeurs effectives d'un utilisateur : nom sur `auth.User`, le reste dans `ProfilUtilisateur`, repli sur les fiches d'inscription existantes."""
from accounts.models import EntrepriseUserImmo, EtablissementUserImmo, UserImmoNoPro
from profils.models import ProfilUtilisateur

CHAMPS_UTILISATEUR = {"prenom": "first_name", "nom": "last_name"}


def _lier(user, modele):
    """Fiche liée lue en base à chaque appel (jamais le cache de la relation inverse, qui garde un « absent » périmé)."""
    return modele.objects.filter(user=user).first()


def _repli_inscription(user) -> dict[str, str]:
    """Ce que l'inscription classique a déjà collecté (jamais redemandé). Une fiche absente n'apporte rien."""
    valeurs: dict[str, str] = {}
    etablissement, entreprise, particulier = (_lier(user, m) for m in (EtablissementUserImmo, EntrepriseUserImmo, UserImmoNoPro))
    if particulier is not None:
        valeurs |= {"type_utilisateur": "personnel", "prenom": particulier.prenom, "nom": particulier.nom, "telephone": particulier.numero_tel2 or particulier.numero_tel1,
                    "adresse": particulier.adresse, "code_postal": particulier.code_postal}
    if etablissement is not None:
        valeurs |= {"type_utilisateur": "professionnel", "raison_sociale": etablissement.nom_etabl, "identifiant_entreprise": etablissement.numero_siren,
                    "adresse": etablissement.adresse, "code_postal": etablissement.code_postal}
    if entreprise is not None:
        valeurs |= {"type_utilisateur": "entreprise", "raison_sociale": entreprise.nom_entreprise, "identifiant_entreprise": entreprise.numero_siret,
                    "adresse": entreprise.adresse, "code_postal": entreprise.code_postal}
    return {nom: str(valeur) for nom, valeur in valeurs.items() if valeur}


def lire_valeurs(user) -> dict[str, str]:
    """Lecture seule : ne crée jamais de profil. Le profil saisi l'emporte sur l'inscription, qui l'emporte sur rien."""
    valeurs = _repli_inscription(user)
    for nom, attribut in CHAMPS_UTILISATEUR.items():
        if getattr(user, attribut, ""):
            valeurs[nom] = getattr(user, attribut)
    profil = _lier(user, ProfilUtilisateur)
    if profil is not None:
        for champ in ("telephone", "adresse", "code_postal", "ville", "pays", "type_utilisateur", "type_activite", "raison_sociale",
                      "identifiant_entreprise", "fonction", "complement_adresse", "numero_tva"):
            if getattr(profil, champ):
                valeurs[champ] = getattr(profil, champ)
    return valeurs
