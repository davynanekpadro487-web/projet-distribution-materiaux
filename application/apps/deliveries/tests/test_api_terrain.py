"""API du chauffeur (NF-06, F-38, F-42, RG-12) : photo de preuve et encaissement envoyé après la livraison."""

import base64
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.models import SaisieHorsLigne
from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.deliveries import services
from apps.deliveries.models import Livraison
from apps.payments.models import Encaissement
from apps.stock.services import enregistrer_sortie

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def confirmation(livraison, **preuve):
    return {
        "uuid_client": str(livraison.uuid_client),
        "lignes": [{"id": ligne.pk, "qte_livree": ligne.qte_chargee} for ligne in livraison.lignes.all()],
        "nom_receptionnaire": "Yao Konan",
        "encaissement": {
            "montant": 750_000,
            "canal": "WAVE",
            "reference": "WV-58A21K",
            "uuid_client": str(uuid.uuid4()),
        },
        **preuve,
    }


def test_rg12_photo_du_bon_signe_comme_preuve(demo):
    client, jeton = connecte("i.kone")
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    photo = signature().replace("data:image/png", "data:image/jpeg")  # le contenu importe peu ici
    reponse = poster(client, jeton, reverse("api:confirmation", args=[l12.uuid_client]), confirmation(l12, photo=photo))
    assert reponse.status_code == 201, reponse.content
    l12.refresh_from_db()
    assert l12.preuve.name.endswith(".jpg") and not l12.signature


@pytest.mark.parametrize(
    "photo",
    ["data:text/plain;base64," + base64.b64encode(b"bon signe").decode(), "data:image/png;base64,@@pas-du-base64@@"],
)
def test_rg12_photo_illisible_refusee_puis_renvoyee_corrigee(demo, photo):
    client, jeton = connecte("i.kone")
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    url = reverse("api:confirmation", args=[l12.uuid_client])
    refus = poster(client, jeton, url, confirmation(l12, photo=photo))
    assert refus.status_code == 422 and refus.json()["erreur"] == "Photo illisible."
    l12.refresh_from_db()
    assert l12.confirmee_le is None and not SaisieHorsLigne.objects.exists()
    # La saisie refusée n'est pas retenue : corrigée, elle passe avec le même identifiant.
    assert poster(client, jeton, url, confirmation(l12, signature=signature())).status_code == 201


def test_f42_encaissement_envoye_apres_la_livraison(demo):
    commande = Livraison.objects.get(commande__numero="CMD-0013").commande
    enregistrer_sortie(u("p.nguessan"), commande, {ligne.pk: ligne.quantite for ligne in commande.lignes.all()})
    l13 = Livraison.objects.get(commande=commande)
    services.confirmer_livraison(u("i.kone"), l13, {}, "Aya Koffi", signature=signature())
    assert not Encaissement.objects.filter(livraison=l13).exists()

    client, jeton = connecte("i.kone")
    saisie = {
        "livraison": str(l13.uuid_client),
        "montant": 202_500,
        "canal": "ESPECES",
        "uuid_client": str(uuid.uuid4()),
        "saisie_le": "2026-11-05T10:40:00+00:00",
    }
    url = reverse("api:encaissement")
    reponse = poster(client, jeton, url, saisie)
    assert reponse.status_code == 201, reponse.content
    encaissement = Encaissement.objects.get(livraison=l13)
    assert (encaissement.montant, encaissement.canal) == (202_500, "ESPECES")
    assert encaissement.date.strftime("%H:%M") == "10:40"  # l'heure de la saisie sur le téléphone
    assert poster(client, jeton, url, saisie).json()["statut"] == "deja_recue"
    assert Encaissement.objects.filter(livraison=l13).count() == 1


def test_f42_encaissement_refuse_sans_moyen_ou_pour_une_livraison_inconnue(demo):
    client, jeton = connecte("i.kone")
    l11 = Livraison.objects.get(commande__numero="CMD-0011")  # paiement différé : rien à encaisser
    url = reverse("api:encaissement")
    differe = poster(
        client,
        jeton,
        url,
        {"livraison": str(l11.uuid_client), "montant": 268_800, "canal": "ESPECES", "uuid_client": str(uuid.uuid4())},
    )
    assert differe.status_code == 422 and "paiement différé" in differe.json()["erreur"]
    inconnue = poster(client, jeton, url, {"livraison": str(uuid.uuid4()), "uuid_client": str(uuid.uuid4())})
    # Refus clair (422), que la file affiche et retire ; plus un 404 (audit A2, A3).
    assert inconnue.status_code == 422 and "Livraison introuvable" in inconnue.json()["erreur"]
