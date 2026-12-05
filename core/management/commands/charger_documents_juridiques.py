"""Charge les documents juridiques du dépôt (`core/documents_juridiques/<type>-<version>.<langue>.md`) comme BROUILLONS.

    python manage.py charger_documents_juridiques [--dossier CHEMIN]

Le titre est la première ligne `# ` du fichier (retirée du texte stocké : la page l'affiche en titre). Rejouable : un document absent est créé, un
brouillon dont le fichier a changé est mis à jour, une version PUBLIÉE n'est jamais écrasée (la commande échoue si son fichier a changé : publier une
nouvelle version). La commande ne publie rien : la publication est un acte explicite, refusé tant que le texte porte une marque de brouillon.
"""
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.models import DocumentJuridique

NOM_DE_FICHIER = re.compile(r"\A(?P<type>[a-z_]+)-(?P<version>[0-9][0-9A-Za-z.]*)\.(?P<langue>[a-z]{2}(?:-[A-Z]{2})?)\.md\Z")
DOSSIER_PAR_DEFAUT = Path(settings.BASE_DIR) / "core" / "documents_juridiques"
TYPES_CONNUS = {code for code, _ in DocumentJuridique.TYPES}


def lire_le_fichier(chemin: Path) -> tuple[str, str, str, str, str]:
    """(type, version, langue, titre, contenu) d'un fichier, ou CommandError."""
    trouve = NOM_DE_FICHIER.match(chemin.name)
    if not trouve or trouve["type"] not in TYPES_CONNUS:
        raise CommandError(f"Nom de fichier non conforme (attendu <type>-<version>.<langue>.md, type connu) : {chemin.name}")
    try:
        lignes = chemin.read_text(encoding="utf-8").splitlines()
    except OSError as erreur:
        raise CommandError(f"Lecture impossible ({chemin.name}) : {erreur}") from erreur
    premiere = next((i for i, ligne in enumerate(lignes) if ligne.strip()), None)
    if premiere is None or not lignes[premiere].startswith("# ") or not lignes[premiere][2:].strip():
        raise CommandError(f"{chemin.name} : la première ligne doit être le titre (`# Titre`).")
    contenu = "\n".join(lignes[premiere + 1:]).strip("\n") + "\n"
    if not contenu.strip():
        raise CommandError(f"{chemin.name} : le document n'a pas de texte.")
    return trouve["type"], trouve["version"], trouve["langue"], lignes[premiere][2:].strip(), contenu


class Command(BaseCommand):
    help = "Charge les documents juridiques du dépôt comme brouillons (ne publie rien)."

    def add_arguments(self, parser):
        parser.add_argument("--dossier", default=str(DOSSIER_PAR_DEFAUT), help="Dossier des fichiers <type>-<version>.<langue>.md")

    def handle(self, *args, **options):
        dossier = Path(options["dossier"])
        fichiers = sorted(dossier.glob("*.md")) if dossier.is_dir() else []
        if not fichiers:
            raise CommandError(f"Aucun document trouvé dans {dossier}.")
        for chemin in fichiers:
            type_, version, langue, titre, contenu = lire_le_fichier(chemin)
            existant = DocumentJuridique.objects.filter(type=type_, version=version, langue=langue).first()
            if existant is None:
                DocumentJuridique.objects.create(type=type_, version=version, langue=langue, titre=titre, contenu=contenu)
                self.stdout.write(f"créé       {chemin.name} (brouillon)")
            elif (existant.titre, existant.contenu) == (titre, contenu):
                self.stdout.write(f"inchangé   {chemin.name}")
            elif existant.est_publie:
                raise CommandError(f"{chemin.name} a changé mais la version {version} est publiée et figée : créer une nouvelle version.")
            else:
                existant.titre, existant.contenu = titre, contenu
                existant.save()
                self.stdout.write(f"mis à jour {chemin.name} (brouillon)")
