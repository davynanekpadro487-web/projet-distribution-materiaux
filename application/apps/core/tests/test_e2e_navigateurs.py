"""Écrans dans Safari (WebKit), Chrome et Firefox, sur téléphone et au bureau (NF-04, NF-05, RG-21).

Facultatif (marqueur e2e) : il faut Playwright et ses moteurs (voir ``navigateurs.py``). Lancer avec :
    pytest -m e2e apps/core/tests/test_e2e_navigateurs.py
    pytest -m e2e -k iphone          # un seul appareil
"""

import pytest

from apps.core.tests.navigateurs import BUREAUX, MOBILES, Surveillance, connecter, mesurer

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True, serialized_rollback=True)]


@pytest.fixture
def demo(settings, live_server):
    from django.core.management import call_command

    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    return live_server


def terrain_et_portail():
    """Rôles qui travaillent au téléphone et leurs écrans (terrain et portail, 390 px)."""
    from apps.deliveries.models import Livraison

    l12 = Livraison.objects.get(commande__numero="CMD-0012").uuid_client
    return {
        "i.kone": ["/tournee/", f"/tournee/{l12}/", f"/tournee/{l12}/incident/", "/tournee/encaissements/"]
        + ["/tournee/profil/"],
        "p.nguessan": ["/stock/", "/stock/production/", "/stock/inventaire/", "/stock/sorties/"],
        "kouadio.batiment": ["/portail/", "/portail/commande/", "/portail/suivi/", "/portail/factures/"]
        + ["/portail/compte/"],
    }


BUREAU = {
    "s.aka": ["/tableau-de-bord/", "/accords-credit/", "/rapports/", "/journal/", "/creances/", "/stock/"],
    "a.coulibaly": ["/comptes/", "/catalogue/", "/clients/credit/", "/camions/", "/parametres/"],
    "m.kouassi": ["/commandes/", "/commandes/nouvelle/", "/commandes/CMD-0014/", "/devis/", "/devis/nouveau/"]
    + ["/clients/", "/livraisons/", "/encaissements/"],
}


def visiter(contexte, base, ecrans, mobile):
    """Connecte chaque rôle et parcourt ses écrans ; renvoie la liste des défauts relevés."""
    defauts = []
    for identifiant, urls in ecrans.items():
        page = contexte.new_page()
        surveillance = Surveillance(page)
        connecter(page, base, identifiant, urls[0])
        for url in urls:
            reponse = page.goto(f"{base}{url}")
            page.wait_for_load_state("networkidle")  # les appels de la page aboutissent avant de la quitter
            if reponse.status != 200:
                defauts.append(f"{identifiant} {url} : HTTP {reponse.status}")
            mesures = mesurer(page)
            if mesures["defilement"] > 0:
                defauts.append(f"{url} défile de {mesures['defilement']} px en largeur : {mesures['debordants']}")
            if not mesures["inter"]:
                defauts.append(f"{url} : police Inter non chargée")
            if mobile and mesures["petites"]:
                defauts.append(f"{url} cibles de moins de 44 px : {mesures['petites']}")
            defauts += [f"{url} {e}" for e in surveillance.relever()]
        page.close()
        contexte.clear_cookies()
    return defauts


@pytest.mark.parametrize("profil", MOBILES)
def test_nf04_terrain_et_portail_sur_telephone(demo, ouvrir, profil):
    """Chauffeur, magasinier et client : pas d'erreur, pas de défilement en largeur, cibles de 44 px."""
    contexte = ouvrir(profil, service_workers="block")  # le cache hors ligne a son propre essai
    defauts = visiter(contexte, demo.url, terrain_et_portail(), mobile=True)
    assert not defauts, "\n".join(defauts)


@pytest.mark.parametrize("profil", BUREAUX)
def test_nf04_ecrans_du_bureau(demo, ouvrir, profil):
    """Gérant, administratrice et commerciale au bureau (1 440 px) : chaque écran s'affiche sans erreur."""
    defauts = visiter(ouvrir(profil), demo.url, BUREAU, mobile=False)
    assert not defauts, "\n".join(defauts)


@pytest.mark.parametrize("profil", BUREAUX)
def test_rg21_apercu_du_prix_recalcule_en_direct(demo, ouvrir, profil):
    """Saisie d'une commande : l'aperçu HTMX applique le prix catalogue, puis le palier (RG-21)."""
    from apps.catalog.models import Produit
    from apps.clients.models import Client

    page = ouvrir(profil).new_page()
    surveillance = Surveillance(page)
    connecter(page, demo.url, "m.kouassi", "/commandes/")
    page.goto(f"{demo.url}/commandes/nouvelle/")
    page.select_option("#id_client", str(Client.objects.get(nom_raison="Kouadio Bâtiment").pk))
    page.select_option("#id_ligne-0-produit", str(Produit.objects.get(code="BR-20").pk))
    quantite = page.locator("#id_ligne-0-quantite")
    quantite.press_sequentially("1000")  # frappe touche par touche : déclenche hx-trigger « keyup »
    total = page.locator("#apercu .ak-total td").last
    total.filter(has_text="400 000").wait_for()  # 1 000 × 400, prix catalogue
    quantite.select_text()
    quantite.press_sequentially("5000")
    total.filter(has_text="1 875 000").wait_for()  # 5 000 × 375, palier dès 5 000
    assert "palier" in page.locator("#apercu").inner_text()
    assert not surveillance.relever()
