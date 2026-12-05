"""La facture est datée de la livraison, pas du jour où le téléphone retrouve le réseau (RG-23, audit B4).

RG-23 : la facture est émise à la confirmation de la livraison ; en différé, son échéance est fixée à
30 jours après l'émission. Une livraison confirmée hors ligne le soir et synchronisée le lendemain doit
donc être facturée le jour de la livraison, échéance comprise.
"""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.deliveries.models import Livraison
from apps.orders.models import Commande
from apps.payments.models import Creance, Facture
from apps.stock.services import enregistrer_sortie

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_rg23_facture_datee_de_la_livraison_et_non_de_la_synchronisation(demo, settings):
    # CMD-0010 (Kouadio Bâtiment, différé à 30 jours), chargée le 05/11 et livrée le soir sans réseau.
    commande = Commande.objects.get(numero="CMD-0010")
    enregistrer_sortie(u("p.nguessan"), commande, {ligne.pk: ligne.quantite for ligne in commande.lignes.all()})
    l10 = Livraison.objects.get(commande=commande)
    # Le téléphone retrouve le réseau le vendredi 6 au matin et envoie sa file.
    settings.AYKAN_INSTANT_DEMO = "2026-11-06T07:50"
    client, jeton = connecte("i.kone")
    saisie = {
        "uuid_client": str(l10.uuid_client),
        "saisie_le": "2026-11-05T18:30:00+00:00",
        "lignes": [{"id": ligne.pk, "qte_livree": ligne.qte_chargee} for ligne in l10.lignes.all()],
        "nom_receptionnaire": "Jean-Marc Kouadio",
        "signature": signature(),
    }
    reponse = poster(client, jeton, reverse("api:confirmation", args=[l10.uuid_client]), saisie)
    assert reponse.status_code == 201, reponse.content
    facture = Facture.objects.get(commande=commande)
    assert facture.date == date(2026, 11, 5)  # et non le 06/11, jour de la synchronisation
    assert facture.echeance == date(2026, 12, 5)
    assert Creance.objects.get(facture=facture).echeance == date(2026, 12, 5)


def test_rg23_facture_en_ligne_datee_du_jour(demo):
    """Sans décalage, rien ne change : la facture de CMD-0012 est du 05/11, sans échéance (à la livraison)."""
    from apps.deliveries import services

    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    services.confirmer_livraison(u("i.kone"), l12, {}, "Yao Konan", signature=signature())
    facture = Facture.objects.get(commande__numero="CMD-0012")
    assert (facture.date, facture.echeance) == (date(2026, 11, 5), None)
