from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    path("", views.catalogue, name="catalogue"),
    path("panier/", views.panier_modifier, name="panier"),
    path("commande/", views.commande, name="commande"),
    path("suivi/", views.suivi, name="suivi"),
    path("factures/", views.factures, name="factures"),
    path("compte/", views.compte, name="compte"),
    path("invitation/<str:jeton>/", views.inscription, name="inscription"),
]
