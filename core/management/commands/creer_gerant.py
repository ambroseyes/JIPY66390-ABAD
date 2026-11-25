import logging
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from audit.models import Action
from audit.services import record
from core.invitations import adresse_deja_utilisee, normaliser
from core.models import Membre

logger = logging.getLogger(__name__)

LONGUEUR_MAX_ADRESSE = 150  # taille du nom d'utilisateur de Django : l'adresse en tient lieu
SECONDES_PAR_JOUR = 86400


class Command(BaseCommand):
    help = ("Crée le premier gérant d'une installation (et son agence) sans aucun mot de passe : affiche UN lien d'activation à "
            "usage unique, la personne choisit elle-même son mot de passe. À utiliser quand l'inscription publique est fermée.")

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="adresse du gérant (sert d'identifiant de connexion)")
        parser.add_argument("--prenom", default="", help="prénom du gérant (facultatif)")
        parser.add_argument("--agence", default="", help="nom de l'agence (facultatif ; défaut : nom tiré de l'adresse)")
        parser.add_argument("--base-url", default="", help="adresse publique du site, en https, pour afficher un lien complet")

    def handle(self, *args, **options):
        email = self._adresse_valide(options["email"])
        base = self._base_valide(options["base_url"])
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(email, email, None, first_name=options["prenom"].strip())
                membre = Membre.objects.select_related("organisation").get(user=user)  # agence créée avec le compte
                if options["agence"].strip():
                    membre.organisation.nom = options["agence"].strip()
                    membre.organisation.save(update_fields=["nom"])
        except IntegrityError:
            # Même adresse créée entre le contrôle et l'écriture : la transaction est annulée, rien n'est resté.
            logger.exception("création du gérant refusée par la base")
            raise CommandError("Un compte existe déjà avec cette adresse (créé simultanément) : rien n'a été créé.") from None
        record(Action.GERANT_CREE, objet_type="utilisateur", objet_id=user.pk, details={"organisation": membre.organisation_id})
        chemin = reverse("password_reset_confirm", kwargs={
            "uidb64": urlsafe_base64_encode(force_bytes(user.pk)), "token": default_token_generator.make_token(user)})
        jours = settings.PASSWORD_RESET_TIMEOUT // SECONDES_PAR_JOUR
        self.stdout.write(f"Gérant créé pour l'agence « {membre.organisation.nom} ».")
        self.stdout.write(f"Lien d'activation (valable {jours} jours, à usage unique) :")
        self.stdout.write(f"  {base}{chemin}")
        self.stdout.write("Transmettez-le à la personne par un canal sûr : il donne accès au choix du mot de passe. "
                          "Il n'est conservé nulle part ; en cas de perte, relancez la procédure « mot de passe oublié ».")

    def _adresse_valide(self, saisie):
        email = normaliser(saisie)
        if not email or len(email) > LONGUEUR_MAX_ADRESSE:
            raise CommandError("Adresse vide ou trop longue (150 caractères au plus).")
        try:
            validate_email(email)
        except ValidationError:
            raise CommandError("Adresse e-mail invalide.") from None
        if adresse_deja_utilisee(email):
            raise CommandError("Un compte existe déjà avec cette adresse : rien n'a été créé.")
        return email

    def _base_valide(self, saisie):
        base = saisie.strip().rstrip("/")
        if not base:
            return ""
        morceaux = urlsplit(base)
        if morceaux.scheme != "https" or not morceaux.netloc or morceaux.path or morceaux.query or morceaux.fragment:
            raise CommandError("--base-url doit être de la forme https://nom-du-site (https obligatoire, sans chemin).")
        return base
