"""Réseau faible (NF-06, Q58) : une saisie du terrain envoyée en ligne, puis renvoyée par la file, compte une fois.

Sur un réseau faible ou un Wi-Fi sans Internet, le téléphone se croit en ligne. Il envoie le formulaire
avec une clé (``uuid_saisie``) ; si la réponse ne lui parvient pas, il garde la saisie dans sa file avec la
même clé, et l'API la reconnaît. Dans l'autre sens, un formulaire renvoyé après la file ne refait rien.
"""

import uuid

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from apps.catalog.models import Produit
from apps.core.models import SaisieHorsLigne
from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.deliveries.models import Livraison
from apps.orders.models import Commande
from apps.payments.models import Encaissement, Facture
from apps.stock.models import Casse
from apps.stock.services import stock_physique

pytestmark = pytest.mark.django_db

DEJA = "déjà enregistrée"


@pytest.fixture
def demo(settings):
    from django.core.management import call_command

    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def envoyer(client, jeton, url, donnees, telephone=True):
    """Formulaire envoyé comme le fait ``hors-ligne.js`` en ligne (en-tête X-Aykan-Envoi), ou à l'ancienne."""
    entetes = {"HTTP_X_AYKAN_ENVOI": "1", "HTTP_ACCEPT": "application/json"} if telephone else {}
    return client.post(url, {**donnees, "csrfmiddlewaretoken": jeton}, **entetes)


def messages_de(reponse):
    return [str(m) for m in get_messages(reponse.wsgi_request)]


def confirmation_12(l12, cle_encaissement):
    ligne = l12.lignes.get()
    return {
        "uuid_saisie": str(l12.uuid_client),  # une livraison a pour clé son propre identifiant
        f"livree-{ligne.pk}": "2 500",
        "nom_receptionnaire": "Yao Konan",
        "signature": signature(),
        "montant": "750 000",
        "canal": "WAVE",
        "reference": "WV-58A21K",
        "uuid_client": str(cle_encaissement),
    }


def test_nf06_q58_confirmation_en_ligne_puis_renvoyee_par_la_file_sans_doublon(demo):
    client, jeton = connecte("i.kone")
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    cle_encaissement = uuid.uuid4()
    reponse = envoyer(
        client, jeton, reverse("deliveries:confirmer", args=[l12.uuid_client]), confirmation_12(l12, cle_encaissement)
    )
    # Le téléphone reçoit l'adresse à suivre ; le message de réussite l'attend sur la tournée.
    assert reponse.status_code == 200 and reponse.json() == {"retour": reverse("deliveries:tournee")}
    assert messages_de(client.get(reverse("deliveries:tournee"))) == ["Livraison de CMD-0012 confirmée."]
    # La réponse s'est perdue : la file renvoie la même saisie, avec la même clé.
    file = {
        "uuid_client": str(l12.uuid_client),
        "lignes": [{"id": l12.lignes.get().pk, "qte_livree": 2500}],
        "nom_receptionnaire": "Yao Konan",
        "signature": signature(),
        "encaissement": {
            "montant": 750_000,
            "canal": "WAVE",
            "reference": "WV-58A21K",
            "uuid_client": str(cle_encaissement),
        },
    }
    renvoi = poster(client, jeton, reverse("api:confirmation", args=[l12.uuid_client]), file)
    assert renvoi.status_code == 200 and renvoi.json()["statut"] == "deja_recue"
    assert Encaissement.objects.filter(livraison=l12).count() == 1
    assert list(Facture.objects.filter(commande__numero="CMD-0012").values_list("numero", flat=True)) == ["FAC-0101"]
    assert SaisieHorsLigne.objects.get(uuid_client=l12.uuid_client).resultat == "Enregistrée en ligne"
    # Le chauffeur renvoie le formulaire (retour arrière) : rien n'est refait, il en est prévenu.
    encore = envoyer(
        client, jeton, reverse("deliveries:confirmer", args=[l12.uuid_client]), confirmation_12(l12, cle_encaissement)
    )
    assert encore.json() == {"retour": reverse("deliveries:tournee")}
    assert any(DEJA in m for m in messages_de(client.get(reverse("deliveries:tournee"))))
    assert Encaissement.objects.filter(livraison=l12).count() == 1


def test_nf06_q58_file_d_abord_puis_formulaire_renvoye(demo):
    """Le serveur a reçu la saisie par la file ; le même formulaire, renvoyé à l'ancienne, ne refait rien."""
    client, jeton = connecte("i.kone")
    l13 = Livraison.objects.get(commande__numero="CMD-0013")
    cle = uuid.uuid4()
    file = {"nature": "RETARD", "note": "Bouchon à Yopougon", "uuid_client": str(cle)}
    assert poster(client, jeton, reverse("api:incident", args=[l13.uuid_client]), file).status_code == 201
    formulaire = {"nature": "RETARD", "note": "Bouchon à Yopougon", "uuid_saisie": str(cle)}
    url = reverse("deliveries:incident", args=[l13.uuid_client])
    reponse = envoyer(client, jeton, url, formulaire, telephone=False)
    assert reponse.status_code == 302 and reponse.url == reverse("deliveries:tournee")
    assert messages_de(reponse) == ["Cette saisie était déjà enregistrée : rien n'a été refait."]
    assert SaisieHorsLigne.objects.filter(uuid_client=cle).count() == 1


def test_nf06_q58_saisie_refusee_ne_consomme_pas_sa_cle(demo):
    """Refusée par une règle (RG-12 : ni signature ni photo), la saisie peut être corrigée et renvoyée."""
    client, jeton = connecte("i.kone")
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    url = reverse("deliveries:confirmer", args=[l12.uuid_client])
    saisie = confirmation_12(l12, uuid.uuid4())
    refusee = envoyer(client, jeton, url, {**saisie, "signature": ""})
    assert refusee.status_code == 400 and "preuve de réception est obligatoire" in refusee.content.decode()
    assert "application/json" not in refusee["Content-Type"]  # le téléphone affiche la page et son message
    assert not SaisieHorsLigne.objects.exists()
    assert envoyer(client, jeton, url, saisie).json() == {"retour": reverse("deliveries:tournee")}
    assert SaisieHorsLigne.objects.filter(uuid_client=l12.uuid_client).count() == 1


def test_nf06_q58_incident_en_ligne_puis_renvoye_par_la_file(demo):
    client, jeton = connecte("i.kone")
    l13 = Livraison.objects.get(commande__numero="CMD-0013")
    cle = uuid.uuid4()
    donnees = {"nature": "CLIENT_ABSENT", "note": "Injoignable, rappel à 14 h", "uuid_saisie": str(cle)}
    reponse = envoyer(client, jeton, reverse("deliveries:incident", args=[l13.uuid_client]), donnees)
    assert reponse.json() == {"retour": reverse("deliveries:tournee")}
    file = {"nature": "CLIENT_ABSENT", "note": "Injoignable, rappel à 14 h", "uuid_client": str(cle)}
    renvoi = poster(client, jeton, reverse("api:incident", args=[l13.uuid_client]), file)
    assert renvoi.status_code == 200 and renvoi.json()["statut"] == "deja_recue"
    # Un deuxième incident, avec sa propre clé, est bien enregistré : la clé est celle de la saisie.
    autre = {"nature": "ACCES", "note": "Rue barrée", "uuid_saisie": str(uuid.uuid4())}
    assert envoyer(client, jeton, reverse("deliveries:incident", args=[l13.uuid_client]), autre).status_code == 200
    assert SaisieHorsLigne.objects.filter(nature="incident").count() == 2


def test_nf06_q58_sortie_et_casse_du_magasinier_une_seule_fois(demo):
    client, jeton = connecte("p.nguessan")
    commande = Commande.objects.get(numero="CMD-0013")
    cle_sortie = uuid.uuid4()
    sortie = {"commande": "CMD-0013", "uuid_saisie": str(cle_sortie)}
    sortie.update({f"ligne-{ligne.pk}": str(ligne.quantite) for ligne in commande.lignes.all()})
    assert envoyer(client, jeton, reverse("stock:sorties"), sortie).json() == {"retour": reverse("stock:sorties")}
    file = {
        "uuid_client": str(cle_sortie),
        "commande": "CMD-0013",
        "quantites": {str(ligne.pk): ligne.quantite for ligne in commande.lignes.all()},
    }
    assert poster(client, jeton, reverse("api:sortie"), file).json()["statut"] == "deja_recue"
    assert stock_physique(Produit.objects.get(code="BR-PL")) == 1850  # sortie une seule fois

    br20 = Produit.objects.get(code="BR-20")
    cle_casse = uuid.uuid4()
    casse = {
        "action": "casse",
        "casse-produit": br20.pk,
        "casse-type": "STOCKAGE",
        "casse-quantite": "12",
        "casse-motif": "Palette renversée",
        "uuid_saisie": str(cle_casse),
    }
    assert envoyer(client, jeton, reverse("stock:production"), casse).json() == {"retour": reverse("stock:production")}
    file = {
        "uuid_client": str(cle_casse),
        "produit": br20.pk,
        "type": "STOCKAGE",
        "quantite": 12,
        "motif": "Palette renversée",
    }
    assert poster(client, jeton, reverse("api:casse"), file).json()["statut"] == "deja_recue"
    assert envoyer(client, jeton, reverse("stock:production"), casse, telephone=False).status_code == 302
    assert Casse.objects.filter(motif="Palette renversée").count() == 1


def test_nf06_sans_cle_le_formulaire_garde_son_comportement(demo):
    """Navigateur sans JavaScript, ou clé illisible : envoi classique, redirection, enregistrement normal."""
    client, jeton = connecte("p.nguessan")
    br20 = Produit.objects.get(code="BR-20")
    casse = {"action": "casse", "casse-produit": br20.pk, "casse-type": "STOCKAGE", "casse-quantite": "3"}
    for cle in ({}, {"uuid_saisie": "pas-une-cle"}):
        reponse = envoyer(
            client, jeton, reverse("stock:production"), {**casse, "casse-motif": f"Essai {cle}", **cle}, False
        )
        assert reponse.status_code == 302 and reponse.url == reverse("stock:production")
    assert Casse.objects.filter(motif__startswith="Essai").count() == 2 and not SaisieHorsLigne.objects.exists()
