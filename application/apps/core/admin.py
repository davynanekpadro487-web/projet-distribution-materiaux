from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.models import Group

from .models import JournalAction, Parametres, Sequence


class LectureSeule:
    """Consultation seulement : ni ajout, ni modification, ni suppression (RG-07, audit B2).

    Les données métier se modifient par les écrans, qui appliquent les règles et journalisent (F-05).
    L'administration Django sert à consulter.
    """

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class AdminLectureSeule(LectureSeule, admin.ModelAdmin):
    """Modèle consultable seulement dans l'administration (RG-07, audit B2)."""


class EnLigneLectureSeule(LectureSeule, admin.TabularInline):
    """Lignes (de commande, de devis, de livraison…) consultables seulement (audit B2)."""

    extra = 0


@admin.register(JournalAction)
class JournalActionAdmin(AdminLectureSeule):
    list_display = ("date", "utilisateur", "action", "objet")
    list_filter = ("action",)
    search_fields = ("objet", "detail", "utilisateur__username")
    date_hierarchy = "date"


@admin.register(Parametres)
class ParametresAdmin(AdminLectureSeule):
    """Modifiés par l'écran Seuils et alertes, qui journalise (F-13)."""


@admin.register(Sequence)
class SequenceAdmin(AdminLectureSeule):
    list_display = ("prefixe", "dernier")


# Les groupes sont les rôles (RG-09) : les renommer ou changer leurs droits casserait la séparation des tâches.
admin.site.unregister(Group)


@admin.register(Group)
class GroupeAdmin(LectureSeule, GroupAdmin):
    pass
