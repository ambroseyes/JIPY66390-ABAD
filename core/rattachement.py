"""Reprise IAM-3 : rattache chaque fiche existante à l'agence de son auteur. Rejouable (ne touche que les fiches sans agence) ; sert aussi aux migrations."""
from django.db.models import OuterRef, Subquery

APPLICATIONS_EXCLUES = frozenset({"auth", "contenttypes", "sessions", "admin", "core", "accounts"})


def rattacher_les_fiches(registre):
    """Renvoie le nombre de fiches rattachées. `registre` : `django.apps.apps` ou le registre historique d'une migration.

    Aucune erreur n'est interceptée, volontairement : appelée par la migration, une panne de base doit l'interrompre (transaction annulée, rien d'à moitié rattaché)
    et non passer sous silence. Seules les fiches DÉJÀ sans agence sont touchées, donc un rejeu est sans effet.
    """
    membre = registre.get_model("core", "Membre")
    agence_de_l_auteur = Subquery(membre.objects.filter(user_id=OuterRef("user_id")).values("organisation_id")[:1])
    total = 0
    for modele in registre.get_models():
        champs = {f.name for f in modele._meta.get_fields()}
        if modele._meta.app_label in APPLICATIONS_EXCLUES or not {"user", "organisation"} <= champs:
            continue
        # Gestionnaire de base : celui des modèles immuables refuse `update`, or il s'agit ici d'une reprise de structure, pas d'une modification métier.
        total += modele._base_manager.filter(organisation__isnull=True, user__isnull=False).update(organisation_id=agence_de_l_auteur)
    return total


def reprise_de_migration(apps, schema_editor):
    rattacher_les_fiches(apps)
