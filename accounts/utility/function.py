from templated_mail.mail import BaseEmailMessage
from django.conf import settings



def send_email_login(request, user):
    BaseEmailMessage(
        context={
            'url': f"{request.get_host()}/XXL-IMMO"
        }, 
        template_name='email-login/send-login.html').send(to=[user.email]
    )