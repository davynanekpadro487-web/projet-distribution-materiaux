"""Tentatives de connexion limitées (NF-01, F-05, audit B1, Q65).

Avant : chaque échec était journalisé, mais rien n'empêchait d'essayer des milliers de mots de passe. Maintenant :

- 5 échecs en 15 minutes sur un identifiant le bloquent 15 minutes, même avec le bon mot de passe ;
- 20 échecs en 15 minutes depuis une même adresse la bloquent (le bureau partage une même box) ;
- une connexion réussie remet à zéro le compteur de l'identifiant ;
- la règle vaut aussi pour la connexion de l'administration Django.
"""

import pytest
from django.contrib.auth import authenticate
from django.contrib.auth.models import AnonymousUser
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse

from apps.accounts import verrou
from apps.core.models import Action, JournalAction

pytestmark = pytest.mark.django_db

MOT_DE_PASSE = "demo-essai-2026"


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = MOT_DE_PASSE
    call_command("seed_demo", verbosity=0)


def se_connecter(client, identifiant, mot_de_passe, adresse="10.0.0.1"):
    return client.post(
        reverse("accounts:connexion"), {"username": identifiant, "password": mot_de_passe}, REMOTE_ADDR=adresse
    )


def connecte(reponse):
    return reponse.status_code == 302


def test_nf01_b1_cinq_echecs_bloquent_l_identifiant_meme_avec_le_bon_mot_de_passe(demo, client):
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT):
        assert not connecte(se_connecter(client, "m.kouassi", "mauvais"))
    reponse = se_connecter(client, "m.kouassi", MOT_DE_PASSE)
    assert not connecte(reponse)
    assert "Trop de tentatives" in reponse.content.decode()
    assert JournalAction.objects.filter(
        action=Action.CONNEXION_ECHOUEE, objet="m.kouassi", detail__contains="bloquée"
    ).exists()


def test_nf01_b1_identifiant_bloque_quelle_que_soit_la_casse(demo, client):
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT):
        se_connecter(client, "M.Kouassi", "mauvais")
    assert not connecte(se_connecter(client, "m.kouassi", MOT_DE_PASSE))


def test_nf01_b1_les_autres_comptes_ne_sont_pas_bloques(demo, client):
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT):
        se_connecter(client, "m.kouassi", "mauvais")
    assert connecte(se_connecter(client, "s.aka", MOT_DE_PASSE))


def test_nf01_b1_le_verrou_tombe_apres_15_minutes(demo, client, monkeypatch):
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT):
        se_connecter(client, "m.kouassi", "mauvais")
    debut = verrou.instant()
    monkeypatch.setattr(verrou, "instant", lambda: debut + verrou.FENETRE_SECONDES + 1)
    assert connecte(se_connecter(client, "m.kouassi", MOT_DE_PASSE))


def test_nf01_b1_une_connexion_reussie_remet_le_compteur_a_zero(demo, client):
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT - 1):
        se_connecter(client, "m.kouassi", "mauvais")
    assert connecte(se_connecter(client, "m.kouassi", MOT_DE_PASSE))
    client.logout()
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT - 1):
        se_connecter(client, "m.kouassi", "mauvais")
    assert connecte(se_connecter(client, "m.kouassi", MOT_DE_PASSE))


def test_nf01_b1_vingt_echecs_depuis_une_adresse_la_bloquent(demo, client):
    for i in range(verrou.ECHECS_PAR_ADRESSE):
        se_connecter(client, f"inconnu{i}", "mauvais", adresse="10.0.0.9")
    reponse = se_connecter(client, "s.aka", MOT_DE_PASSE, adresse="10.0.0.9")
    assert not connecte(reponse) and "Trop de tentatives" in reponse.content.decode()
    assert connecte(se_connecter(client, "s.aka", MOT_DE_PASSE, adresse="10.0.0.10"))  # autre adresse


def test_nf01_b1_l_administration_django_suit_la_meme_regle(demo):
    requete = RequestFactory().post("/admin/login/", REMOTE_ADDR="10.0.0.1")
    requete.user = AnonymousUser()
    for _ in range(verrou.ECHECS_PAR_IDENTIFIANT):
        assert authenticate(requete, username="a.coulibaly", password="mauvais") is None
    assert authenticate(requete, username="a.coulibaly", password=MOT_DE_PASSE) is None


def test_nf01_b1_adresse_derriere_un_proxy_de_confiance(settings):
    requete = RequestFactory().get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="41.202.1.7, 10.1.1.1")
    settings.AYKAN_DERRIERE_PROXY = False
    assert verrou.adresse(requete) == "127.0.0.1"  # en-tête ignoré : il peut être inventé par le client
    settings.AYKAN_DERRIERE_PROXY = True
    assert verrou.adresse(requete) == "10.1.1.1"  # la dernière adresse, ajoutée par notre proxy
