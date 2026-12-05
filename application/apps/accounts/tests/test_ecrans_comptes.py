"""Écrans des comptes (F-02, F-03, F-06) : les cas d'erreur et les gestes de l'administratrice à l'écran."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.urls import reverse

from apps.core.roles import ADMINISTRATEUR, CLIENT, COMMERCIAL, MAGASINIER
from conftest import MOT_DE_PASSE_TEST

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(fabrique_utilisateur):
    return fabrique_utilisateur(ADMINISTRATEUR, username="a.coulibaly")


def messages_de(reponse):
    return [str(m) for m in get_messages(reponse.wsgi_request)]


def test_f06_page_mot_de_passe_oublie_sans_connexion(client):
    reponse = client.get(reverse("accounts:mot_de_passe_oublie"))
    assert reponse.status_code == 200
    assert "administrateur" in reponse.content.decode()


def test_f06_changer_son_mot_de_passe_sans_etre_deconnecte(client, fabrique_utilisateur):
    utilisateur = fabrique_utilisateur(MAGASINIER)
    client.force_login(utilisateur)
    reponse = client.get(reverse("accounts:changer_mdp"))
    assert reponse.status_code == 200 and reponse.context["oblige"] is False
    refus = client.post(
        reverse("accounts:changer_mdp"),
        {"old_password": "mauvais", "new_password1": "brique-pleine-450", "new_password2": "brique-pleine-450"},
    )
    assert refus.status_code == 200 and refus.context["form"].errors
    reponse = client.post(
        reverse("accounts:changer_mdp"),
        {"old_password": MOT_DE_PASSE_TEST, "new_password1": "brique-pleine-450", "new_password2": "brique-pleine-450"},
    )
    assert reponse.status_code == 302 and reponse.url == reverse("accounts:accueil")
    utilisateur.refresh_from_db()
    assert utilisateur.check_password("brique-pleine-450")
    assert client.get(reverse("stock:etat")).status_code == 200  # la session reste ouverte


def test_f03_filtre_de_l_equipe_par_role(client, admin, fabrique_utilisateur):
    magasinier = fabrique_utilisateur(MAGASINIER)
    fabrique_utilisateur(COMMERCIAL)
    client.force_login(admin)
    reponse = client.get(reverse("accounts:comptes"), {"role": MAGASINIER})
    assert list(reponse.context["membres"]) == [magasinier]
    assert reponse.context["role_filtre"] == MAGASINIER
    inconnu = client.get(reverse("accounts:comptes"), {"role": "Pirate"})
    assert inconnu.context["role_filtre"] == "" and inconnu.context["membres"].count() == 3


def test_f02_creation_identifiant_deja_pris_signale_sur_le_champ(client, admin, fabrique_utilisateur):
    fabrique_utilisateur(MAGASINIER, username="a.kra")
    client.force_login(admin)
    reponse = client.post(
        reverse("accounts:compte_nouveau"), {"nom_complet": "Adjoua Kra", "identifiant": "a.kra", "role": MAGASINIER}
    )
    assert reponse.status_code == 400
    assert reponse.context["form"].errors["identifiant"]
    assert reponse.context["formulaire_ouvert"] is True


def test_f02_f03_modifier_un_compte_a_l_ecran(client, admin, fabrique_utilisateur):
    paul = fabrique_utilisateur(MAGASINIER, username="p.nguessan", first_name="Paul", last_name="N'Guessan")
    fabrique_utilisateur(COMMERCIAL, username="m.kouassi")
    client.force_login(admin)
    url = reverse("accounts:compte_modifier", args=[paul.pk])
    reponse = client.get(url)
    assert reponse.status_code == 200
    assert reponse.context["form"].initial["identifiant"] == "p.nguessan"
    pris = client.post(url, {"nom_complet": "Paul N'Guessan", "identifiant": "m.kouassi", "role": MAGASINIER})
    assert pris.status_code == 400 and pris.context["form"].errors["identifiant"]
    reponse = client.post(
        url,
        {"nom_complet": "Paul N'Guessan", "identifiant": "p.nguessan", "role": COMMERCIAL, "intitule": "Commercial"},
    )
    assert reponse.status_code == 302 and reponse.url == reverse("accounts:comptes")
    paul.refresh_from_db()
    assert (paul.role, paul.intitule) == (COMMERCIAL, "Commercial")


def test_f02_un_compte_client_ne_se_modifie_pas_ici(client, admin, fabrique_utilisateur):
    compte_client = fabrique_utilisateur(CLIENT)
    client.force_login(admin)
    assert client.get(reverse("accounts:compte_modifier", args=[compte_client.pk])).status_code == 404


def test_f02_desactiver_puis_reactiver_a_l_ecran(client, admin, fabrique_utilisateur):
    paul = fabrique_utilisateur(MAGASINIER)
    client.force_login(admin)
    url_off = reverse("accounts:compte_desactiver", args=[paul.pk])
    url_on = reverse("accounts:compte_reactiver", args=[paul.pk])
    assert client.get(url_off).status_code == 405  # une action ne passe jamais par un simple lien

    reponse = client.post(url_off)
    assert reponse.url == f"{reverse('accounts:comptes')}?vue=equipe"
    assert "historique est conservé" in messages_de(reponse)[-1]
    paul.refresh_from_db()
    assert not paul.is_active
    assert "déjà désactivé" in messages_de(client.post(url_off))[-1]

    reponse = client.post(url_on)
    assert "réactivé" in messages_de(reponse)[-1]
    paul.refresh_from_db()
    assert paul.is_active
    assert "déjà actif" in messages_de(client.post(url_on))[-1]


def test_f02_retour_sur_la_vue_portail_pour_un_compte_client(client, admin, fabrique_utilisateur):
    compte_client = fabrique_utilisateur(CLIENT)
    client.force_login(admin)
    reponse = client.post(reverse("accounts:compte_desactiver", args=[compte_client.pk]))
    assert reponse.url == f"{reverse('accounts:comptes')}?vue=clients"


def test_f06_mot_de_passe_provisoire_a_l_ecran(client, admin, fabrique_utilisateur):
    paul = fabrique_utilisateur(MAGASINIER)
    client.force_login(admin)
    reponse = client.post(reverse("accounts:compte_mot_de_passe", args=[paul.pk]))
    assert reponse.status_code == 200
    paul.refresh_from_db()
    assert paul.check_password(reponse.context["mot_de_passe"]) and paul.doit_changer_mdp
    # Pour soi-même, on passe par « Changer mon mot de passe ».
    soi = client.post(reverse("accounts:compte_mot_de_passe", args=[admin.pk]))
    assert soi.status_code == 302 and "Changer mon mot de passe" in messages_de(soi)[-1]
    assert get_user_model().objects.get(pk=admin.pk).check_password(MOT_DE_PASSE_TEST)
