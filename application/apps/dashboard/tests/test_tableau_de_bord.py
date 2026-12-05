"""F-47, F-48, F-49, F-28 : tableau de bord, alertes, écart résolu, rapport, documents PDF, temps de réponse (NF-05)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.dashboard import services
from apps.deliveries.models import Livraison
from apps.payments.models import Encaissement

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_f47_indicateurs_du_jour_et_du_mois(demo):
    jour = services.indicateurs("jour")
    assert jour["ventes"] == 268_800 and jour["ventes_precedentes"] == 450_000 and jour["tendance_ventes"] == -40
    assert (jour["nb_en_cours"], jour["nb_a_valider"], jour["nb_accords"]) == (6, 3, 1)
    assert jour["echu"] == 2_398_000 and jour["nb_societes_echues"] == 3
    mois = services.indicateurs("mois")
    assert mois["ventes"] == 450_000 + 268_800


def test_f47_ecran_du_gerant(demo, client):
    client.force_login(u("s.aka"))
    reponse = client.get(reverse("dashboard:accueil"))
    contenu = reponse.content.decode()
    assert (
        reponse.status_code == 200 and "Écart d&#x27;encaissement" in contenu and "Accord de crédit demandé" in contenu
    )
    assert "Stock minimal atteint" in contenu and len(reponse.context["alertes"]) == 4  # dont les créances échues (Q68)
    assert client.get(reverse("dashboard:accueil"), {"periode": "semaine"}).status_code == 200


def test_rg16_le_gerant_resout_l_ecart(demo, client):
    encaissement = Encaissement.objects.get(livraison__commande__numero="CMD-0009")
    with pytest.raises(ErreurMetier, match="gérant"):
        services.resoudre_ecart(u("m.kouassi"), encaissement, "x")
    client.force_login(u("s.aka"))
    assert client.get(reverse("dashboard:ecart", args=[encaissement.pk])).status_code == 200
    reponse = client.post(reverse("dashboard:ecart", args=[encaissement.pk]), {"explication": "50 000 remis le 06/11"})
    assert reponse.status_code == 302
    assert not any(a.type == "ecart_encaissement" for a in services.alertes())
    assert JournalAction.objects.filter(action=Action.CORRECTION, objet="CMD-0009").exists()


def test_f48_casse_anormale_par_rapport_a_la_semaine_precedente(demo):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from apps.catalog.models import Produit
    from apps.stock.models import Casse, MouvementStock

    br20 = Produit.objects.get(code="BR-20")
    semaine_passee = datetime(2026, 10, 28, 8, 0, tzinfo=ZoneInfo("Africa/Abidjan"))
    MouvementStock.objects.create(
        produit=br20, type="PRODUCTION", quantite=9900, date=semaine_passee, auteur=u("p.nguessan"), motif="Production"
    )
    Casse.objects.create(
        produit=br20, type="PRODUCTION", quantite=100, date=semaine_passee, auteur=u("p.nguessan"), motif="Démoulage"
    )
    anormale = services.casse_anormale()
    assert anormale and anormale["precedent"] == 1.0


def test_f49_f50_rapport_du_mois(demo, client):
    from apps.dashboard.rapports import rapport_mensuel

    rapport = rapport_mensuel(2026, 10)
    assert rapport["total"] == 650_000 and rapport["clients"][0]["nom"] == "Ébène Construction"
    assert [e["mois"] for e in rapport["evolution"]][-1] == "oct. 2026" and len(rapport["evolution"]) == 6
    client.force_login(u("s.aka"))
    assert client.get(reverse("dashboard:rapports"), {"mois": "2026-09"}).status_code == 200
    pdf = client.get(reverse("dashboard:rapports"), {"mois": "2026-09", "format": "pdf"})
    assert pdf.content.startswith(b"%PDF")
    csv = client.get(reverse("dashboard:rapports"), {"mois": "2026-09", "format": "csv"}).content.decode("utf-8-sig")
    assert csv.startswith("Produit;Désignation") and "BR-15" in csv


def test_f28_f41_documents_pdf_et_droits(demo, client):
    client.force_login(u("kouadio.batiment"))
    assert client.get(reverse("payments:facture_pdf", args=["FAC-0091"])).content.startswith(b"%PDF")
    assert client.get(reverse("orders:bon", args=["CMD-0010"])).status_code == 200
    assert client.get(reverse("orders:bon", args=["CMD-0014"])).status_code == 403
    l11 = Livraison.objects.get(commande__numero="CMD-0011")
    client.force_login(u("i.kone"))
    assert client.get(reverse("deliveries:bon", args=[l11.uuid_client])).content.startswith(b"%PDF")
    client.force_login(u("m.traore"))
    assert client.get(reverse("deliveries:bon", args=[l11.uuid_client])).status_code == 403


def test_nf05_chaque_ecran_repond_en_moins_d_une_seconde(demo, client):
    """NF-05 demande moins de 3 secondes : le serveur doit en prendre une petite part sur le jeu de démonstration."""
    import time

    from apps.core.navigation import ECRANS
    from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER

    comptes = {
        GERANT: "s.aka",
        ADMINISTRATEUR: "a.coulibaly",
        COMMERCIAL: "m.kouassi",
        MAGASINIER: "p.nguessan",
        CHAUFFEUR: "i.kone",
        CLIENT: "kouadio.batiment",
    }
    lents = []
    for cle, ecran in ECRANS.items():
        client.force_login(u(comptes[ecran.roles[0]]))
        debut = time.perf_counter()
        reponse = client.get(reverse(ecran.url))
        duree = time.perf_counter() - debut
        assert reponse.status_code == 200, cle
        if duree > 1:
            lents.append((cle, round(duree, 2)))
    client.force_login(u("kouadio.batiment"))
    debut = time.perf_counter()
    assert client.get(reverse("payments:facture_pdf", args=["FAC-0091"])).status_code == 200
    assert time.perf_counter() - debut < 2, "PDF de facture trop lent"
    assert not lents, lents
