"""Écrans des devis (F-26, RG-20, RG-21) : saisie, transformation et réédition, cas d'erreur compris."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Produit
from apps.clients.models import Client
from apps.orders.models import Commande, Devis, StatutDevis

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings, client):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    client.force_login(get_user_model().objects.get(username="m.kouassi"))
    return client


def dernier_message(reponse):
    return [str(m) for m in get_messages(reponse.wsgi_request)][-1]


def saisie(client_id, produit_id="", quantite=""):
    return {
        "client": client_id,
        "ligne-TOTAL_FORMS": "1",
        "ligne-INITIAL_FORMS": "0",
        "ligne-MIN_NUM_FORMS": "1",
        "ligne-MAX_NUM_FORMS": "12",
        "ligne-0-produit": produit_id,
        "ligne-0-quantite": quantite,
    }


def test_f26_rg21_etablir_un_devis_a_l_ecran(demo):
    riviera = Client.objects.get(nom_raison="Promotion Riviera Sud")
    pvab = Produit.objects.get(code="PV-AB")
    assert demo.get(reverse("orders:devis_nouveau")).status_code == 200
    reponse = demo.post(reverse("orders:devis_nouveau"), saisie(riviera.pk, pvab.pk, "150"))
    devis = Devis.objects.get(numero="DEV-0010")
    assert reponse.status_code == 302 and reponse.url == reverse("orders:devis_detail", args=["DEV-0010"])
    assert devis.total == 900_000  # 6 500 → 6 250 (palier) → 6 000 (remise de 4 %)
    assert "valable jusqu'au 20/11" in dernier_message(reponse)


def test_f26_devis_sans_produit_refuse_avec_apercu(demo):
    riviera = Client.objects.get(nom_raison="Promotion Riviera Sud")
    reponse = demo.post(reverse("orders:devis_nouveau"), saisie(riviera.pk))
    assert reponse.status_code == 400
    assert "au moins un produit" in reponse.content.decode()
    assert reponse.context["apercu"]["total"] == 0
    assert not Devis.objects.filter(numero="DEV-0010").exists()


def test_rg20_transformation_incomplete_ou_deja_faite(demo):
    url = reverse("orders:devis_transformer", args=["DEV-0008"])
    reponse = demo.post(url, {"mode_reception": "LIVRAISON"})
    assert reponse.url == reverse("orders:devis_detail", args=["DEV-0008"])
    assert "mode de réception et le paiement" in dernier_message(reponse)
    # DEV-0009 est déjà devenu CMD-0015.
    deja = demo.post(
        reverse("orders:devis_transformer", args=["DEV-0009"]),
        {"mode_reception": "LIVRAISON", "mode_reglement": "A_LA_LIVRAISON"},
    )
    assert "déjà transformé en CMD-0015" in dernier_message(deja)
    assert Commande.objects.count() == 16


def test_rg20_reedition_au_prix_courant_a_l_ecran(demo):
    reponse = demo.post(reverse("orders:devis_reediter", args=["DEV-0007"]), {"reeditions_vues": "0"})
    assert reponse.url == reverse("orders:devis_detail", args=["DEV-0010"])
    assert "DEV-0007 réédité au prix courant : DEV-0010" in dernier_message(reponse)
    assert Devis.objects.get(numero="DEV-0010").statut == StatutDevis.ENVOYE
    # Un devis encore valable ne se réédite pas.
    encore = demo.post(reverse("orders:devis_reediter", args=["DEV-0008"]), {"reeditions_vues": "0"})
    assert encore.url == reverse("orders:devis_detail", args=["DEV-0008"])
    assert "encore valable jusqu'au 12/11" in dernier_message(encore)
    assert demo.get(reverse("orders:devis_reediter", args=["DEV-0007"])).status_code == 405
