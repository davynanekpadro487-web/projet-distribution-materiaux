from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("catalogue/", views.catalogue, name="catalogue"),
    path("catalogue/produits/nouveau/", views.produit_enregistrer, name="produit_nouveau"),
    path("catalogue/produits/<str:code>/", views.produit_enregistrer, name="produit_enregistrer"),
    path("catalogue/produits/<str:code>/activite/", views.produit_activite, name="produit_activite"),
    path("catalogue/matieres/nouvelle/", views.matiere_enregistrer, name="matiere_nouvelle"),
    path("catalogue/matieres/<int:pk>/", views.matiere_enregistrer, name="matiere_enregistrer"),
    path("catalogue/fournisseurs/nouveau/", views.fournisseur_enregistrer, name="fournisseur_nouveau"),
    path("catalogue/fournisseurs/<int:pk>/", views.fournisseur_enregistrer, name="fournisseur_enregistrer"),
]
