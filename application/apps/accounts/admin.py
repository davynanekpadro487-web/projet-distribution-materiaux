from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.core.admin import LectureSeule

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(LectureSeule, UserAdmin):
    """Comptes créés, modifiés et désactivés par l'écran Comptes, qui journalise (F-02 à F-04, audit B2)."""

    list_display = ("username", "first_name", "last_name", "role", "is_active")
    list_filter = ("groups", "is_active")
    fieldsets = UserAdmin.fieldsets + (("AYKAN", {"fields": ("telephone",)}),)
