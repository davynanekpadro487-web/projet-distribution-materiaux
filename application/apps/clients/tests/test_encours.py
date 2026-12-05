"""RG-15 : encours = créances en cours ; plafond dépassé si encours + commande > plafond."""

import pytest

from apps.clients.services import depasse_plafond, encours
from apps.core.horloge import maintenant
from apps.payments.models import Creance, Facture
from conftest import ClientFactory

pytestmark = pytest.mark.django_db


def creance(client, numero, reste):
    facture = Facture.objects.create(numero=numero, montant=max(reste, 1), date=maintenant().date(), client=client)
    return Creance.objects.create(facture=facture, client=client, montant_du=reste, echeance=maintenant().date())


def test_encours_somme_des_restes_dus():
    client = ClientFactory(plafond_credit=2_000_000)
    autre = ClientFactory()
    creance(client, "FAC-0087", 1_248_000)
    creance(client, "FAC-0100", 268_800)
    creance(client, "FAC-0050", 0)
    creance(autre, "FAC-0094", 400_000)
    assert encours(client) == 1_516_800


def test_rg15_plafond_depasse():
    client = ClientFactory(plafond_credit=2_000_000)
    creance(client, "FAC-0098", 650_000)
    assert depasse_plafond(client, 1_950_000)
    assert not depasse_plafond(client, 1_350_000)
