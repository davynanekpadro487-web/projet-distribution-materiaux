"""RG-01 : disponible = physique − réservé, calculé à partir des mouvements et des commandes validées."""

import pytest

from apps.core.horloge import maintenant
from apps.core.roles import MAGASINIER
from apps.orders.models import Commande, LigneCommande, ModeReglement, StatutCommande
from apps.stock.models import MouvementStock, TypeMouvement
from apps.stock.services import palettes, stock_disponible, stock_physique, stock_reserve
from conftest import ClientFactory, ProduitFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def produit():
    return ProduitFactory(qte_par_palette=1000)


@pytest.fixture
def magasinier(fabrique_utilisateur):
    return fabrique_utilisateur(MAGASINIER)


def mouvement(produit, auteur, type_, quantite, commande=None):
    return MouvementStock.objects.create(
        produit=produit,
        type=type_,
        quantite=quantite,
        date=maintenant(),
        auteur=auteur,
        motif="essai",
        commande=commande,
    )


def commande(produit, quantite, statut, numero):
    cmd = Commande.objects.create(
        numero=numero,
        date=maintenant(),
        client=ClientFactory(),
        canal="BUREAU",
        mode_reglement=ModeReglement.A_LA_LIVRAISON,
        statut=statut,
        total=quantite * 400,
    )
    LigneCommande.objects.create(
        commande=cmd, produit=produit, quantite=quantite, prix_unitaire=400, prix_palier=400, prix_applique=400
    )
    return cmd


def test_rg01_physique_somme_des_mouvements(produit, magasinier):
    mouvement(produit, magasinier, TypeMouvement.AJUSTEMENT, 6770)
    mouvement(produit, magasinier, TypeMouvement.SORTIE, -60)
    mouvement(produit, magasinier, TypeMouvement.PRODUCTION, 1170)
    assert stock_physique(produit) == 7880


def test_rg01_rg03_seules_les_commandes_validees_reservent(produit, magasinier):
    mouvement(produit, magasinier, TypeMouvement.AJUSTEMENT, 6400)
    commande(produit, 800, StatutCommande.EN_PREPARATION, "CMD-0010")
    commande(produit, 100, StatutCommande.VALIDEE, "CMD-0020")
    commande(produit, 3000, StatutCommande.EN_ATTENTE, "CMD-0014")
    commande(produit, 500, StatutCommande.ANNULEE, "CMD-0021")
    assert stock_reserve(produit) == 900
    assert stock_disponible(produit) == 5500


def test_rg01_la_sortie_au_chargement_libere_la_reservation(produit, magasinier):
    mouvement(produit, magasinier, TypeMouvement.AJUSTEMENT, 7880)
    cmd = commande(produit, 2500, StatutCommande.EN_PREPARATION, "CMD-0012")
    assert stock_disponible(produit) == 5380
    mouvement(produit, magasinier, TypeMouvement.SORTIE, -2500, commande=cmd)
    cmd.statut = StatutCommande.EN_LIVRAISON
    cmd.save()
    assert (stock_physique(produit), stock_reserve(produit), stock_disponible(produit)) == (5380, 0, 5380)


def test_rg02_palette_seulement_pour_l_affichage(produit):
    assert palettes(produit, 2500) == 2.5
