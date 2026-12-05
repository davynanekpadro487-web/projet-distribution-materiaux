"""F-29 à F-33 : catalogue, panier, commande depuis le portail, suivi, factures (RG-14, RG-15, RG-18)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Produit
from apps.orders.models import Commande

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def connecter(client, identifiant):
    client.force_login(get_user_model().objects.get(username=identifiant))


def remplir_panier(client):
    br20, brpl = Produit.objects.get(code="BR-20"), Produit.objects.get(code="BR-PL")
    client.post(reverse("portal:panier"), {"produit": br20.pk, "quantite": "600"})
    client.post(reverse("portal:panier"), {"produit": brpl.pk, "plus": "100"})
    client.post(reverse("portal:panier"), {"produit": brpl.pk, "quantite": "400"})


def test_f29_catalogue_sans_chiffres_de_stock(demo, client):
    connecter(client, "kouadio.batiment")
    contenu = client.get(reverse("portal:catalogue")).content.decode()
    assert "Quantité limitée" in contenu and "Disponible" in contenu  # BR-PL sous le seuil
    assert "1 850" not in contenu


def test_f30_f31_commande_du_portail(demo, client):
    connecter(client, "kouadio.batiment")
    remplir_panier(client)
    reponse = client.get(reverse("portal:commande"))
    assert reponse.context["resume"]["total"] == 420_000
    reponse = client.post(
        reverse("portal:commande"),
        {
            "mode_reception": "LIVRAISON",
            "adresse_livraison": "Chantier Angré Château, villa 14",
            "date_souhaitee": "2026-11-10",
            "moment": "matin",
            "mode_reglement": "DIFFERE",
        },
    )
    assert reponse.status_code == 302 and reponse["Location"] == reverse("portal:suivi")
    commande = Commande.objects.get(numero="CMD-0017")
    assert (commande.canal, commande.statut, commande.total, commande.mode_reglement) == (
        "PORTAIL",
        "EN_ATTENTE",
        420_000,
        "DIFFERE",
    )
    assert commande.precision_souhaitee == "matin"
    assert "CMD-0017" in client.get(reverse("portal:suivi")).content.decode()


def test_rg18_compte_en_attente_ne_commande_pas(demo, client):
    connecter(client, "sci.palmiers")
    remplir_panier(client)
    reponse = client.post(reverse("portal:commande"), {"mode_reception": "RETRAIT", "mode_reglement": "A_LA_LIVRAISON"})
    assert reponse.status_code == 400 and "RG-18" in reponse.content.decode()
    assert not Commande.objects.filter(canal="PORTAIL", client__nom_raison="SCI Les Palmiers").exists()


def test_rg15_differe_absent_pour_un_particulier(demo, client):
    connecter(client, "aya.koffi")
    remplir_panier(client)
    reponse = client.post(reverse("portal:commande"), {"mode_reception": "LIVRAISON", "mode_reglement": "DIFFERE"})
    assert reponse.status_code == 400
    assert "DIFFERE" not in dict(reponse.context["form"].fields["mode_reglement"].choices)


def test_f32_suivi_et_f33_factures(demo, client):
    connecter(client, "kouadio.batiment")
    contenu = client.get(reverse("portal:suivi")).content.decode()
    assert "CMD-0010" in contenu and "Livraison prévue" in contenu
    reponse = client.get(reverse("portal:factures"))
    assert reponse.context["reste_total"] == 750_000
    assert "FAC-0091" in reponse.content.decode() and "16\u00a0jours de retard" in reponse.content.decode()


def test_portail_interdit_a_l_equipe(demo, client):
    connecter(client, "m.kouassi")
    assert client.get(reverse("portal:catalogue")).status_code == 403
