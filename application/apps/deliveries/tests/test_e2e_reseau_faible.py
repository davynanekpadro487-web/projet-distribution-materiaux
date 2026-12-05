"""Essais de bout en bout du réseau faible (NF-06, Q58) : le téléphone se croit en ligne, le serveur ne répond pas.

Wi-Fi sans Internet, 3G qui décroche : ``navigator.onLine`` reste vrai. La saisie part en ligne avec sa clé ;
sans réponse, elle rejoint la file avec la même clé et repart seule, une seule fois.
Facultatif : il faut Playwright et ses moteurs (voir ``apps/core/tests/navigateurs.py``). Lancer avec :
    pytest -m e2e apps/deliveries/tests/test_e2e_reseau_faible.py
"""

import pytest

from apps.core.tests.navigateurs import Surveillance, connecter
from apps.deliveries.tests.test_e2e_hors_ligne import attendre, signer

pytest.importorskip("playwright.sync_api")

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True, serialized_rollback=True)]

# Un moteur par famille : Chrome au bureau, Safari d'iPhone, Chrome d'Android, Firefox sur téléphone.
APPAREILS = ["chrome-bureau", "iphone-safari", "android-chrome", "firefox-mobile"]


@pytest.fixture
def demo(settings, live_server):
    from django.core.management import call_command

    settings.AYKAN_INSTANT_DEMO = "2026-11-05T11:00"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    return live_server


def indicateur(page):
    return page.locator("[data-reseau-libelle]").inner_text()


def confirmer_cmd12(contexte, page, profil, base, l12):
    """Confirme CMD-0012 en entier, signature et paiement Wave, réseau présent (navigator.onLine vrai)."""
    page.goto(f"{base}/tournee/{l12.uuid_client}/")
    page.fill("#nom-receptionnaire", "Yao Konan")
    signer(contexte, page, profil, hors_ligne=False)
    page.fill("#id_reference", "WV-58A21K")
    assert page.input_value("#id_montant").replace(" ", "").replace(" ", "") == "750000"
    assert page.evaluate("navigator.onLine"), "le téléphone doit se croire en ligne"
    page.click("form#form-livraison button[type=submit]")
    page.wait_for_url(f"{base}/tournee/")


def verifier_une_seule_fois(l12):
    from apps.payments.models import Encaissement, Facture

    l12.refresh_from_db()
    assert l12.statut == "LIVREE" and l12.signature
    assert list(Facture.objects.filter(commande__numero="CMD-0012").values_list("numero", flat=True)) == ["FAC-0101"]
    encaissement = Encaissement.objects.get(livraison=l12)
    assert (encaissement.montant, encaissement.canal, encaissement.reference) == (750_000, "WAVE", "WV-58A21K")


@pytest.mark.parametrize("profil", APPAREILS)
def test_nf06_q58_serveur_injoignable_la_saisie_attend_puis_part_seule(demo, ouvrir, profil):
    """Wi-Fi sans Internet : la confirmation n'est pas perdue, l'indicateur le dit, la relance l'envoie."""
    from apps.deliveries.models import Livraison

    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    contexte = ouvrir(profil, service_workers="block")  # les routes ci-dessous voient alors toutes les requêtes
    page = contexte.new_page()
    surveillance = Surveillance(page)
    connecter(page, demo.url, "i.kone", "/tournee/")

    # Le serveur devient injoignable pour les envois ; les pages restent lisibles (cache sur un vrai téléphone).
    def injoignable(route):
        if route.request.method == "POST" or "/api/terrain/" in route.request.url:
            route.abort()
        else:
            route.continue_()

    contexte.route("**/*", injoignable)
    confirmer_cmd12(contexte, page, profil, demo.url, l12)
    page.locator("[data-reseau-libelle]", has_text="Réseau instable · en attente").wait_for()
    assert page.locator("[data-reseau-compte]").inner_text() == "1"
    assert page.locator(f"[data-livraison='{l12.uuid_client}'] [data-attente]").is_visible()
    l12.refresh_from_db()
    assert l12.confirmee_le is None  # rien n'est arrivé au serveur

    # Le serveur répond de nouveau, sans événement « online » : la relance périodique envoie la saisie.
    contexte.unroute("**/*", injoignable)
    assert attendre(lambda: indicateur(page) == "Synchronisé", delai=45), indicateur(page)
    verifier_une_seule_fois(l12)
    assert page.evaluate("localStorage.getItem('aykan-refusees')") is None
    # Les envois coupés exprès s'inscrivent en console ; aucune erreur JavaScript, aucune promesse rejetée.
    erreurs = [e for e in surveillance.relever() if e.startswith("JS")]
    assert not erreurs, erreurs


@pytest.mark.parametrize("profil", APPAREILS)
def test_nf06_q58_reponse_perdue_pas_de_double_encaissement(demo, ouvrir, profil):
    """Le serveur enregistre, la réponse se perd : la file renvoie la même clé, rien n'est refait."""
    from apps.core.models import SaisieHorsLigne
    from apps.deliveries.models import Livraison

    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    contexte = ouvrir(profil, service_workers="block")
    page = contexte.new_page()
    connecter(page, demo.url, "i.kone", "/tournee/")
    envois = []

    def reponse_perdue(route):
        if route.request.method == "POST" and not envois:
            envois.append(route.fetch().status)  # le serveur reçoit et enregistre la saisie...
            route.abort()  # ... mais la réponse n'arrive jamais au téléphone
        else:
            route.continue_()

    contexte.route(f"**/tournee/{l12.uuid_client}/", reponse_perdue)
    confirmer_cmd12(contexte, page, profil, demo.url, l12)
    assert envois == [200]  # réponse JSON du serveur, perdue en route
    assert attendre(lambda: indicateur(page) == "Synchronisé"), indicateur(page)
    verifier_une_seule_fois(l12)
    assert SaisieHorsLigne.objects.get(uuid_client=l12.uuid_client).resultat == "Enregistrée en ligne"
    assert page.evaluate("localStorage.getItem('aykan-refusees')") is None  # renvoi reconnu, pas refusé


@pytest.mark.parametrize("profil", APPAREILS)
def test_nf06_casse_envoyee_en_ligne_avec_sa_cle(demo, ouvrir, profil):
    """Réseau normal : la casse part en ligne avec sa clé, le message de réussite s'affiche (F-15)."""
    from apps.catalog.models import Produit
    from apps.core.models import SaisieHorsLigne
    from apps.stock.models import Casse

    page = ouvrir(profil, service_workers="block").new_page()
    surveillance = Surveillance(page)
    connecter(page, demo.url, "p.nguessan", "/stock/")
    page.goto(f"{demo.url}/stock/production/")
    page.check("input[name='casse-type'][value='STOCKAGE']")
    page.select_option("#id_casse-produit", str(Produit.objects.get(code="BR-20").pk))
    page.fill("#id_casse-quantite", "12")
    page.fill("#id_casse-motif", "Palette renversée")
    page.click("text=Déclarer la casse")
    page.locator(".ak-alerte", has_text="Casse de BR-20 déclarée").wait_for()
    assert page.url == f"{demo.url}/stock/production/"
    assert Casse.objects.filter(motif="Palette renversée", quantite=12).count() == 1
    assert SaisieHorsLigne.objects.get(nature="casse").resultat == "Enregistrée en ligne"
    assert not surveillance.relever()
