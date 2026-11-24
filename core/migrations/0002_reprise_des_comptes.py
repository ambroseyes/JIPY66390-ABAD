"""Reprise : chaque compte existant reçoit son agence dont il est le gérant (décision D2).

Les modèles historiques sont utilisés (pas ceux du code courant). Rejouable : ne traite que les comptes
sans membre. Marche arrière : supprime les membres et agences créés par la reprise, sans toucher aux comptes.
"""
from django.conf import settings
from django.db import migrations


def reprise(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    Organisation = apps.get_model("core", "Organisation")
    Membre = apps.get_model("core", "Membre")
    for user in User.objects.filter(membre__isnull=True):
        # Modèle historique : pas de get_username()/get_full_name(), uniquement les champs.
        identifiant = getattr(user, "username", None) or str(user.pk)
        nom = (f"{user.first_name} {user.last_name}".strip() or identifiant)
        organisation = Organisation.objects.create(nom=f"Agence de {nom}")
        Membre.objects.create(user=user, organisation=organisation, role="gerant")


def annuler(apps, schema_editor):
    apps.get_model("core", "Membre").objects.all().delete()
    apps.get_model("core", "Organisation").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(reprise, annuler)]
