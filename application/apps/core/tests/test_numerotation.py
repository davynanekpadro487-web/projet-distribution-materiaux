"""RG-23 : numérotation dans l'ordre, sans trou ni doublon, à la suite du carnet papier."""

import pytest

from apps.core.services import fixer_sequence, prochain_numero

pytestmark = pytest.mark.django_db


def test_rg23_numeros_successifs_sans_trou():
    assert [prochain_numero("CMD") for _ in range(3)] == ["CMD-0001", "CMD-0002", "CMD-0003"]


def test_rg23_facture_suit_le_carnet_papier():
    fixer_sequence("FAC", 100)
    assert prochain_numero("FAC") == "FAC-0101"
    assert prochain_numero("FAC") == "FAC-0102"


def test_series_independantes():
    fixer_sequence("DEV", 9)
    assert prochain_numero("CMD") == "CMD-0001"
    assert prochain_numero("DEV") == "DEV-0010"
