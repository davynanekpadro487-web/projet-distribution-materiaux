from django.urls import path

from . import views

app_name = "stock"

urlpatterns = [
    path("stock/", views.etat, name="etat"),
    path("stock/production/", views.production, name="production"),
    path("stock/inventaire/", views.inventaire, name="inventaire"),
    path("stock/sorties/", views.sorties, name="sorties"),
    path("stock/produits/<str:code>/", views.historique, name="historique"),
]
