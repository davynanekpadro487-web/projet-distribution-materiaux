"""NF-08 : sauvegarde quotidienne, rotation des anciennes, restauration protégée."""

import pytest
from django.core.management import CommandError, call_command

from apps.core.management.commands.sauvegarder import faire_tourner


def test_nf08_rotation_garde_les_plus_recentes(tmp_path):
    for jour in range(1, 6):
        (tmp_path / f"aykan-202611{jour:02d}-020000.dump").write_text("x")
    (tmp_path / "autre-fichier.txt").write_text("x")
    supprimees = faire_tourner(tmp_path, 3)
    assert supprimees == ["aykan-20261101-020000.dump", "aykan-20261102-020000.dump"]
    assert sorted(f.name for f in tmp_path.glob("aykan-*.dump"))[0] == "aykan-20261103-020000.dump"
    assert (tmp_path / "autre-fichier.txt").exists()


@pytest.mark.django_db
def test_nf08_restauration_dans_la_base_active_exige_une_confirmation(settings, tmp_path):
    settings.AYKAN_DOSSIER_SAUVEGARDES = tmp_path
    fichier = tmp_path / "aykan-20261130-020000.dump"
    fichier.write_text("x")
    base_active = settings.DATABASES["default"]["NAME"]
    with pytest.raises(CommandError, match="--confirmer"):
        call_command("restaurer", str(fichier), base=base_active)


@pytest.mark.django_db
def test_nf08_sans_sauvegarde(settings, tmp_path):
    settings.AYKAN_DOSSIER_SAUVEGARDES = tmp_path
    with pytest.raises(CommandError, match="Aucune sauvegarde"):
        call_command("restaurer")
