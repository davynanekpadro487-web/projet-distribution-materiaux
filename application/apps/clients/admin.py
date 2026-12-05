from django.contrib import admin

from apps.core.admin import AdminLectureSeule

from .models import Client


@admin.register(Client)
class ClientAdmin(AdminLectureSeule):
    list_display = ("nom_raison", "type", "plafond_credit", "remise", "paiement_differe_autorise", "compte_valide")
    list_filter = ("type", "compte_valide", "paiement_differe_autorise")
    search_fields = ("nom_raison", "contact")
