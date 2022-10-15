from django.shortcuts import redirect
from django.contrib import messages

from md_reg.models import FICHE_PROJET_MANDAT


def delete_mandat(request,  pk, message):
    try:
        mandat = FICHE_PROJET_MANDAT.objects.get(id=pk, user=request.user)
        mandat.delete()
        messages.error(request, message)
        return redirect('index_reg')
    except FICHE_PROJET_MANDAT.DoesNotExist:
        return redirect('error-page/404_page.html') 