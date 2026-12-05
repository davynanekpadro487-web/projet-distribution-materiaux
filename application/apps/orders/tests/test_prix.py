"""F-27, RG-21 : prix catalogue → palier de quantité → remise du client, détail tracé."""

from decimal import Decimal

import pytest

from apps.orders.services import detail_prix
from conftest import PrixPalierFactory, ProduitFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def pave():
    produit = ProduitFactory(code="PV-AB", prix=6500, unite="M2", qte_par_palette=12)
    PrixPalierFactory(produit=produit, qte_min=100, prix=6250)
    return produit


def test_rg21_exemple_du_jeu_de_donnees(pave):
    prix = detail_prix(pave, 150, 4)
    assert (prix.prix_unitaire, prix.prix_palier, prix.remise, prix.prix_applique) == (6500, 6250, Decimal("4"), 6000)
    assert prix.montant(150) == 900_000


def test_rg21_sous_le_palier_prix_catalogue(pave):
    assert detail_prix(pave, 99, 0).prix_applique == 6500


def test_rg21_remise_sans_palier():
    brique = ProduitFactory(prix=450)
    PrixPalierFactory(produit=brique, qte_min=5000, prix=425)
    assert detail_prix(brique, 1000, 4).prix_applique == 432
    assert detail_prix(brique, 5000, 4).prix_applique == 408
