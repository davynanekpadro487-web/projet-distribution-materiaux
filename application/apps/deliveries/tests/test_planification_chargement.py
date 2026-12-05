"""Planification et chargement dans n'importe quel ordre (F-16, F-36, RG-10, Q32, audit A6).

Le magasinier peut charger une commande validée avant qu'elle soit planifiée (Q32). La livraison planifiée
ensuite doit porter toute la commande : sinon les unités sorties avant la planification ne sont ni livrées,
ni facturées, ni retournées.
"""

from datetime import date, time

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Produit
from apps.core.tests.test_hors_ligne import signature
from apps.deliveries import services
from apps.deliveries.models import Camion, Chauffeur, StatutLivraison
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import valider_commande
from apps.payments.models import Facture
from apps.stock.services import enregistrer_sortie, stock_physique

pytestmark = pytest.mark.django_db
S = StatutCommande
VENDREDI = date(2026, 11, 6)


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


@pytest.fixture
def cmd16(demo):
    """CMD-0016 de Kouadio Bâtiment : 600 BR-20 + 400 BR-PL, paiement à la livraison, validée."""
    commande = Commande.objects.get(numero="CMD-0016")
    valider_commande(u("m.kouassi"), commande)
    return commande


def lignes(commande):
    return {ligne.produit.code: ligne for ligne in commande.lignes.select_related("produit")}


def planifier(commande, heure=None):
    return services.planifier_livraison(
        u("m.kouassi"),
        commande,
        Camion.objects.get(immatriculation="AB-1234-CI"),
        Chauffeur.objects.get(nom="Koné Ibrahim"),
        VENDREDI,
        heure,
    )


def test_f36_rg10_planifiee_apres_un_chargement_partiel_la_livraison_porte_toute_la_commande(cmd16):
    lc = lignes(cmd16)
    br20 = Produit.objects.get(code="BR-20")
    avant = stock_physique(br20)
    enregistrer_sortie(u("p.nguessan"), cmd16, {lc["BR-20"].pk: 400})  # chargement partiel avant planification
    livraison = planifier(cmd16)
    prevu = {x.ligne_commande.produit.code: x.qte_chargee for x in livraison.lignes.select_related("ligne_commande")}
    assert prevu == {"BR-20": 600, "BR-PL": 400}  # et non 200 BR-20 : les 400 déjà sorties partent aussi
    enregistrer_sortie(u("p.nguessan"), cmd16, {lc["BR-20"].pk: 200, lc["BR-PL"].pk: 400})
    livraison.refresh_from_db()
    cmd16.refresh_from_db()
    assert cmd16.statut == S.EN_LIVRAISON and livraison.statut == StatutLivraison.EN_COURS
    assert stock_physique(br20) == avant - 600
    services.confirmer_livraison(u("i.kone"), livraison, {}, "Jean-Marc Kouadio", signature=signature())
    livraison.refresh_from_db()
    cmd16.refresh_from_db()
    assert livraison.statut == StatutLivraison.LIVREE and cmd16.statut == S.LIVREE
    assert Facture.objects.get(commande=cmd16).montant == cmd16.total == 420_000


def test_f36_q32_commande_entierement_chargee_avant_planification_reste_planifiable(cmd16, client):
    lc = lignes(cmd16)
    enregistrer_sortie(u("p.nguessan"), cmd16, {lc["BR-20"].pk: 600, lc["BR-PL"].pk: 400})
    cmd16.refresh_from_db()
    assert cmd16.statut == S.EN_LIVRAISON
    client.force_login(u("m.kouassi"))
    page = client.get(reverse("deliveries:planification") + "?commande=CMD-0016").content.decode()
    assert 'name="camion"' in page  # proposée au planning, avec son formulaire
    livraison = planifier(cmd16, time(9, 0))
    livraison.refresh_from_db()
    assert livraison.statut == StatutLivraison.EN_COURS and livraison.chargee_le is not None  # déjà chargée
    services.confirmer_livraison(u("i.kone"), livraison, {}, "Jean-Marc Kouadio", signature=signature())
    cmd16.refresh_from_db()
    assert cmd16.statut == S.LIVREE and Facture.objects.get(commande=cmd16).montant == 420_000


def test_f36_commande_en_livraison_deja_planifiee_refusee(cmd16):
    lc = lignes(cmd16)
    planifier(cmd16)
    enregistrer_sortie(u("p.nguessan"), cmd16, {lc["BR-20"].pk: 600, lc["BR-PL"].pk: 400})
    from apps.core.exceptions import ErreurMetier

    with pytest.raises(ErreurMetier, match="déjà planifiée"):
        planifier(cmd16)
