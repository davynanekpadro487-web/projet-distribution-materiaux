"""F-44 à F-46 : paiements différés, relances, liste de relance, factures (RG-17, RG-23)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import cloturer_commande
from apps.payments import services
from apps.payments.models import Facture, Relance, StatutFacture

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_f44_paiement_partiel_puis_total(demo):
    fac = Facture.objects.get(numero="FAC-0091")
    assert services.reste_du(fac) == 750_000
    services.enregistrer_paiement(u("m.kouassi"), fac, 500_000, "WAVE", "WV-77")
    fac.refresh_from_db()
    assert fac.statut == StatutFacture.PARTIELLE and fac.creances.get().montant_du == 250_000
    with pytest.raises(ErreurMetier, match="reste dû"):
        services.enregistrer_paiement(u("m.kouassi"), fac, 300_000)
    services.enregistrer_paiement(u("m.kouassi"), fac, 250_000, "ESPECES")
    fac.refresh_from_db()
    assert fac.statut == StatutFacture.PAYEE and fac.creances.get().montant_du == 0
    assert services.total_echu() == 2_398_000 - 750_000


def test_rg22_paiement_par_le_commercial_seulement(demo):
    with pytest.raises(ErreurMetier):
        services.enregistrer_paiement(u("s.aka"), Facture.objects.get(numero="FAC-0094"), 100_000)


def test_f46_liste_de_relance_triee_par_retard(demo, client):
    client.force_login(u("m.kouassi"))
    reponse = client.get(reverse("payments:creances"))
    ordre = [ligne["c"].facture.numero for ligne in reponse.context["lignes"]]
    assert ordre == ["FAC-0087", "FAC-0091", "FAC-0094", "FAC-0098", "FAC-0100"]
    assert reponse.context["echu"] == 2_398_000 and reponse.context["plus_ancien"]["retard"] == 24
    contenu = reponse.content.decode()
    assert "ak-badge--retard-fort" in contenu and "Paiement promis pour le samedi 7 novembre" in contenu


def test_f46_noter_une_relance(demo, client):
    client.force_login(u("m.kouassi"))
    fac = Facture.objects.get(numero="FAC-0094")
    reponse = client.post(
        reverse("payments:creances"),
        {
            "client": fac.client_id,
            "action": "relance",
            "relance-creance": fac.creances.get().pk,
            "relance-canal": "WHATSAPP",
            "relance-note": "Paiement promis lundi",
        },
    )
    assert reponse.status_code == 302
    assert Relance.objects.filter(creance__facture=fac, note="Paiement promis lundi").exists()


def test_export_csv(demo, client):
    client.force_login(u("s.aka"))
    contenu = client.get(reverse("payments:creances_export")).content.decode("utf-8-sig")
    lignes = contenu.strip().splitlines()
    assert lignes[0].startswith("Client;Facture") and lignes[1].startswith("Promotion Riviera Sud;FAC-0087")


def test_facture_visible_par_son_client_seulement(demo, client):
    client.force_login(u("kouadio.batiment"))
    assert client.get(reverse("payments:facture", args=["FAC-0091"])).status_code == 200
    assert client.get(reverse("payments:facture", args=["FAC-0087"])).status_code == 403
    client.force_login(u("m.kouassi"))
    assert "750 000" in client.get(reverse("payments:facture", args=["FAC-0091"])).content.decode()


def test_cloture_commande_differee(demo):
    commande = Commande.objects.get(numero="CMD-0011")
    cloturer_commande(u("m.kouassi"), commande)
    commande.refresh_from_db()
    assert commande.statut == StatutCommande.CLOTUREE


def test_cloture_refusee_tant_qu_un_ecart_de_caisse_est_ouvert(demo):
    """CMD-0009 : payée par le client, mais 50 000 FCFA d'écart non résolu (RG-16)."""
    with pytest.raises(ErreurMetier, match="écart"):
        cloturer_commande(u("m.kouassi"), Commande.objects.get(numero="CMD-0009"))
