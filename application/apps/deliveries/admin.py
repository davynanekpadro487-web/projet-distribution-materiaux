from django.contrib import admin

from apps.core.admin import AdminLectureSeule, EnLigneLectureSeule

from .models import Camion, Chauffeur, LigneLivraison, Livraison


class LigneLivraisonEnLigne(EnLigneLectureSeule):
    model = LigneLivraison


@admin.register(Camion)
class CamionAdmin(AdminLectureSeule):
    list_display = ("immatriculation", "capacite", "disponible", "indisponible_jusqu_au")


@admin.register(Chauffeur)
class ChauffeurAdmin(AdminLectureSeule):
    list_display = ("nom", "contact", "camion", "utilisateur")


@admin.register(Livraison)
class LivraisonAdmin(AdminLectureSeule):
    list_display = ("commande", "date", "heure_prevue", "camion", "chauffeur", "statut")
    list_filter = ("statut", "camion")
    inlines = [LigneLivraisonEnLigne]
