"""F-01 : connexion, déconnexion, page d'arrivée par rôle, session expirée (NF-01), portail privé (NF-02)."""

import pytest
from django.conf import settings
from django.urls import reverse

from apps.core.models import Action, JournalAction
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER
from conftest import MOT_DE_PASSE_TEST

pytestmark = pytest.mark.django_db


def test_f01_ecran_de_connexion(client):
    reponse = client.get(reverse("accounts:connexion"))
    assert reponse.status_code == 200
    contenu = reponse.content.decode()
    assert "Connexion" in contenu
    assert 'for="identifiant"' in contenu and 'for="motdepasse"' in contenu
    assert "Mot de passe oublié ?" in contenu
    assert "https://" not in contenu  # aucune ressource externe


@pytest.mark.parametrize(
    "role, page",
    [
        (GERANT, "dashboard:accueil"),
        (ADMINISTRATEUR, "accounts:comptes"),
        (COMMERCIAL, "orders:liste"),
        (MAGASINIER, "stock:etat"),
        (CHAUFFEUR, "deliveries:tournee"),
        (CLIENT, "portal:catalogue"),
    ],
)
def test_f01_chaque_role_arrive_sur_sa_page(client, fabrique_utilisateur, role, page):
    utilisateur = fabrique_utilisateur(role)
    reponse = client.post(
        reverse("accounts:connexion"), {"username": utilisateur.username, "password": MOT_DE_PASSE_TEST}, follow=True
    )
    assert reponse.redirect_chain[-1][0] == reverse(page)
    assert reponse.status_code == 200
    assert JournalAction.objects.filter(utilisateur=utilisateur, action=Action.CONNEXION).exists()


def test_f05_connexion_echouee_journalisee(client, fabrique_utilisateur):
    utilisateur = fabrique_utilisateur(GERANT)
    reponse = client.post(reverse("accounts:connexion"), {"username": utilisateur.username, "password": "faux"})
    assert reponse.status_code == 200
    assert "Identifiant ou mot de passe incorrect" in reponse.content.decode()
    ligne = JournalAction.objects.get(action=Action.CONNEXION_ECHOUEE)
    assert ligne.utilisateur is None and ligne.objet == utilisateur.username


def test_f05_deconnexion_journalisee_et_en_post_seulement(client, fabrique_utilisateur):
    utilisateur = fabrique_utilisateur(COMMERCIAL)
    client.force_login(utilisateur)
    assert client.get(reverse("accounts:deconnexion")).status_code == 405
    reponse = client.post(reverse("accounts:deconnexion"))
    assert reponse.status_code == 302
    assert JournalAction.objects.filter(utilisateur=utilisateur, action=Action.DECONNEXION).exists()
    assert client.get(reverse("orders:liste")).status_code == 302


def test_compte_sans_role(client, fabrique_utilisateur):
    client.force_login(fabrique_utilisateur())
    assert client.get(reverse("accounts:accueil")).status_code == 403


def test_nf01_session_expiree_apres_30_minutes_d_inactivite(client, fabrique_utilisateur):
    assert settings.SESSION_COOKIE_AGE == 30 * 60
    assert settings.SESSION_SAVE_EVERY_REQUEST is True
    client.force_login(fabrique_utilisateur(GERANT))
    client.get(reverse("dashboard:accueil"))
    assert client.session.get_expiry_age() == 30 * 60


def test_nf02_aucune_page_indexable(client):
    reponse = client.get(reverse("accounts:connexion"))
    assert "noindex" in reponse["X-Robots-Tag"]
    assert '<meta name="robots" content="noindex' in reponse.content.decode()
    robots = client.get("/robots.txt")
    assert robots.content.decode() == "User-agent: *\nDisallow: /\n"


def test_nf01_csrf_exige_a_la_connexion(fabrique_utilisateur):
    from django.test import Client

    navigateur = Client(enforce_csrf_checks=True)
    utilisateur = fabrique_utilisateur(GERANT)
    reponse = navigateur.post(
        reverse("accounts:connexion"), {"username": utilisateur.username, "password": MOT_DE_PASSE_TEST}
    )
    assert reponse.status_code == 403
