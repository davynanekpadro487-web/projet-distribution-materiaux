"""Essai de bout en bout du mode hors ligne (NF-06), scénario de 11:05 du jeu de données.

Rejoué dans Chrome au bureau, dans Safari d'iPhone (WebKit), dans Chrome d'Android et sur un petit Android.
Facultatif : il faut Playwright et ses moteurs (voir ``apps/core/tests/navigateurs.py``). Lancer avec :
    pytest -m e2e apps/deliveries/tests/test_e2e_hors_ligne.py
"""

import time

import pytest

from apps.core.tests.navigateurs import MOBILES

pytest.importorskip("playwright.sync_api")

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True, serialized_rollback=True)]


@pytest.fixture
def demo(settings, live_server, tmp_path):
    from django.core.management import call_command

    settings.MEDIA_ROOT = tmp_path  # signatures et photos de ces essais hors de media/
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T11:00"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    return live_server


def attendre(condition, delai=30):
    """Attend qu'une condition soit vraie ; large délai pour un poste chargé (un essai a expiré à 15 s)."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.3)
    return False


def signer(contexte, page, profil, hors_ligne=True):
    """Trace une signature : au doigt (événements tactiles) sur Chrome d'Android, à la souris ailleurs.

    Playwright ne simule le glisser tactile que dans Chromium ; le doigt sur le vrai Safari d'iPhone
    s'essaie dans le simulateur iOS (docs/ESSAIS-APPAREILS.md). ``hors_ligne`` : état du réseau à remettre.
    """
    page.locator("#signature").evaluate("e => e.scrollIntoView({block: 'center'})")
    boite = page.locator("#signature").bounding_box()
    trace = [(20, 120), (80, 40), (150, 140), (240, 50), (300, 120)]
    if "android" in profil:
        cdp = contexte.new_cdp_session(page)
        for i, (x, y) in enumerate(trace):
            nature = "touchStart" if i == 0 else "touchMove"
            doigt = {"x": boite["x"] + x, "y": boite["y"] + y}
            cdp.send("Input.dispatchTouchEvent", {"type": nature, "touchPoints": [doigt]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        # Particularité de Chromium : une session CDP de plus dérègle la coupure simulée (navigator.onLine).
        # On la referme et on remet l'état du réseau ; un vrai téléphone n'a pas cette session.
        cdp.detach()
        contexte.set_offline(not hors_ligne)
        contexte.set_offline(hors_ligne)
    else:
        page.mouse.move(boite["x"] + trace[0][0], boite["y"] + trace[0][1])
        page.mouse.down()
        for x, y in trace[1:]:
            page.mouse.move(boite["x"] + x, boite["y"] + y, steps=5)
        page.mouse.up()
    assert page.evaluate("window.aykanSignature() !== ''"), "la signature n'a pas été tracée"


@pytest.mark.parametrize("profil", ["chrome-bureau"] + MOBILES)
def test_nf06_livraison_confirmee_sans_reseau_puis_synchronisee(demo, ouvrir, profil):
    from apps.deliveries.models import Livraison
    from apps.payments.models import Encaissement, Facture

    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    contexte = ouvrir(profil)
    page = contexte.new_page()
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))

    # Connexion et première ouverture de la tournée, réseau actif : le service worker s'installe.
    page.goto(f"{demo.url}/")
    page.fill("#identifiant", "i.kone")
    page.fill("#motdepasse", "demo-essai-2026")
    page.click("button[type=submit]")
    page.wait_for_url(f"{demo.url}/tournee/")
    page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.ready.then(() => true)")
    page.reload()  # la page est désormais contrôlée : elle demande de garder ses confirmations
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    url_confirmation = f"/tournee/{l12.uuid_client}/"
    assert attendre(
        lambda: page.evaluate(
            "u => caches.keys()"
            ".then(ks => Promise.all(ks.map(k => caches.open(k).then(c => c.match(u)))))"
            ".then(r => r.some(Boolean))",
            url_confirmation,
        )
    ), "le service worker n'a pas gardé la page de confirmation"

    # 11:05, plus de réseau : la page de confirmation vient du cache, la saisie part dans la file.
    contexte.set_offline(True)
    page.goto(f"{demo.url}{url_confirmation}")
    page.fill(f"#livree-{l12.lignes.get().pk}", "2460")
    page.select_option(f"#motif-{l12.lignes.get().pk}", "CASSE_TRANSPORT")
    page.fill("#nom-receptionnaire", "Yao Konan")
    signer(contexte, page, profil)
    # Et la photo du bon signé, prise par le téléphone : plus de 3 Mo (audit A2).
    from apps.deliveries.tests.test_photo_preuve import photo_jpeg

    brute = photo_jpeg(3000, 2000)
    assert len(brute) > 3_000_000
    page.set_input_files("#photo", files=[{"name": "IMG_2041.jpg", "mimeType": "image/jpeg", "buffer": brute}])
    page.fill("#id_reference", "WV-58A21K")
    assert page.input_value("#id_montant").replace(" ", "").replace(" ", "") == "738000"
    from apps.core.horloge import maintenant

    avant_clic = maintenant()
    page.click("form#form-livraison button[type=submit]")
    page.wait_for_url(f"{demo.url}/tournee/")
    saisie_faite = maintenant()
    assert page.locator("[data-reseau-libelle]").inner_text().startswith("Hors ligne")
    assert page.locator("[data-reseau-compte]").inner_text() == "1"
    assert page.locator(f"[data-livraison='{l12.uuid_client}'] [data-attente]").is_visible()
    # La photo a été réduite sur le téléphone avant d'entrer dans la file (1 600 px, JPEG). L'image d'essai
    # est du bruit, qui se compresse mal : on compare à l'original (7 Mo une fois en base64).
    taille_photo = page.evaluate(
        "new Promise(ok => { const r = indexedDB.open('aykan-terrain', 1); r.onsuccess = () => {"
        " const q = r.result.transaction('file').objectStore('file').getAll();"
        " q.onsuccess = () => ok(q.result[0].donnees.photo.length); }; })"
    )
    assert 10_000 < taille_photo < len(brute) // 2, taille_photo
    l12.refresh_from_db()
    assert l12.confirmee_le is None  # rien n'est arrivé au serveur

    # Le réseau revient quelques secondes plus tard : la saisie part toute seule, une seule fois.
    time.sleep(4)
    reseau_revenu = maintenant()
    contexte.set_offline(False)
    page.evaluate("window.dispatchEvent(new Event('online'))")
    assert attendre(lambda: Livraison.objects.get(pk=l12.pk).confirmee_le is not None), (
        erreurs,
        page.evaluate("localStorage.getItem('aykan-refusees')"),
    )
    assert attendre(
        lambda: page.locator("[data-reseau-libelle]").inner_text() == "Synchronisé"
    ), "l'indicateur n'est pas revenu à « Synchronisé »"
    l12.refresh_from_db()
    assert l12.statut == "LIVREE_PARTIELLEMENT" and l12.signature and l12.preuve.name.endswith(".jpg")
    # Datée à l'heure de la saisie (horloge du serveur), pas à celle du retour du réseau ni du téléphone.
    assert avant_clic <= l12.confirmee_le <= saisie_faite < reseau_revenu, (
        avant_clic,
        l12.confirmee_le,
        saisie_faite,
        reseau_revenu,
    )
    assert Facture.objects.get(commande__numero="CMD-0012").numero == "FAC-0101"
    encaissement = Encaissement.objects.get(livraison=l12)
    assert (encaissement.montant, encaissement.canal, encaissement.reference) == (738_000, "WAVE", "WV-58A21K")
    assert not erreurs, erreurs
