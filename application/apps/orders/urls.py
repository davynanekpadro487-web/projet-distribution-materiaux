from django.urls import path

from . import views, views_devis

app_name = "orders"

urlpatterns = [
    path("commandes/", views.liste, name="liste"),
    path("commandes/nouvelle/", views.nouvelle, name="nouvelle"),
    path("commandes/apercu/", views.apercu, name="apercu"),
    path("commandes/<str:numero>/", views.detail, name="detail"),
    path("commandes/<str:numero>/modifier/", views.modifier, name="modifier"),
    path("commandes/<str:numero>/bon.pdf", views.bon_de_commande, name="bon"),
    path("commandes/<str:numero>/valider/", views.valider, name="valider"),
    path("commandes/<str:numero>/livraison-et-valider/", views.livraison_et_valider, name="livraison_et_valider"),
    path("commandes/<str:numero>/accord/", views.demander_accord, name="demander_accord"),
    path("commandes/<str:numero>/decision/", views.decision, name="decision"),
    path("commandes/<str:numero>/refuser/", views.refuser, name="refuser"),
    path("commandes/<str:numero>/annuler/", views.annuler, name="annuler"),
    path("commandes/<str:numero>/cloturer/", views.cloturer, name="cloturer"),
    path("accords-credit/", views.accords_credit, name="accords_credit"),
    path("devis/", views_devis.liste, name="devis"),
    path("devis/nouveau/", views_devis.nouveau, name="devis_nouveau"),
    path("devis/<str:numero>/", views_devis.detail, name="devis_detail"),
    path("devis/<str:numero>/transformer/", views_devis.transformer, name="devis_transformer"),
    path("devis/<str:numero>/reediter/", views_devis.reediter, name="devis_reediter"),
    path("devis/<str:numero>/pdf/", views_devis.pdf, name="devis_pdf"),
]
