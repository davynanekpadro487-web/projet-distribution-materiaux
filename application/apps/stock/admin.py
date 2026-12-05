from django.contrib import admin

from apps.core.admin import AdminLectureSeule

from .models import Casse, Inventaire, MouvementStock


@admin.register(MouvementStock)
class MouvementStockAdmin(AdminLectureSeule):
    list_display = ("date", "produit", "type", "quantite", "commande", "auteur", "motif")
    list_filter = ("type", "produit")
    date_hierarchy = "date"


@admin.register(Casse)
class CasseAdmin(AdminLectureSeule):
    list_display = ("date", "produit", "type", "quantite", "motif", "auteur")
    list_filter = ("type", "produit")


@admin.register(Inventaire)
class InventaireAdmin(AdminLectureSeule):
    list_display = ("date", "produit", "qte_theorique", "qte_comptee", "ecart", "valide")
    list_filter = ("valide", "produit")
