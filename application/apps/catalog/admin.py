from django.contrib import admin

from apps.core.admin import AdminLectureSeule, EnLigneLectureSeule

from .models import Fournisseur, MatierePremiere, PrixPalier, Produit


class PrixPalierEnLigne(EnLigneLectureSeule):
    model = PrixPalier


@admin.register(Produit)
class ProduitAdmin(AdminLectureSeule):
    list_display = ("code", "designation", "categorie", "unite", "qte_par_palette", "prix", "seuil_min", "actif")
    list_filter = ("categorie", "actif")
    search_fields = ("code", "designation")
    inlines = [PrixPalierEnLigne]


@admin.register(MatierePremiere)
class MatierePremiereAdmin(AdminLectureSeule):
    list_display = ("designation", "unite", "stock", "seuil_min")
    filter_horizontal = ("fournisseurs",)


@admin.register(Fournisseur)
class FournisseurAdmin(AdminLectureSeule):
    """Lecture seule : les fournisseurs se saisissent dans Catalogue et prix, journalisés (F-12, Q71)."""

    list_display = ("nom", "contact")
    search_fields = ("nom",)
