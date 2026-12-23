from django.contrib.auth import views as auth_views
from django.urls import path

from accounts import reinitialisation, views, views_reacceptation
from accounts.forms import UserPasswordConfirmForm, UserPasswordResetForm
from identites.limitation import LIMITE_ENTREE, limiter

urlpatterns = [
    path('', views.accounts_login, name="accounts_login"),
    path('XXL-IMMO', views.accounts_login, name="accounts_login"),
    path('logout/', views.accounts_logout, name="accounts_logout"),
    path('XXL-IMMO/mon-compte/', views.accounts_mon_compte, name="accounts_mon_compte"),
    path('XXL-IMMO/aide/', views.aide, name="aide"),
    path('conditions-generales/nouvelle-version/', views_reacceptation.accepter, name="reacceptation_cgu"),
    path('conditions-generales/nouvelle-version/refus/', views_reacceptation.refuser, name="reacceptation_cgu_refus"),

    path(
        'creation-comptes/', 
        views.accounts_register_index, 
        name="accounts_register_index"
    ),
    path(
        'creer-comptes/particulier', 
        views.AccountsRegisterParticulier.as_view(), 
        name="accounts_register_particulier"
    ),
    path(
        'creer-comptes/pro', 
        views.AccountsRegisterPro.as_view(), 
        name="accounts_register_pro"
    ),
    path(
        'creer-comptes/entreprise', 
        views.AccountsRegisterEntrep.as_view(), 
        name="accounts_register_entrep"
    ),

    #================================================================================================================================
    #================================================================================================================================
    #===========================RÉINITIALISER LE MOT DE PASSE OU CHANGER=============================================

    path(
        'reinitialiser-mot-de-passe/',
        limiter("recuperation", LIMITE_ENTREE, champ_compte="email")(auth_views.PasswordResetView.as_view(
            template_name="reset_password/password_reset_form.html",
            form_class=UserPasswordResetForm
        )),
        name='password_reset'
    ),
    path('reinitialiser-mot-de-passe/fait/',auth_views.PasswordResetDoneView.as_view(
        template_name="reset_password/password_reset_done.html"
    ),name='password_reset_done'),
    path(
        'reinitialiser-mot-de-passe/<uidb64>/<token>/', 
        reinitialisation.ConfirmationReinitialisation.as_view(
            template_name="reset_password/password_reset_confirm.html",
            form_class=UserPasswordConfirmForm
        ), 
        name='password_reset_confirm'
    ),
    path('reinitialisation/reuissi/',auth_views.PasswordResetCompleteView.as_view(
        template_name="reset_password/password_reset_complete.html"
    ), name='password_reset_complete'),

]