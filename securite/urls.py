from django.urls import path

from securite import views

app_name = "securite"

urlpatterns = [
    path("securite/mfa/enrolement/", views.enroler, name="mfa_enroler"),
    path("securite/mfa/verification/", views.verifier, name="mfa_verifier"),
    path("securite/reauthentification/", views.reauthentifier, name="reauthentifier"),
    path("securite/mfa/codes-de-secours/", views.regenerer_codes, name="codes_secours"),
]
