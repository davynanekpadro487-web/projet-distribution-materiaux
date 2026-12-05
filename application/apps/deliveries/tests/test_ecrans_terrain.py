"""Écrans de la planification et du chauffeur (F-11, F-36, F-38, F-40, F-41, F-42) : gestes et cas d'erreur."""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.tests.test_hors_ligne import signature
from apps.deliveries import services
from apps.deliveries.models import Camion, Livraison
from apps.orders.models import Commande
from apps.orders.services import valider_commande
from apps.payments.models import Encaissement
from apps.stock.services import enregistrer_sortie

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def livraison(numero):
    return Livraison.objects.get(commande__numero=numero)


def cmd13_livree_sans_encaissement():
    commande = Commande.objects.get(numero="CMD-0013")
    enregistrer_sortie(u("p.nguessan"), commande, {ligne.pk: ligne.quantite for ligne in commande.lignes.all()})
    services.confirmer_livraison(u("i.kone"), livraison("CMD-0013"), {}, "Aya Koffi", signature=signature())
    return livraison("CMD-0013")


def test_f36_planifier_une_commande_a_l_ecran(demo, client):
    valider_commande(u("m.kouassi"), Commande.objects.get(numero="CMD-0015"))
    client.force_login(u("m.kouassi"))
    url = reverse("deliveries:planification")
    reponse = client.get(url, {"commande": "CMD-0015"})
    assert reponse.context["choisie"]["c"].numero == "CMD-0015"
    assert reponse.context["form"].initial["camion"] == reponse.context["camions"][0]["camion"].pk
    ab5678 = Camion.objects.get(immatriculation="AB-5678-CI")  # en vidange jusqu'à 17:00
    refus = client.post(
        url,
        {"commande": "CMD-0015", "jour": "2026-11-05", "camion": ab5678.pk, "chauffeur": ab5678.chauffeurs.get().pk},
    )
    assert refus.status_code == 400 and refus.context["form"].non_field_errors()
    assert not Livraison.objects.filter(commande__numero="CMD-0015").exists()
    ab1234 = Camion.objects.get(immatriculation="AB-1234-CI")
    reponse = client.post(
        url,
        {
            "commande": "CMD-0015",
            "jour": "2026-11-06",
            "heure": "09:00",
            "camion": ab1234.pk,
            "chauffeur": ab1234.chauffeurs.get().pk,
        },
    )
    assert reponse.status_code == 302
    planifiee = livraison("CMD-0015")
    assert (planifiee.date.isoformat(), planifiee.camion) == ("2026-11-06", ab1234)


def test_f36_le_gerant_voit_la_planification_sans_planifier(demo, client):
    valider_commande(u("m.kouassi"), Commande.objects.get(numero="CMD-0015"))
    client.force_login(u("s.aka"))
    ab1234 = Camion.objects.get(immatriculation="AB-1234-CI")
    reponse = client.post(
        reverse("deliveries:planification"),
        {"commande": "CMD-0015", "jour": "2026-11-06", "camion": ab1234.pk, "chauffeur": ab1234.chauffeurs.get().pk},
    )
    assert reponse.status_code == 200 and reponse.context["commercial"] is False
    assert not Livraison.objects.filter(commande__numero="CMD-0015").exists()


def test_f11_camion_en_double_signale_sur_l_immatriculation(demo, client):
    client.force_login(u("a.coulibaly"))
    reponse = client.post(
        reverse("deliveries:camions") + "?nouveau=1", {"immatriculation": "AB-1234-CI", "capacite": "12"}
    )
    assert reponse.status_code == 400
    assert "existe déjà" in reponse.context["form"].errors["immatriculation"][0]
    assert Camion.objects.count() == 2


def test_f42_wave_sans_reference_et_rg12_sans_preuve_refuses_a_l_ecran(demo, client):
    l12 = livraison("CMD-0012")
    ligne = l12.lignes.get()
    client.force_login(u("i.kone"))
    url = reverse("deliveries:confirmer", args=[l12.uuid_client])
    saisie = {
        f"livree-{ligne.pk}": "2500",
        "nom_receptionnaire": "Yao Konan",
        "montant": "750 000",
        "canal": "WAVE",
        "uuid_client": str(uuid.uuid4()),
    }
    sans_reference = client.post(url, saisie)
    assert "Vérifiez l&#x27;encaissement" in sans_reference.content.decode()
    assert sans_reference.context["form_enc"].errors["reference"]
    sans_preuve = client.post(url, {**saisie, "reference": "WV-58A21K"})
    assert "preuve de réception est obligatoire" in sans_preuve.content.decode()
    l12.refresh_from_db()
    assert l12.confirmee_le is None and not Encaissement.objects.filter(livraison=l12).exists()


def test_f42_encaissement_saisi_apres_la_livraison_a_l_ecran(demo, client):
    l13 = cmd13_livree_sans_encaissement()
    client.force_login(u("i.kone"))
    url = reverse("deliveries:encaissements")
    reponse = client.get(url)
    assert reponse.context["form"].initial["montant"] == 202_500
    reponse = client.post(
        url,
        {"livraison": str(l13.uuid_client), "montant": "202 500", "canal": "ESPECES", "uuid_client": str(uuid.uuid4())},
    )
    assert reponse.status_code == 302
    assert Encaissement.objects.get(livraison=l13).montant == 202_500
    assert client.get(url).context["form"] is None  # plus rien à encaisser


def test_f41_bon_de_livraison_signe_et_reserve_aux_personnes_concernees(demo, client):
    l13 = cmd13_livree_sans_encaissement()
    url = reverse("deliveries:bon", args=[l13.uuid_client])
    anonyme = client.get(url)
    assert anonyme.status_code == 302 and reverse("accounts:connexion") in anonyme.url
    client.force_login(u("i.kone"))
    pdf = client.get(url)
    assert pdf["Content-Type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    client.force_login(u("aya.koffi"))
    assert client.get(url).status_code == 200  # la cliente livrée
    client.force_login(u("kouadio.batiment"))
    assert client.get(url).status_code == 403


def test_f40_signaler_un_incident_a_l_ecran(demo, client):
    l13 = livraison("CMD-0013")
    client.force_login(u("i.kone"))
    url = reverse("deliveries:incident", args=[l13.uuid_client])
    assert client.get(url).status_code == 200
    vague = client.post(url, {"nature": "AUTRE"})
    assert vague.status_code == 400 and "Décrivez l&#x27;incident" in vague.content.decode()
    reponse = client.post(url, {"nature": "CLIENT_ABSENT", "note": "Injoignable, rappel à 14 h"})
    assert reponse.status_code == 302 and reponse.url == reverse("deliveries:tournee")
    l13.refresh_from_db()
    assert l13.incident == "Client absent : Injoignable, rappel à 14 h"
    # La livraison d'un autre chauffeur n'est pas accessible.
    client.force_login(u("m.traore"))
    assert client.get(url).status_code == 404
