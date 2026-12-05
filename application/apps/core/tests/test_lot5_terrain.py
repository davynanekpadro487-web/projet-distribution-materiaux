"""Lot 5 : barre du bas du magasinier sur téléphone (Q56) et preuves des livraisons de la démonstration (Q57)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.deliveries.models import Livraison

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


@pytest.mark.parametrize("ecran", ["stock:etat", "stock:production", "stock:sorties"])
def test_q56_barre_du_bas_du_magasinier_sur_les_ecrans_du_depot(demo, client, ecran):
    client.force_login(u("p.nguessan"))
    page = client.get(reverse(ecran)).content.decode()
    assert "ak-coque--barre-bas" in page and 'class="ak-barre-bas ak-coque__barre-bas"' in page
    barre = page.split('class="ak-barre-bas ak-coque__barre-bas"')[1].split("</nav>")[0]
    for url in ("stock:etat", "stock:inventaire", "stock:production", "stock:sorties"):
        assert f'href="{reverse(url)}"' in barre
    assert barre.count('aria-current="page"') == 1


def test_q56_quatre_entrees_aussi_sur_l_inventaire(demo, client):
    client.force_login(u("p.nguessan"))
    page = client.get(reverse("stock:inventaire")).content.decode()
    assert f'href="{reverse("stock:sorties")}"' in page.split('class="ak-barre-bas"')[1]


def test_q56_pas_de_barre_du_bas_au_bureau(demo, client):
    client.force_login(u("s.aka"))  # le gérant voit aussi l'état du stock
    page = client.get(reverse("stock:etat")).content.decode()
    assert "ak-coque__barre-bas" not in page and "ak-coque--barre-bas" not in page


def test_q56_la_barre_laterale_cede_la_place_sous_768_px():
    from django.conf import settings

    css = (settings.BASE_DIR / "static" / "aykan" / "app.css").read_text(encoding="utf-8")
    assert ".ak-coque__barre-bas { display: none; }" in css
    assert ".ak-coque--barre-bas > .ak-lateral { display: none; }" in css
    assert ".ak-coque--barre-bas .ak-coque__principal { flex: 1; }" in css  # page courte : barre au bas de l'écran


def test_q57_rg12_chaque_livraison_faite_de_la_demo_a_sa_signature(demo):
    faites = Livraison.objects.exclude(confirmee_le=None)
    assert faites.count() == 10
    assert all(livraison.signature for livraison in faites)
    numeros = {"CMD-0008", "CMD-0009", "CMD-0011"}
    assert numeros <= set(faites.values_list("commande__numero", flat=True))
    assert not Livraison.objects.filter(confirmee_le=None).exclude(signature="").exists()


def test_q57_signature_servie_par_la_vue_des_preuves(demo, client):
    livraison = Livraison.objects.get(commande__numero="CMD-0011")
    client.force_login(u("m.kouassi"))
    reponse = client.get(reverse("deliveries:preuve", args=[livraison.uuid_client, "signature"]))
    assert reponse.status_code == 200 and reponse["Content-Type"] == "image/png"
    assert b"".join(reponse.streaming_content).startswith(b"\x89PNG")
