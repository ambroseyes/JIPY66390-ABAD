from profils.models import ProfilUtilisateur


def assurer_profil(user) -> ProfilUtilisateur:
    """Le profil de `user`, créé VIDE s'il n'existe pas (idempotent). À appeler à la création d'un compte venu d'un fournisseur externe."""
    profil, _ = ProfilUtilisateur.objects.get_or_create(user=user)
    return profil
