from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("tableau-de-bord/", views.accueil, name="accueil"),
    path("tableau-de-bord/ecarts/<int:pk>/", views.ecart, name="ecart"),
    path("rapports/", views.rapports, name="rapports"),
]
