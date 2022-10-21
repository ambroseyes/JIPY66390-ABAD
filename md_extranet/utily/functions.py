from templated_mail.mail import BaseEmailMessage



def send_email_extranet(request, user):
    BaseEmailMessage(
        context={
            'username': user.extranet_infos.username,
            'password': user.extranet_infos.password,
            'url': f"{request.get_host()}/myextranet/login"
        }, 
        template_name='email/send.html').send(to=[user.email]
    )
    