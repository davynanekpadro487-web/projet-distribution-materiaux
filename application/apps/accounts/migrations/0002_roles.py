"""Crée les six rôles d'AYKAN Gestion sous forme de groupes Django (F-03)."""

from django.db import migrations

ROLES = ["Gérant", "Administrateur", "Commercial", "Magasinier", "Chauffeur", "Client"]


def creer_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for nom in ROLES:
        Group.objects.get_or_create(name=nom)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(creer_roles, migrations.RunPython.noop)]
