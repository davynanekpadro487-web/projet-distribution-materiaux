"""F-34 : le client corrige son contact et son adresse de livraison depuis le portail (NF-11, Q72)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.clients.models import Client
from apps.clients.services import modifier_profil
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_f34_le_client_modifie_son_contact_et_son_adresse(demo):
    utilisateur = u("kouadio.batiment")
    client = utilisateur.client
    plafond, nom = client.plafond_credit, client.nom_raison
    modifier_profil(utilisateur, client, "Jean-Marc Kouadio, 07 07 00 00 00", "  Cocody,   Riviera 3, lot 12 ")
    client.refresh_from_db()
    assert (
        client.contact == "Jean-Marc Kouadio, 07 07 00 00 00"
        and client.adresse_livraison == "Cocody, Riviera 3, lot 12"
    )
    assert client.plafond_credit == plafond and client.nom_raison == nom  # le reste ne bouge pas
    ligne = JournalAction.objects.filter(action=Action.MODIFICATION_CLIENT).first()
    assert ligne.utilisateur == utilisateur and ligne.detail.startswith("Par le client : ")
    assert "adresse :" in ligne.detail


def test_f34_champs_obligatoires(demo):
    utilisateur = u("kouadio.batiment")
    with pytest.raises(ErreurMetier, match="contact"):
        modifier_profil(utilisateur, utilisateur.client, " ", "Cocody")
    with pytest.raises(ErreurMetier, match="adresse"):
        modifier_profil(utilisateur, utilisateur.client, "07 07 00 00 00", "")


def test_f34_seulement_son_propre_profil(demo):
    utilisateur = u("kouadio.batiment")
    autre = Client.objects.exclude(pk=utilisateur.client.pk).first()
    with pytest.raises(ErreurMetier, match="propre profil"):
        modifier_profil(utilisateur, autre, "07 00 00 00 00", "Plateau")
    with pytest.raises(ErreurMetier, match="portail"):
        modifier_profil(u("m.kouassi"), utilisateur.client, "07 00 00 00 00", "Plateau")


def test_f34_ecran_mon_compte(demo, client):
    client.force_login(u("kouadio.batiment"))
    url = reverse("portal:compte")
    page = client.get(url).content.decode()
    assert "Modifier mon contact et mon adresse" in page
    page = client.get(url + "?modifier=1").content.decode()
    assert 'name="contact"' in page and 'name="adresse_livraison"' in page
    assert client.post(url, {"contact": "", "adresse_livraison": "Cocody"}).status_code == 400
    reponse = client.post(url, {"contact": "Jean-Marc Kouadio, 07 07 00 00 00", "adresse_livraison": "Cocody"})
    assert reponse.status_code == 302
    assert Client.objects.get(pk=u("kouadio.batiment").client.pk).adresse_livraison == "Cocody"


def test_f34_ecran_refuse_au_bureau(demo, client):
    client.force_login(u("m.kouassi"))
    assert client.post(reverse("portal:compte"), {"contact": "x", "adresse_livraison": "y"}).status_code == 403
