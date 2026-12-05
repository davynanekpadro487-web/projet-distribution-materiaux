"""F-13 : recherche globale limitée au rôle ; paramètres modifiables par l'administrateur."""

import pytest
from django.urls import reverse

from apps.core.models import Action, JournalAction, Parametres
from apps.core.recherche import rechercher
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    from django.core.management import call_command

    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def titres(utilisateur, texte):
    return [g.titre for g in rechercher(utilisateur, texte)]


def test_f13_recherche_par_role(demo):
    from django.contrib.auth import get_user_model

    U = get_user_model().objects
    assert titres(U.get(username="m.kouassi"), "CMD-0014") == ["Commandes"]
    assert titres(U.get(username="p.nguessan"), "CMD-0014") == []
    assert titres(U.get(username="p.nguessan"), "BR-PL") == ["Produits"]
    assert "Comptes" in titres(U.get(username="a.coulibaly"), "kouassi")
    assert titres(U.get(username="s.aka"), "AB-1234") == ["Camions"]
    assert titres(U.get(username="m.kouassi"), "x") == []


def test_f13_ecran_recherche(client, demo):
    from django.contrib.auth import get_user_model

    client.force_login(get_user_model().objects.get(username="m.kouassi"))
    contenu = client.get(reverse("core:recherche"), {"q": "ébène"}).content.decode()
    assert "Ébène Construction" in contenu and "CMD-0014" in contenu


@pytest.mark.parametrize("role", [CHAUFFEUR, CLIENT])
def test_f13_recherche_absente_du_terrain_et_du_portail(client, fabrique_utilisateur, role):
    client.force_login(fabrique_utilisateur(role))
    assert client.get(reverse("core:recherche"), {"q": "BR"}).status_code == 403


def test_parametres_par_l_administrateur(client, fabrique_utilisateur):
    client.force_login(fabrique_utilisateur(ADMINISTRATEUR))
    reponse = client.post(
        reverse("core:parametres"),
        {
            "validite_devis_jours": "20",
            "seuil_ecart_inventaire": "1.5",
            "capacite_camion_palettes": "12",
            "delai_paiement_jours_defaut": "30",
            "seuil_retard_fort_jours": "15",
            "duree_invitation_jours": "7",
        },
    )
    assert reponse.status_code == 302
    assert Parametres.courants().validite_devis_jours == 20
    assert "15 → 20" in JournalAction.objects.get(action=Action.MODIFICATION_PARAMETRES).detail


@pytest.mark.parametrize("role", [GERANT, COMMERCIAL, MAGASINIER])
def test_rg22_parametres_interdits_aux_autres(client, fabrique_utilisateur, role):
    client.force_login(fabrique_utilisateur(role))
    assert client.get(reverse("core:parametres")).status_code == 403
