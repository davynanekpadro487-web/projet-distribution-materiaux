from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("encaissements/", views.encaissements, name="encaissements"),
    path("livraisons/<uuid:uuid>/creance/", views.passer_en_creance, name="passer_en_creance"),
    path("creances/", views.creances, name="creances"),
    path("commandes/<str:numero>/paiement/", views.paiement_au_bureau, name="paiement_au_bureau"),
    path("creances/export.csv", views.creances_export, name="creances_export"),
    path("factures/<str:numero>/", views.facture, name="facture"),
    path("factures/<str:numero>/pdf/", views.facture_pdf, name="facture_pdf"),
]
