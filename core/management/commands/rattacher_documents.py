"""Rattache à la main les documents restés sans propriétaire (B3, F1).

La migration `md_GED.0004` reprend le propriétaire d'un document quand tous ses liens concordent ; les autres restent sans
propriétaire et sont invisibles. Cette commande laisse un humain décider, sans jamais deviner :

    python manage.py rattacher_documents --lister
    python manage.py rattacher_documents --document 12 --utilisateur gerant@agence.fr

Le listing ne montre que des numéros (jamais le nom ni le fichier d'un document). Le rattachement refuse ce qui ferait passer un
document dans une autre agence que celle de ses liens, ne remplace jamais un propriétaire existant, et laisse une trace d'audit.
"""
import logging

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from audit.models import Action
from audit.services import record
from core.invitations import normaliser
from core.models import RattacheAUneAgence
from core.scope import perimetre_de, utilisateurs_du_perimetre
from md_GED.models import FICHE_DOCUMENT

logger = logging.getLogger(__name__)

# Liens qui portent un compte : on peut vérifier qu'ils sont de la même agence que le compte choisi.
LIENS_VERIFIABLES = ("classeur", "proprietaire", "bail", "copropriete")
# Liens sans compte (bien, contact, immeuble, autre utilisateur) : rien à vérifier, la décision reste humaine.
LIENS_NON_VERIFIABLES = ("bien", "contact", "immeuble", "autre_user")


def _de_la_meme_agence(objet, compte, comptes_autorises):
    """Le lien appartient-il à l'agence de `compte` ? Colonne d'agence si le modèle en a une, sinon l'ancien contrôle par comptes."""
    if isinstance(objet, RattacheAUneAgence):
        return type(objet).objects.filter(perimetre_de(compte).q, pk=objet.pk).exists()
    return getattr(objet, "user_id", None) in comptes_autorises


def _liens_du_document(document):
    """Couples (nom du lien, objet lié) des liens renseignés."""
    return [(nom, getattr(document, nom)) for nom in (*LIENS_VERIFIABLES, *LIENS_NON_VERIFIABLES)
            if getattr(document, f"{nom}_id") is not None]


class Command(BaseCommand):
    help = "Liste les documents sans propriétaire, ou en rattache un à un compte (voir l'en-tête du module)."

    def add_arguments(self, parser):
        parser.add_argument("--lister", action="store_true", help="liste les documents sans propriétaire (aucune écriture)")
        parser.add_argument("--document", type=int, help="numéro du document à rattacher")
        parser.add_argument("--utilisateur", help="adresse du compte qui deviendra propriétaire du document")

    def handle(self, *args, **options):
        if options["lister"] and (options["document"] is not None or options["utilisateur"]):
            raise CommandError("--lister s'utilise seul.")
        if options["lister"]:
            return self._lister()
        if options["document"] is None or not options["utilisateur"]:
            raise CommandError("Indiquez --lister, ou --document NUMÉRO et --utilisateur ADRESSE ensemble.")
        return self._rattacher(options["document"], options["utilisateur"])

    def _lister(self):
        orphelins = FICHE_DOCUMENT.objects.filter(user__isnull=True).select_related(*LIENS_VERIFIABLES, *LIENS_NON_VERIFIABLES)
        orphelins = list(orphelins.order_by("pk"))
        if not orphelins:
            self.stdout.write("Aucun document sans propriétaire.")
            return
        self.stdout.write(f"{len(orphelins)} document(s) sans propriétaire :")
        for document in orphelins:
            liens = [self._decrire_lien(nom, objet) for nom, objet in _liens_du_document(document)]
            self.stdout.write(f"  document n°{document.pk} : " + (", ".join(liens) if liens else "aucun lien"))

    @staticmethod
    def _decrire_lien(nom, objet):
        if nom in LIENS_VERIFIABLES:
            return f"{nom} n°{objet.pk} (compte n°{objet.user_id})"
        return f"{nom} n°{objet.pk} (non vérifiable : sans compte)"

    def _rattacher(self, numero, adresse):
        document = FICHE_DOCUMENT.objects.filter(pk=numero).first()
        if document is None:
            raise CommandError(f"Aucun document n°{numero}.")
        if document.user_id is not None:
            raise CommandError(f"Le document n°{numero} a déjà un propriétaire : rien n'a été changé.")
        comptes = list(get_user_model().objects.filter(email__iexact=normaliser(adresse))[:2])
        if len(comptes) != 1:
            raise CommandError("Aucun compte unique ne correspond à cette adresse : rien n'a été changé.")
        compte = comptes[0]
        autorises = set(utilisateurs_du_perimetre(compte).values_list("pk", flat=True))   # liens sans colonne d'agence : ancien contrôle par comptes
        for nom, objet in _liens_du_document(document):
            if nom in LIENS_VERIFIABLES and not _de_la_meme_agence(objet, compte, autorises):
                raise CommandError(f"Le lien « {nom} » n°{objet.pk} appartient à une autre agence que ce compte : "
                                   "rattachement refusé, rien n'a été changé.")
        try:
            with transaction.atomic():
                # Conditionnel : si quelqu'un l'a rattaché entre-temps, on n'écrase rien.
                modifies = FICHE_DOCUMENT.objects.filter(pk=numero, user__isnull=True).update(user=compte)
        except IntegrityError:
            logger.exception("rattachement du document %s refusé par la base", numero)
            raise CommandError("Un document du même nom existe déjà dans ce compte : rien n'a été changé.") from None
        if modifies == 0:
            raise CommandError(f"Le document n°{numero} vient d'être rattaché par ailleurs : rien n'a été changé.")
        record(Action.DOCUMENT_RATTACHE, objet_type="document", objet_id=document.pk, details={"compte": compte.pk})
        self.stdout.write(f"Document n°{numero} rattaché au compte n°{compte.pk}.")
