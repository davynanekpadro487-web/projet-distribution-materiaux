"""RG-22, RG-09 : chaque écran est gardé côté serveur ; un lien direct ne contourne pas le rôle."""

import pytest
from django.urls import reverse

from apps.core.models import Action, JournalAction
from apps.core.navigation import ECRANS, ESPACES, accueil_du_role
from apps.core.roles import (
    ADMINISTRATEUR,
    CHAUFFEUR,
    CLIENT,
    COMMERCIAL,
    GERANT,
    MAGASINIER,
    TOUS_LES_ROLES,
)
from conftest import MOT_DE_PASSE_TEST

pytestmark = pytest.mark.django_db

CAS = [(cle, role) for cle in ECRANS for role in TOUS_LES_ROLES]


@pytest.mark.parametrize("cle, role", CAS)
def test_rg22_chaque_ecran_reserve_a_ses_roles(client, fabrique_utilisateur, cle, role):
    client.force_login(fabrique_utilisateur(role))
    reponse = client.get(reverse(ECRANS[cle].url))
    attendu = 200 if role in ECRANS[cle].roles else 403
    assert reponse.status_code == attendu


@pytest.mark.parametrize("cle", list(ECRANS))
def test_ecran_anonyme_renvoie_a_la_connexion(client, cle):
    url = reverse(ECRANS[cle].url)
    reponse = client.get(url)
    assert reponse.status_code == 302
    assert reponse["Location"].startswith(reverse("accounts:connexion"))


def test_rg22_refus_d_acces_journalise(client, fabrique_utilisateur):
    magasinier = fabrique_utilisateur(MAGASINIER)
    client.force_login(magasinier)
    assert client.get(reverse("orders:liste")).status_code == 403
    ligne = JournalAction.objects.get(action=Action.ACCES_REFUSE)
    assert ligne.utilisateur == magasinier
    assert ligne.objet == reverse("orders:liste")


def test_rg09_commercial_ne_touche_pas_au_stock_ni_magasinier_aux_commandes(client, fabrique_utilisateur):
    client.force_login(fabrique_utilisateur(COMMERCIAL))
    assert client.get(reverse("stock:etat")).status_code == 403
    assert client.get(reverse("stock:production")).status_code == 403
    client.force_login(fabrique_utilisateur(MAGASINIER))
    assert client.get(reverse("orders:liste")).status_code == 403
    assert client.get(reverse("payments:encaissements")).status_code == 403


def test_utilisateur_desactive_refuse(client, fabrique_utilisateur):
    chauffeur = fabrique_utilisateur(CHAUFFEUR, is_active=False)
    assert not client.login(username=chauffeur.username, password=MOT_DE_PASSE_TEST)


@pytest.mark.parametrize(
    "role, url",
    [
        (GERANT, "dashboard:accueil"),
        (ADMINISTRATEUR, "accounts:comptes"),
        (COMMERCIAL, "orders:liste"),
        (MAGASINIER, "stock:etat"),
        (CHAUFFEUR, "deliveries:tournee"),
        (CLIENT, "portal:catalogue"),
    ],
)
def test_page_d_arrivee_par_role(role, url):
    assert accueil_du_role(role) == reverse(url)


def test_chaque_espace_ne_montre_que_des_ecrans_autorises():
    for role, espace in ESPACES.items():
        cles = [c for _, cles in espace.sections for c in cles] + list(espace.barre_bas)
        for cle in cles:
            assert role in ECRANS[cle].roles, f"{cle} affiché au rôle {role} sans y être autorisé"
