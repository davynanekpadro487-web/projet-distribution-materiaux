from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.Connexion.as_view(), name="connexion"),
    path("deconnexion/", views.Deconnexion.as_view(), name="deconnexion"),
    path("accueil/", views.accueil, name="accueil"),
    path("mot-de-passe-oublie/", views.mot_de_passe_oublie, name="mot_de_passe_oublie"),
    path("mot-de-passe/", views.changer_mdp, name="changer_mdp"),
    path("comptes/", views.comptes, name="comptes"),
    path("comptes/nouveau/", views.compte_nouveau, name="compte_nouveau"),
    path("comptes/<int:pk>/", views.compte_modifier, name="compte_modifier"),
    path("comptes/<int:pk>/desactiver/", views.compte_desactiver, name="compte_desactiver"),
    path("comptes/<int:pk>/reactiver/", views.compte_reactiver, name="compte_reactiver"),
    path("comptes/<int:pk>/mot-de-passe/", views.compte_mot_de_passe, name="compte_mot_de_passe"),
]
