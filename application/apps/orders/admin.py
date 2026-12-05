from django.contrib import admin

from apps.core.admin import AdminLectureSeule, EnLigneLectureSeule

from .models import Commande, Devis, LigneCommande, LigneDevis


class LigneCommandeEnLigne(EnLigneLectureSeule):
    model = LigneCommande


class LigneDevisEnLigne(EnLigneLectureSeule):
    model = LigneDevis


@admin.register(Commande)
class CommandeAdmin(AdminLectureSeule):
    list_display = ("numero", "date", "client", "total", "mode_reglement", "statut")
    list_filter = ("statut", "mode_reglement", "canal")
    search_fields = ("numero", "client__nom_raison")
    inlines = [LigneCommandeEnLigne]


@admin.register(Devis)
class DevisAdmin(AdminLectureSeule):
    list_display = ("numero", "date", "date_validite", "client", "total", "statut")
    list_filter = ("statut",)
    inlines = [LigneDevisEnLigne]
