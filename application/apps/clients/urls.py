from django.urls import path

from . import views

app_name = "clients"

urlpatterns = [
    path("clients/", views.liste, name="liste"),
    path("clients/nouveau/", views.nouveau, name="nouveau"),
    path("clients/invitations/", views.invitations, name="invitations"),
    path("clients/credit/", views.credit, name="credit"),
    path("clients/credit/<int:pk>/", views.credit_modifier, name="credit_modifier"),
    path("clients/<int:pk>/", views.fiche, name="fiche"),
    path("clients/<int:pk>/valider/", views.valider, name="valider"),
    path("clients/<int:pk>/mot-de-passe/", views.mot_de_passe, name="mot_de_passe"),
]
