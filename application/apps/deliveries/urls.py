from django.urls import path

from . import views

app_name = "deliveries"

urlpatterns = [
    path("livraisons/", views.planification, name="planification"),
    path("camions/", views.camions, name="camions"),
    path("tournee/", views.tournee, name="tournee"),
    path("tournee/encaissements/", views.encaissements_chauffeur, name="encaissements"),
    path("tournee/profil/", views.profil, name="profil"),
    path("tournee/<uuid:uuid_livraison>/", views.confirmer, name="confirmer"),
    path("tournee/<uuid:uuid_livraison>/incident/", views.incident, name="incident"),
    path("retraits/<str:numero>/remise/", views.remise, name="remise"),
    path("livraisons/<uuid:uuid_livraison>/bon.pdf", views.bon_de_livraison, name="bon"),
    path("livraisons/<uuid:uuid_livraison>/preuve/<str:nature>/", views.preuve, name="preuve"),
]
