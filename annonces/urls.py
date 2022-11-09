from django.urls import path


from annonces import views


urlpatterns = [
    path(
        'accueil', 
        views.index_annones, 
        name="index_annones"
    ),

]