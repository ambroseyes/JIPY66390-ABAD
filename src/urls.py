from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from accounts.admin_throttle import proteger_connexion_admin

proteger_connexion_admin(admin.site)  # avant `admin.site.urls` : les routes lisent `site.login` à leur construction

from abonnements import views as abonnements_views

handler500 = 'core.erreurs.erreur_500'     # panne de Redis : 503 lisible ; le reste : la page 500 du projet (D-QA-2)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('paiements/<slug:code>/notification/', abonnements_views.paiement_notification, name='paiement_notification'),

    path('', include('abonnements.urls')),
    path('', include('accounts.urls')),
    path('', include('core.urls')),
    path('XXL-IMMO/mon-compte/', include('profils.urls')),
    path('', include('identites.urls')),
    path('', include('comptes.urls')),
    path('', include('securite.urls')),
    path('XXL-IMMO/', include('annonces.urls')),
    path('XXL-IMMO/md_reg/', include('md_reg.urls')),
    path('XXL-IMMO/md_finance/', include('md_finance.urls')),
    path('XXL-IMMO/md_locative/', include('md_locative.urls')),
    path('XXL-IMMO/md_conformite/', include('md_conformite.urls')),
    path('XXL-IMMO/md_cptable/', include('md_cptable.urls')),
    path('XXL-IMMO/md_GED/', include('md_GED.urls')),
    path('XXL-IMMO/md_extranet/', include('md_extranet.urls')),
    path('XXL-IMMO/md_etat_lieu/', include('md_etat_lieu.urls')),
    path('XXL-IMMO/md_travaux/', include('md_travaux.urls')),

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)



