"""Casse et inventaire validé : ni supprimés ni modifiés (RG-06, RG-07, RG-08, audit B3).

Avant : `Casse` était un modèle ordinaire. Supprimée, son mouvement de stock restait sans explication ;
modifiée, la quantité tracée ne correspondait plus au mouvement. Un inventaire validé, qui a créé un
ajustement, pouvait être changé de même. Une correction passe par un nouveau mouvement justifié.
"""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Produit
from apps.core.exceptions import ModificationInterdite
from apps.stock.models import Casse, Inventaire
from apps.stock.services import declarer_casse, valider_inventaire

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


@pytest.fixture
def casse(demo):
    return declarer_casse(u("p.nguessan"), Produit.objects.get(code="BR-20"), "STOCKAGE", 3, "Palette renversée")


def test_rg07_b3_une_casse_ne_se_supprime_pas(casse):
    with pytest.raises(ModificationInterdite):
        casse.delete()
    with pytest.raises(ModificationInterdite):
        Casse.objects.filter(pk=casse.pk).delete()
    assert Casse.objects.filter(pk=casse.pk).exists()


def test_rg07_b3_une_casse_ne_se_modifie_pas(casse):
    casse.quantite = 30
    with pytest.raises(ModificationInterdite, match="quantite"):
        casse.save()
    with pytest.raises(ModificationInterdite):
        Casse.objects.filter(pk=casse.pk).update(quantite=30)
    casse.refresh_from_db()
    assert casse.quantite == 3


def test_rg08_b3_un_inventaire_valide_ne_se_modifie_ni_ne_se_supprime(demo):
    inventaire = Inventaire.objects.filter(valide=True).first()
    inventaire.qte_comptee += 10
    inventaire.ecart += 10
    with pytest.raises(ModificationInterdite):
        inventaire.save()
    with pytest.raises(ModificationInterdite):
        inventaire.delete()


def test_rg08_b3_le_comptage_en_cours_se_valide_toujours(demo):
    brouillon = Inventaire.objects.get(produit__code="BR-PL", valide=False)  # maquette Inventaire
    valide = valider_inventaire(u("p.nguessan"), brouillon.produit, 2260, "Casse non déclarée")
    assert valide.pk == brouillon.pk and valide.valide
