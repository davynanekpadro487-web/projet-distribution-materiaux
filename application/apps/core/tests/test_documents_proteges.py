"""Preuves de livraison et documents : servis par Django, après contrôle de l'accès (NF-02, RG-12, audit A8, B8).

A8 : la signature et la photo du bon étaient des liens vers ``/media/``, servis par Django avec ``DEBUG``
seulement. En production, 404 ; servis par le serveur web, ils seraient publics, et le nom de la signature
est prévisible. Ils passent maintenant par une vue qui applique la règle des documents (bureau, client
concerné, chauffeur de la livraison).

B8 : les documents (bon de commande, bon de livraison, facture) cherchaient l'objet avant de vérifier la
connexion : un anonyme apprenait si un numéro existait (404 ou connexion). Un refus n'était pas journalisé.
"""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse

from apps.core.models import Action, JournalAction
from apps.core.tests.test_hors_ligne import signature
from apps.deliveries import services
from apps.deliveries.models import Livraison
from apps.deliveries.tests.test_photo_preuve import photo_jpeg

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings, tmp_path):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    settings.MEDIA_ROOT = tmp_path
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


@pytest.fixture
def l12(demo):
    """CMD-0012 livrée avec signature et photo du bon signé."""
    livraison = Livraison.objects.get(commande__numero="CMD-0012")
    photo = SimpleUploadedFile("bon.jpg", photo_jpeg(800, 600), content_type="image/jpeg")
    services.confirmer_livraison(u("i.kone"), livraison, {}, "Yao Konan", signature=signature(), photo=photo)
    livraison.refresh_from_db()
    return livraison


def url(livraison, nature):
    return reverse("deliveries:preuve", args=[livraison.uuid_client, nature])


def refus_journalise(identifiant, chemin):
    return JournalAction.objects.filter(
        action=Action.ACCES_REFUSE, utilisateur__username=identifiant, objet=chemin
    ).exists()


@pytest.mark.parametrize("identifiant", ["m.kouassi", "s.aka", "a.coulibaly", "i.kone"])
def test_a8_preuves_servies_au_bureau_et_au_chauffeur_de_la_livraison(l12, client, identifiant):
    client.force_login(u(identifiant))
    reponse = client.get(url(l12, "signature"))
    assert reponse.status_code == 200 and reponse["Content-Type"] == "image/png"
    assert b"".join(reponse.streaming_content).startswith(b"\x89PNG")
    assert "private" in reponse["Cache-Control"]
    reponse = client.get(url(l12, "photo"))
    assert reponse.status_code == 200 and reponse["Content-Type"] == "image/jpeg"
    assert b"".join(reponse.streaming_content).startswith(b"\xff\xd8")


@pytest.mark.parametrize("identifiant", ["m.traore", "p.nguessan", "kouadio.batiment"])
def test_a8_rg22_preuves_refusees_aux_autres_et_journalisees(l12, client, identifiant):
    client.force_login(u(identifiant))
    chemin = url(l12, "signature")
    assert client.get(chemin).status_code == 403
    assert refus_journalise(identifiant, chemin)


def test_a8_anonyme_renvoye_a_la_connexion(l12, client):
    reponse = client.get(url(l12, "photo"))
    assert reponse.status_code == 302 and reponse.url.startswith(reverse("accounts:connexion") + "?next=")


def test_a8_preuve_absente_ou_nature_inconnue_404(demo, client):
    client.force_login(u("m.kouassi"))
    livraison = Livraison.objects.get(commande__numero="CMD-0012")  # pas encore confirmée
    assert client.get(url(livraison, "signature")).status_code == 404
    assert client.get(reverse("deliveries:preuve", args=[livraison.uuid_client, "fichier"])).status_code == 404


def test_a8_la_fiche_commande_pointe_vers_la_vue_protegee(l12, client):
    client.force_login(u("m.kouassi"))
    page = client.get(reverse("orders:detail", args=["CMD-0012"])).content.decode()
    assert url(l12, "signature") in page and url(l12, "photo") in page
    assert "/media/" not in page


def test_a8_media_n_est_plus_servi_directement(l12, client, settings):
    client.force_login(u("m.kouassi"))
    assert client.get(f"/{settings.MEDIA_URL}{l12.signature.name}").status_code == 404


@pytest.mark.parametrize(
    "chemin",
    [
        lambda: reverse("orders:bon", args=["CMD-9999"]),
        lambda: reverse("payments:facture_pdf", args=["FAC-9999"]),
        lambda: reverse("payments:facture", args=["FAC-9999"]),
        lambda: reverse("deliveries:bon", args=[uuid.uuid4()]),
        lambda: reverse("deliveries:preuve", args=[uuid.uuid4(), "photo"]),
    ],
)
def test_b8_anonyme_n_apprend_pas_si_un_document_existe(demo, client, chemin):
    reponse = client.get(chemin())
    assert reponse.status_code == 302 and reponse.url.startswith(reverse("accounts:connexion") + "?next=")


@pytest.mark.parametrize(
    "chemin",
    [
        lambda: reverse("orders:bon", args=["CMD-0012"]),
        lambda: reverse("deliveries:bon", args=[Livraison.objects.get(commande__numero="CMD-0012").uuid_client]),
    ],
)
def test_b8_refus_d_un_document_journalise(demo, client, chemin):
    client.force_login(u("kouadio.batiment"))  # CMD-0012 est à Lagune Construction
    adresse = chemin()
    assert client.get(adresse).status_code == 403
    assert refus_journalise("kouadio.batiment", adresse)


def test_b8_refus_d_une_facture_journalise(l12, client):
    from apps.payments.models import Facture

    facture = Facture.objects.get(commande__numero="CMD-0012")
    client.force_login(u("kouadio.batiment"))
    adresse = reverse("payments:facture_pdf", args=[facture.numero])
    assert client.get(adresse).status_code == 403
    assert refus_journalise("kouadio.batiment", adresse)
