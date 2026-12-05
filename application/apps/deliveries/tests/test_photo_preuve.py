"""Photo du bon signé et signature : vraies images, taille limitée, redessinées sous un nom neutre (RG-12, audit A7).

Avant : le fichier envoyé à l'écran était gardé tel quel, avec son nom d'origine. Un fichier HTML ou SVG
était accepté ; servi depuis /media/, sur la même origine que l'application, il se serait ouvert comme une
page. Maintenant, toute preuve est ouverte par Pillow, refusée si ce n'est pas une image, puis redessinée
(JPEG de 1 600 px au plus pour la photo, PNG pour la signature) sous un nom tiré au hasard, sans métadonnées.
"""

import base64
import io
import os
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from PIL import Image

from apps.core.exceptions import ErreurMetier
from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.deliveries import services
from apps.deliveries.models import Livraison, StatutLivraison

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings, tmp_path):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    settings.MEDIA_ROOT = tmp_path  # les preuves enregistrées par ces essais ne vont pas dans media/
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def l12():
    return Livraison.objects.get(commande__numero="CMD-0012")


def photo_jpeg(largeur=3000, hauteur=2000, exif=False):
    """Photo de téléphone : bruit aléatoire, donc lourde comme une vraie photo."""
    image = Image.frombytes("RGB", (largeur, hauteur), os.urandom(largeur * hauteur * 3))
    tampon = io.BytesIO()
    options = {}
    if exif:
        donnees = Image.Exif()
        donnees[0x010F] = "Téléphone d'essai"  # marque de l'appareil
        options["exif"] = donnees.tobytes()
    image.save(tampon, format="JPEG", quality=90, **options)
    return tampon.getvalue()


def confirmer_a_l_ecran(client, livraison, fichier):
    ligne = livraison.lignes.get()
    return client.post(
        reverse("deliveries:confirmer", args=[livraison.uuid_client]),
        {
            f"livree-{ligne.pk}": "2500",
            "nom_receptionnaire": "Yao Konan",
            "photo": fichier,
            "montant": "750 000",
            "canal": "ESPECES",
            "uuid_client": str(uuid.uuid4()),
        },
    )


@pytest.mark.parametrize(
    "nom, contenu",
    [
        ("bon.html", b"<html><script>alert(document.cookie)</script></html>"),
        ("bon.svg", b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"></svg>'),
        ("bon.jpg", b"\xff\xd8\xff\xe0 pas vraiment une image" * 20),
    ],
)
def test_rg12_a7_fichier_qui_n_est_pas_une_image_refuse(demo, client, nom, contenu):
    client.force_login(u("i.kone"))
    livraison = l12()
    reponse = confirmer_a_l_ecran(client, livraison, SimpleUploadedFile(nom, contenu, content_type="image/jpeg"))
    assert reponse.status_code == 400 and "Photo illisible" in reponse.content.decode()
    livraison.refresh_from_db()
    assert livraison.statut == StatutLivraison.EN_COURS and not livraison.preuve


def test_rg12_a7_photo_redessinee_reduite_et_renommee(demo, client):
    client.force_login(u("i.kone"))
    livraison = l12()
    brute = photo_jpeg(exif=True)
    assert len(brute) > 3_000_000  # une vraie photo de téléphone
    reponse = confirmer_a_l_ecran(
        client, livraison, SimpleUploadedFile("IMG_2041.jpg", brute, content_type="image/jpeg")
    )
    assert reponse.status_code == 302, reponse.content.decode()[:500]
    livraison.refresh_from_db()
    nom = os.path.basename(livraison.preuve.name)
    assert nom.endswith(".jpg") and "IMG_2041" not in nom
    uuid.UUID(nom.removesuffix(".jpg"))  # nom tiré au hasard
    with Image.open(livraison.preuve.path) as gardee:
        assert gardee.format == "JPEG" and max(gardee.size) == 1600 and gardee.size == (1600, 1067)
        assert not gardee.getexif()  # ni appareil ni position
    assert livraison.preuve.size < len(brute)


def test_rg12_a7_photo_trop_lourde_refusee(demo):
    lourde = SimpleUploadedFile("bon.jpg", b"\xff\xd8" + b"0" * (services.PHOTO_OCTETS_MAX + 1))
    with pytest.raises(ErreurMetier, match="trop lourde"):
        services.preparer_photo(lourde)


def test_rg12_a7_photo_aux_dimensions_demesurees_refusee(demo):
    tampon = io.BytesIO()
    Image.new("L", (9000, 9000)).save(tampon, format="PNG")  # 81 millions de pixels, quelques Ko
    with pytest.raises(ErreurMetier, match="trop grande"):
        services.preparer_photo(SimpleUploadedFile("bon.png", tampon.getvalue()))


def test_rg12_a7_api_photo_deguisee_refusee(demo):
    client, jeton = connecte("i.kone")
    livraison = l12()
    deguisee = "data:image/jpeg;base64," + base64.b64encode(b"<html><script>alert(1)</script></html>" * 10).decode()
    saisie = {
        "uuid_client": str(livraison.uuid_client),
        "lignes": [{"id": ligne.pk, "qte_livree": ligne.qte_chargee} for ligne in livraison.lignes.all()],
        "nom_receptionnaire": "Yao Konan",
        "photo": deguisee,
    }
    reponse = poster(client, jeton, reverse("api:confirmation", args=[livraison.uuid_client]), saisie)
    assert reponse.status_code == 422 and "Photo illisible" in reponse.json()["erreur"]


def test_rg12_a7_api_photo_acceptee_et_renommee(demo):
    client, jeton = connecte("i.kone")
    livraison = l12()
    saisie = {
        "uuid_client": str(livraison.uuid_client),
        "lignes": [{"id": ligne.pk, "qte_livree": ligne.qte_chargee} for ligne in livraison.lignes.all()],
        "nom_receptionnaire": "Yao Konan",
        "photo": "data:image/jpeg;base64," + base64.b64encode(photo_jpeg(1200, 900)).decode(),
        "encaissement": {"montant": 750_000, "canal": "ESPECES", "uuid_client": str(uuid.uuid4())},
    }
    reponse = poster(client, jeton, reverse("api:confirmation", args=[livraison.uuid_client]), saisie)
    assert reponse.status_code == 201, reponse.content
    livraison.refresh_from_db()
    with Image.open(livraison.preuve.path) as gardee:
        assert gardee.format == "JPEG" and gardee.size == (1200, 900)  # déjà petite : pas agrandie


def test_rg12_a7_signature_qui_n_est_pas_un_png_refusee(demo):
    fausse = "data:image/png;base64," + base64.b64encode(b"<svg onload='alert(1)'></svg>" * 20).decode()
    with pytest.raises(ErreurMetier, match="Signature illisible"):
        services.confirmer_livraison(u("i.kone"), l12(), {}, "Yao Konan", signature=fausse)


def test_rg12_a7_signature_redessinee(demo):
    livraison = l12()
    services.confirmer_livraison(u("i.kone"), livraison, {}, "Yao Konan", signature=signature())
    livraison.refresh_from_db()
    with Image.open(livraison.signature.path) as gardee:
        assert gardee.format == "PNG" and gardee.size == (200, 80)
    assert os.path.basename(livraison.signature.name) == f"{livraison.uuid_client}.png"


def test_nf06_a2_confirmation_hors_ligne_avec_une_photo_brute_de_3_mo(demo):
    """Un téléphone qui n'a pas pu réduire la photo l'envoie telle quelle : acceptée, plus de 400 (audit A2)."""
    client, jeton = connecte("i.kone")
    livraison = l12()
    brute = photo_jpeg(3000, 2000)
    assert len(brute) > 3_000_000
    saisie = {
        "uuid_client": str(livraison.uuid_client),
        "lignes": [{"id": ligne.pk, "qte_livree": ligne.qte_chargee} for ligne in livraison.lignes.all()],
        "nom_receptionnaire": "Yao Konan",
        "photo": "data:image/jpeg;base64," + base64.b64encode(brute).decode(),
        "encaissement": {"montant": 750_000, "canal": "ESPECES", "uuid_client": str(uuid.uuid4())},
    }
    reponse = poster(client, jeton, reverse("api:confirmation", args=[livraison.uuid_client]), saisie)
    assert reponse.status_code == 201, reponse.content[:300]
    livraison.refresh_from_db()
    with Image.open(livraison.preuve.path) as gardee:
        assert max(gardee.size) == 1600
