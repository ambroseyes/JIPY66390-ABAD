import logging

from django.db import migrations

logger = logging.getLogger("md_GED.migrations")


def reprendre_les_proprietaires(apps, schema_editor):
    """Un document sans propriétaire (créé avant la migration 0002 et sans classeur) devient invisible : son propriétaire est
    déduit du classeur, du propriétaire ou du bail auquel il est lié, SI tous concordent. Sinon (aucun lien, ou comptes
    différents) il est laissé tel quel et signalé par identifiant : personne n'est deviné. Le journal ne cite aucun nom."""
    documents = apps.get_model("md_GED", "FICHE_DOCUMENT")
    non_resolus = []
    for document in documents.objects.filter(user__isnull=True).select_related("classeur", "proprietaire", "bail"):
        candidats = {lie.user_id for lie in (document.classeur, document.proprietaire, document.bail)
                     if lie is not None and lie.user_id is not None}
        if len(candidats) == 1:
            documents.objects.filter(pk=document.pk).update(user_id=candidats.pop())
        else:
            non_resolus.append(document.pk)
    if non_resolus:
        logger.warning("%d document(s) sans propriétaire connu, à rattacher à la main (identifiants : %s)",
                       len(non_resolus), sorted(non_resolus))


class Migration(migrations.Migration):

    dependencies = [
        ("md_GED", "0003_stockage_prive"),
        ("md_locative", "0004_baux"),
    ]

    operations = [
        migrations.RunPython(reprendre_les_proprietaires, migrations.RunPython.noop),
    ]
