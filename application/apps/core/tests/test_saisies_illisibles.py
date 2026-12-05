"""Saisies du terrain trop longues ou illisibles : refusées avec un message (422), jamais une erreur 500 (NF-06).

Audit A3 : un nom de 130 caractères ou une référence Wave de 70 caractères faisaient échouer PostgreSQL, donc
une erreur 500. Le téléphone gardait alors la saisie en tête de file et la renvoyait sans fin, bloquant
toutes les suivantes. Une donnée qui ne peut pas être enregistrée est désormais refusée par une règle,
avec un message clair, comme les autres refus.
"""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.core.models import SaisieHorsLigne
from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.deliveries import services
from apps.deliveries.models import Livraison, StatutLivraison
from apps.payments.models import Encaissement
from apps.stock.models import Casse
from apps.stock.services import declarer_casse

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def l12():
    return Livraison.objects.get(commande__numero="CMD-0012")


def confirmation(livraison, **modifs):
    donnees = {
        "uuid_client": str(livraison.uuid_client),
        "lignes": [{"id": ligne.pk, "qte_livree": ligne.qte_chargee} for ligne in livraison.lignes.all()],
        "nom_receptionnaire": "Yao Konan",
        "signature": signature(),
        "encaissement": {
            "montant": 750_000,
            "canal": "WAVE",
            "reference": "WV-58A21K",
            "uuid_client": str(uuid.uuid4()),
        },
    }
    donnees.update(modifs)
    return donnees


def refusee(reponse, morceau):
    assert reponse.status_code == 422, reponse.content
    assert reponse.json()["statut"] == "refusee" and morceau in reponse.json()["erreur"]
    return True


def test_nf06_a3_nom_du_receptionnaire_trop_long_refuse_et_non_erreur_500(demo):
    client, jeton = connecte("i.kone")
    livraison = l12()
    url = reverse("api:confirmation", args=[livraison.uuid_client])
    assert refusee(poster(client, jeton, url, confirmation(livraison, nom_receptionnaire="Y" * 130)), "120 caractères")
    livraison.refresh_from_db()
    assert livraison.statut == StatutLivraison.EN_COURS and not SaisieHorsLigne.objects.exists()
    # Corrigée, la même saisie (même clé) passe.
    assert poster(client, jeton, url, confirmation(livraison)).status_code == 201


def test_nf06_a3_reference_wave_trop_longue_refusee(demo):
    client, jeton = connecte("i.kone")
    livraison = l12()
    encaissement = {"montant": 750_000, "canal": "WAVE", "reference": "W" * 70, "uuid_client": str(uuid.uuid4())}
    reponse = poster(
        client,
        jeton,
        reverse("api:confirmation", args=[livraison.uuid_client]),
        confirmation(livraison, encaissement=encaissement),
    )
    assert refusee(reponse, "60 caractères")
    assert not Encaissement.objects.filter(livraison=livraison).exists()


@pytest.mark.parametrize(
    "modifs, morceau",
    [
        ({"lignes": "toutes"}, "Quantités livrées illisibles"),
        ({"lignes": [{"id": "x", "qte_livree": 2500}]}, "illisible"),
        ({"lignes": [{"qte_livree": "deux mille"}]}, "illisible"),
        ({"nom_receptionnaire": {"nom": "Yao"}}, "illisible"),
        ({"signature": 12}, "illisible"),
        ({"encaissement": {"montant": "beaucoup", "canal": "WAVE", "reference": "WV-1"}}, "illisible"),
        (
            {"encaissement": {"montant": 750_000, "canal": "WAVE", "reference": "WV-1", "uuid_client": "pas-une-cle"}},
            "illisible",
        ),
        ({"encaissement": "750000"}, "illisible"),
    ],
)
def test_nf06_a3_confirmation_illisible_refusee(demo, modifs, morceau):
    client, jeton = connecte("i.kone")
    livraison = l12()
    reponse = poster(
        client, jeton, reverse("api:confirmation", args=[livraison.uuid_client]), confirmation(livraison, **modifs)
    )
    assert refusee(reponse, morceau)


@pytest.mark.parametrize(
    "donnees, morceau",
    [
        ({"livraison": "pas-une-livraison", "montant": 750_000, "canal": "ESPECES"}, "Livraison illisible"),
        ({"livraison": str(uuid.uuid4()), "montant": 750_000, "canal": "ESPECES"}, "Livraison introuvable"),
        ({"montant": "sept cent mille", "canal": "ESPECES"}, "illisible"),
    ],
)
def test_nf06_a3_encaissement_illisible_refuse(demo, donnees, morceau):
    client, jeton = connecte("i.kone")
    donnees = {"livraison": str(l12().uuid_client), **donnees, "uuid_client": str(uuid.uuid4())}
    assert refusee(poster(client, jeton, reverse("api:encaissement"), donnees), morceau)


@pytest.mark.parametrize(
    "donnees, morceau",
    [
        ({"commande": "CMD-9999", "quantites": {}}, "Commande introuvable"),
        ({"commande": "CMD-0013", "quantites": {"x": 450}}, "illisible"),
        ({"commande": "CMD-0013", "quantites": ["450"]}, "illisible"),
    ],
)
def test_nf06_a3_sortie_illisible_refusee(demo, donnees, morceau):
    client, jeton = connecte("p.nguessan")
    assert refusee(poster(client, jeton, reverse("api:sortie"), {**donnees, "uuid_client": str(uuid.uuid4())}), morceau)


@pytest.mark.parametrize(
    "modifs, morceau",
    [
        ({"quantite": "trois"}, "illisible"),
        ({"type": "VOL"}, "type de casse"),
        ({"motif": "M" * 160}, "150 caractères"),
        ({"produit": "BR-20"}, "Produit illisible"),
        ({"produit": 999_999}, "Produit introuvable"),
    ],
)
def test_nf06_a3_casse_illisible_refusee(demo, modifs, morceau):
    client, jeton = connecte("p.nguessan")
    br20 = Produit.objects.get(code="BR-20")
    donnees = {"produit": br20.pk, "type": "STOCKAGE", "quantite": 3, "motif": "Palette renversée", **modifs}
    assert refusee(poster(client, jeton, reverse("api:casse"), {**donnees, "uuid_client": str(uuid.uuid4())}), morceau)
    assert not Casse.objects.filter(produit=br20, motif__startswith="M").exists()


def test_nf06_a3_corps_qui_n_est_pas_un_objet_refuse(demo):
    client, jeton = connecte("p.nguessan")
    reponse = poster(client, jeton, reverse("api:casse"), ["casse"])
    assert reponse.status_code == 422 and "illisible" in reponse.json()["erreur"]


def test_rg06_motif_de_casse_limite_par_le_service(demo):
    br20 = Produit.objects.get(code="BR-20")
    with pytest.raises(ErreurMetier, match="150 caractères"):
        declarer_casse(u("p.nguessan"), br20, "STOCKAGE", 3, "M" * 151)
    with pytest.raises(ErreurMetier, match="type de casse"):
        declarer_casse(u("p.nguessan"), br20, "VOL", 3, "Palette")


def test_rg12_nom_trop_long_a_l_ecran_message_et_champ_limite(demo, client):
    client.force_login(u("i.kone"))
    livraison = l12()
    url = reverse("deliveries:confirmer", args=[livraison.uuid_client])
    assert 'maxlength="120"' in client.get(url).content.decode()
    ligne = livraison.lignes.get()
    reponse = client.post(
        url,
        {
            f"livree-{ligne.pk}": "2500",
            "nom_receptionnaire": "Y" * 130,
            "signature": signature(),
            "montant": "750 000",
            "canal": "ESPECES",
            "uuid_client": str(uuid.uuid4()),
        },
    )
    assert reponse.status_code == 400 and "120 caractères" in reponse.content.decode()
    with pytest.raises(ErreurMetier, match="120 caractères"):
        services.confirmer_livraison(u("i.kone"), livraison, {}, "Y" * 121, signature=signature())


def test_f42_reference_trop_longue_refusee_par_le_service(demo):
    from apps.payments.services import enregistrer_encaissement

    livraison = l12()
    services.confirmer_livraison(u("i.kone"), livraison, {}, "Yao Konan", signature=signature())
    with pytest.raises(ErreurMetier, match="60 caractères"):
        enregistrer_encaissement(u("i.kone"), livraison, 750_000, "WAVE", "W" * 61)
