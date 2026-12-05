"""API JSON du terrain, réservée à la synchronisation hors ligne (DRF, NF-06)."""

from django.urls import path

from apps.deliveries import api as livraisons
from apps.stock import api as stock

app_name = "api"

urlpatterns = [
    path("etat/", livraisons.Etat.as_view(), name="etat"),
    path(
        "livraisons/<uuid:uuid_livraison>/confirmation/",
        livraisons.ConfirmationLivraison.as_view(),
        name="confirmation",
    ),
    path("livraisons/<uuid:uuid_livraison>/incident/", livraisons.IncidentTerrain.as_view(), name="incident"),
    path("encaissements/", livraisons.EncaissementTerrain.as_view(), name="encaissement"),
    path("sorties/", stock.SortieTerrain.as_view(), name="sortie"),
    path("casses/", stock.CasseTerrain.as_view(), name="casse"),
]
