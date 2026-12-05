from django.contrib import admin

from apps.core.admin import AdminLectureSeule

from .models import Creance, Encaissement, Facture, Relance


@admin.register(Facture)
class FactureAdmin(AdminLectureSeule):
    list_display = ("numero", "date", "client", "commande", "montant", "statut", "echeance")
    list_filter = ("statut",)


@admin.register(Encaissement)
class EncaissementAdmin(AdminLectureSeule):
    list_display = ("date", "montant", "canal", "chauffeur", "confirme", "montant_remis", "ecart_resolu")
    list_filter = ("canal", "confirme")


@admin.register(Creance)
class CreanceAdmin(AdminLectureSeule):
    list_display = ("facture", "client", "montant_du", "echeance", "retard")


@admin.register(Relance)
class RelanceAdmin(AdminLectureSeule):
    list_display = ("date", "creance", "canal", "note", "auteur")
