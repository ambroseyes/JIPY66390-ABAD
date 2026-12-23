"""Réinitialisation du mot de passe : lien bâti sur un domaine de confiance, compte inactif refusé, sessions anciennes fermées."""
from django.conf import settings
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm

from accounts import liens
from accounts.jetons import GenerateurCombine
from core import sessions as sessions_utilisateur


class FormulaireReinitialisation(PasswordResetForm):
    def save(self, *args, **kwargs):
        """Le domaine vient de DOMAINE_PUBLIC (obligatoire en production, sinon hôte validé en développement) ; le lien est en https hors développement."""
        if settings.DOMAINE_PUBLIC:
            kwargs["domain_override"] = settings.DOMAINE_PUBLIC
        requete = kwargs.get("request")
        kwargs["use_https"] = True if requete is None else liens.utilise_https(requete)
        return super().save(*args, **kwargs)


class ConfirmationReinitialisation(auth_views.PasswordResetConfirmView):
    token_generator = GenerateurCombine()

    def get_user(self, uidb64):
        user = super().get_user(uidb64)
        return user if user is not None and user.is_active else None      # refuser par défaut : un compte désactivé ne se réactive pas par un ancien lien

    def form_valid(self, form):
        reponse = super().form_valid(form)
        sessions_utilisateur.fermer_toutes(form.user)                      # toute session ouverte avant le changement est supprimée du magasin
        return reponse
