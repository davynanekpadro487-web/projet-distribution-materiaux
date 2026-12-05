"""NF-06 : synchronisation des saisies du terrain, dans l'ordre, sans doublon, avec l'heure du téléphone."""

import base64
import io
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from PIL import Image, ImageDraw

from apps.catalog.models import Produit
from apps.core.models import SaisieHorsLigne
from apps.deliveries.models import Livraison
from apps.orders.models import Commande
from apps.payments.models import Encaissement, Facture
from apps.stock.models import Casse
from apps.stock.services import stock_physique

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def connecte(identifiant):
    """Client avec contrôle CSRF, comme le navigateur du téléphone."""
    client = Client(enforce_csrf_checks=True)
    client.force_login(get_user_model().objects.get(username=identifiant))
    jeton = client.get(reverse("api:etat")).json()["csrf"]
    return client, jeton


def poster(client, jeton, url, donnees):
    return client.post(url, donnees, content_type="application/json", HTTP_X_CSRFTOKEN=jeton)


def signature():
    image = Image.new("RGB", (200, 80), "white")
    ImageDraw.Draw(image).line([(10, 60), (60, 20), (120, 65), (190, 15)], fill="black", width=3)
    tampon = io.BytesIO()
    image.save(tampon, format="PNG")
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()


def test_nf06_livraison_hors_ligne_de_11h05_synchronisee_une_seule_fois(demo, settings):
    """CMD-0012 confirmée hors ligne à 11:05, envoyée au retour du réseau, puis renvoyée (jeu de données)."""
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T11:20"  # le réseau revient à 11:20
    client, jeton = connecte("i.kone")
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    ligne = l12.lignes.get()
    saisie = {
        "uuid_client": str(l12.uuid_client),
        "saisie_le": "2026-11-05T11:05:00+00:00",
        "lignes": [{"id": ligne.pk, "qte_livree": 2460, "motif": "CASSE_TRANSPORT"}],
        "nom_receptionnaire": "Yao Konan",
        "signature": signature(),
        "encaissement": {
            "montant": 738000,
            "canal": "WAVE",
            "reference": "WV-58A21K",
            "uuid_client": str(uuid.uuid4()),
        },
    }
    url = reverse("api:confirmation", args=[l12.uuid_client])
    reponse = poster(client, jeton, url, saisie)
    assert reponse.status_code == 201, reponse.content
    l12.refresh_from_db()
    assert l12.confirmee_le.strftime("%H:%M") == "11:05"  # l'heure du téléphone, pas celle de l'envoi
    assert Facture.objects.get(commande__numero="CMD-0012").numero == "FAC-0101"
    assert Encaissement.objects.get(livraison=l12).date.strftime("%H:%M") == "11:05"
    # Renvoi après une coupure pendant l'envoi : rien n'est refait.
    second = poster(client, jeton, url, saisie)
    assert second.status_code == 200 and second.json()["statut"] == "deja_recue"
    assert (
        Encaissement.objects.filter(livraison=l12).count() == 1
        and Facture.objects.filter(numero="FAC-0102").count() == 0
    )
    assert stock_physique(Produit.objects.get(code="BR-15")) == 5380


def test_nf06_saisie_refusee_par_une_regle(demo):
    client, jeton = connecte("i.kone")
    l13 = Livraison.objects.get(commande__numero="CMD-0013")  # pas encore chargée
    reponse = poster(
        client,
        jeton,
        reverse("api:confirmation", args=[l13.uuid_client]),
        {
            "uuid_client": str(l13.uuid_client),
            "lignes": [],
            "nom_receptionnaire": "Aya Koffi",
            "signature": signature(),
        },
    )
    assert reponse.status_code == 422 and "pas encore chargée" in reponse.json()["erreur"]
    assert not SaisieHorsLigne.objects.exists()


def test_nf06_sortie_et_casse_du_magasinier_dans_l_ordre(demo):
    client, jeton = connecte("p.nguessan")
    commande = Commande.objects.get(numero="CMD-0013")
    sortie = {
        "uuid_client": str(uuid.uuid4()),
        "saisie_le": "2026-11-05T11:30:00+00:00",
        "commande": "CMD-0013",
        "quantites": {str(ligne.pk): ligne.quantite for ligne in commande.lignes.all()},
    }
    assert poster(client, jeton, reverse("api:sortie"), sortie).status_code == 201
    assert poster(client, jeton, reverse("api:sortie"), sortie).status_code == 200
    commande.refresh_from_db()
    assert commande.statut == "EN_LIVRAISON" and stock_physique(Produit.objects.get(code="BR-PL")) == 1850
    casse = {
        "uuid_client": str(uuid.uuid4()),
        "produit": Produit.objects.get(code="BR-20").pk,
        "type": "STOCKAGE",
        "quantite": 12,
        "motif": "Palette renversée",
    }
    assert poster(client, jeton, reverse("api:casse"), casse).status_code == 201
    assert Casse.objects.filter(motif="Palette renversée", quantite=12).count() == 1


def test_nf06_roles_et_csrf(demo):
    commercial = Client()
    commercial.force_login(get_user_model().objects.get(username="m.kouassi"))
    assert commercial.get(reverse("api:etat")).status_code == 403
    chauffeur = Client(enforce_csrf_checks=True)
    chauffeur.force_login(get_user_model().objects.get(username="i.kone"))
    sans_jeton = chauffeur.post(
        reverse("api:encaissement"), {"uuid_client": str(uuid.uuid4())}, content_type="application/json"
    )
    assert sans_jeton.status_code == 403  # CSRF exigé, même pour l'API
    client, jeton = connecte("i.kone")
    assert poster(client, jeton, reverse("api:casse"), {"uuid_client": str(uuid.uuid4())}).status_code == 403


def test_nf06_session_expiree_refusee(demo):
    reponse = Client().get(reverse("api:etat"))
    assert reponse.status_code == 403


def test_service_worker_et_manifeste(client):
    reponse = client.get("/sw.js")
    assert reponse.status_code == 200 and reponse["Service-Worker-Allowed"] == "/"
    contenu = reponse.content.decode()
    assert "inter-latin-wght-normal.woff2" in contenu and "/hors-ligne/" in contenu
    assert client.get("/manifest.webmanifest").json()["short_name"] == "AYKAN"
    assert client.get("/hors-ligne/").status_code == 200


def test_nf06_pages_gardees_retrouvees_malgre_vary(client):
    """Les pages portent « Vary: Accept-Language, Cookie » ; le cache hors ligne doit les retrouver quand même.

    Défaut trouvé dans WebKit et Chromium (docs/ESSAIS-APPAREILS.md) : une navigation qui annonçait sa langue
    ne retrouvait pas la page de confirmation gardée à l'avance sous sa seule adresse.
    """
    page = client.get("/hors-ligne/")
    assert "Accept-Language" in page["Vary"]
    assert "caches.match(req, { ignoreVary: true })" in client.get("/sw.js").content.decode()


def test_nf06_nouvelle_version_du_cache_prise_au_serveur(client):
    """Une nouvelle version de l'app shell ignore le cache HTTP du navigateur (lot 5 : app.css périmé en essai)."""
    contenu = client.get("/sw.js").content.decode()
    assert 'new Request(u, { cache: "reload" })' in contenu and "c.addAll(requetes)" in contenu


def test_nf04_pas_de_demande_de_favicon_en_404(client):
    """Pas de logo (design) : une icône vide évite la demande de /favicon.ico à chaque première visite."""
    assert '<link rel="icon" href="data:,">' in client.get("/").content.decode()


def test_formulaires_du_terrain_branches_sur_l_api(demo):
    client = Client()
    client.force_login(get_user_model().objects.get(username="i.kone"))
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    contenu = client.get(reverse("deliveries:confirmer", args=[l12.uuid_client])).content.decode()
    assert f'data-hors-ligne="{reverse("api:confirmation", args=[l12.uuid_client])}"' in contenu
    assert "data-reseau" in contenu and "hors-ligne.js" in contenu


def test_nf06_tournee_met_en_cache_les_encaissements_par_un_vrai_lien(demo):
    """Le lien caché vers les Encaissements est dans la page, pas dans le titre de l'onglet (NF-06)."""
    client = Client()
    client.force_login(get_user_model().objects.get(username="i.kone"))
    contenu = client.get(reverse("deliveries:tournee")).content.decode()
    assert "<title>Tournée du jour · AYKAN</title>" in contenu
    principal = contenu.split('<main id="contenu"', 1)[1]
    assert f'<a href="{reverse("deliveries:encaissements")}" data-a-garder hidden>' in principal


def test_nf06_etat_donne_l_heure_du_serveur_pour_recaler_le_telephone(demo):
    """La saisie hors ligne est datée à l'heure du serveur, même si le téléphone n'est pas à l'heure."""
    from datetime import datetime

    from apps.core.horloge import maintenant

    chauffeur = Client()
    chauffeur.force_login(get_user_model().objects.get(username="i.kone"))
    heure = datetime.fromisoformat(chauffeur.get(reverse("api:etat")).json()["maintenant"])
    assert abs((heure - maintenant()).total_seconds()) < 5
    assert heure.date().isoformat() == "2026-11-05"  # horloge de démonstration, pas la date du poste
