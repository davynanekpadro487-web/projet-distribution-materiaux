"""Essais de bout en bout : une saisie que le serveur ne sait pas traiter ne bloque plus la file (NF-06, audit A3).

Avant : une erreur 500 sur la première saisie de la file arrêtait l'envoi, et toutes les suivantes attendaient
derrière elle, sans fin. Maintenant, la saisie est réessayée, puis mise de côté au troisième échec (gardée
sur le téléphone, « à revoir avec le bureau ») ; les suivantes partent. En ligne, une erreur 500 s'affiche
sur la page au lieu de partir dans la file.
Facultatif : il faut Playwright et ses moteurs (voir ``apps/core/tests/navigateurs.py``).
"""

import pytest

from apps.core.tests.navigateurs import Surveillance, connecter
from apps.deliveries.tests.test_e2e_hors_ligne import attendre
from apps.deliveries.tests.test_e2e_reseau_faible import APPAREILS, confirmer_cmd12, indicateur

pytest.importorskip("playwright.sync_api")

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True, serialized_rollback=True)]


@pytest.fixture
def demo(settings, live_server):
    from django.core.management import call_command

    settings.AYKAN_INSTANT_DEMO = "2026-11-05T11:00"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    return live_server


# Nombre de saisies dans la file IndexedDB du téléphone.
EN_FILE = """
new Promise(ok => {
  const r = indexedDB.open('aykan-terrain', 1);
  r.onsuccess = () => {
    const q = r.result.transaction('file').objectStore('file').count();
    q.onsuccess = () => ok(q.result);
  };
})
"""


def signaler_incident(page, base, livraison):
    page.goto(f"{base}/tournee/{livraison.uuid_client}/incident/")
    page.check("input[name='nature'][value='RETARD']")
    page.fill("input[name='note']", "Bouchon à Yopougon")
    page.click("text=Signaler l'incident")
    page.wait_for_url(f"{base}/tournee/")


@pytest.mark.parametrize("profil", APPAREILS)
def test_nf06_a3_saisie_en_erreur_mise_de_cote_les_suivantes_partent(demo, ouvrir, profil):
    from apps.deliveries.models import Livraison

    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    l13 = Livraison.objects.get(commande__numero="CMD-0013")
    contexte = ouvrir(profil, service_workers="block")
    page = contexte.new_page()
    surveillance = Surveillance(page)
    connecter(page, demo.url, "i.kone", "/tournee/")

    # 1. Serveur injoignable : la confirmation de CMD-0012 puis un incident sur CMD-0013 attendent dans la file.
    def injoignable(route):
        if route.request.method == "POST" or "/api/terrain/" in route.request.url:
            route.abort()
        else:
            route.continue_()

    contexte.route("**/*", injoignable)
    confirmer_cmd12(contexte, page, profil, demo.url, l12)
    signaler_incident(page, demo.url, l13)
    assert attendre(lambda: page.locator("[data-reseau-compte]").inner_text() == "2")
    # Coupures voulues : WebKit signale les envois coupés pendant un changement de page. On ne contrôle les
    # erreurs JavaScript qu'à partir d'ici.
    surveillance.relever()

    # 2. Le serveur revient, mais plante sur la confirmation (erreur 500) ; l'incident, lui, passe.
    contexte.unroute("**/*", injoignable)
    erreurs_500 = []

    def plante(route):
        erreurs_500.append(1)
        route.fulfill(status=500, body="Erreur du serveur")

    contexte.route(f"**/api/terrain/livraisons/{l12.uuid_client}/**", plante)

    def recues():
        page.wait_for_timeout(200)  # Playwright synchrone : les routes ne tournent que pendant un appel au navigateur
        return len(erreurs_500)

    for essai in (1, 2, 3):
        page.evaluate("window.dispatchEvent(new Event('online'))")  # relance immédiate, sans attendre 15 s
        assert attendre(lambda: recues() >= essai), f"essai {essai}"
    page.locator("[data-de-cote]:not([hidden])").wait_for()
    assert "Livraison CMD-0012" in page.locator("[data-de-cote]").inner_text()
    assert attendre(lambda: indicateur(page) == "Synchronisé"), indicateur(page)  # la file n'est plus bloquée
    l13.refresh_from_db()
    l12.refresh_from_db()
    assert l13.incident.startswith("Retard") and l12.confirmee_le is None

    # 3. Le serveur est corrigé : « Réessayer » renvoie la saisie mise de côté, avec sa clé.
    contexte.unroute(f"**/api/terrain/livraisons/{l12.uuid_client}/**", plante)
    page.click("[data-reessayer]")
    page.locator("[data-de-cote]").wait_for(state="hidden")
    assert attendre(lambda: indicateur(page) == "Synchronisé"), indicateur(page)
    l12.refresh_from_db()
    assert l12.statut == "LIVREE"
    erreurs = [e for e in surveillance.relever() if e.startswith("JS")]
    assert not erreurs, erreurs


@pytest.mark.parametrize("profil", APPAREILS)
def test_nf06_a3_erreur_500_en_ligne_affichee_pas_mise_en_file(demo, ouvrir, profil):
    from apps.deliveries.models import Livraison
    from apps.deliveries.tests.test_e2e_hors_ligne import signer

    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    contexte = ouvrir(profil, service_workers="block")
    page = contexte.new_page()
    connecter(page, demo.url, "i.kone", "/tournee/")
    contexte.route(
        f"**/tournee/{l12.uuid_client}/",
        lambda route: (
            route.fulfill(status=500, body="Erreur") if route.request.method == "POST" else route.continue_()
        ),
    )
    page.goto(f"{demo.url}/tournee/{l12.uuid_client}/")
    page.fill("#nom-receptionnaire", "Yao Konan")
    signer(contexte, page, profil, hors_ligne=False)
    page.fill("#id_reference", "WV-58A21K")
    page.click("form#form-livraison button[type=submit]")
    page.locator("[data-erreur-serveur]", has_text="pas enregistrée").wait_for()
    assert page.url.endswith(f"/tournee/{l12.uuid_client}/")  # on reste sur la page, rien n'est perdu
    assert page.input_value("#nom-receptionnaire") == "Yao Konan"
    assert page.locator("form#form-livraison button[type=submit]").is_enabled()
    assert page.evaluate(EN_FILE) == 0  # rien n'est parti dans la file
