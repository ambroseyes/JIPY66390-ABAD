from django.conf import settings
from django.core.mail import send_mail
from templated_mail.mail import BaseEmailMessage

SUJET_ADRESSE_CONNUE = "XXL-IMMO : une inscription a été demandée avec votre adresse"
CORPS_ADRESSE_CONNUE = (
    "Bonjour,\n\nQuelqu'un a demandé la création d'un compte XXL-IMMO avec cette adresse e-mail, qui est déjà associée à un compte.\n"
    "Aucun compte n'a été créé ou modifié, et votre mot de passe est inchangé.\n\n"
    "Si c'est vous, connectez-vous avec votre méthode habituelle, ou utilisez « Mot de passe oublié » depuis la page de connexion.\n"
    "Si ce n'est pas vous, vous pouvez ignorer ce message.\n"
)


def send_email_login(request, user):
    BaseEmailMessage(
        context={
            'url': f"{request.get_host()}/XXL-IMMO"
        }, 
        template_name='email-login/send-login.html').send(to=[user.email]
    )


def envoyer_information_adresse_connue(adresse):
    """Informe le titulaire d'un compte existant qu'une inscription a été tentée avec son adresse : texte seul, sans lien de connexion."""
    send_mail(SUJET_ADRESSE_CONNUE, CORPS_ADRESSE_CONNUE, settings.DEFAULT_FROM_EMAIL, [adresse])
