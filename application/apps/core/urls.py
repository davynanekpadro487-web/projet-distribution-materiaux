from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("journal/", views.journal, name="journal"),
    path("parametres/", views.parametres, name="parametres"),
    path("recherche/", views.recherche, name="recherche"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sw.js", views.service_worker, name="service_worker"),
    path("manifest.webmanifest", views.manifeste, name="manifeste"),
    path("hors-ligne/", views.hors_ligne, name="hors_ligne"),
]
