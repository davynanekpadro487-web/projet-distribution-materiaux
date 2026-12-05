"""F-14 à F-19 : production, casse, sortie au chargement, inventaire (RG-05 à RG-10)."""

import pytest
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Action, JournalAction, Parametres
from apps.core.roles import COMMERCIAL, GERANT, MAGASINIER
from apps.dashboard.services import alertes
from apps.orders.models import Commande, LigneCommande, StatutCommande
from apps.stock import services
from apps.stock.models import Casse, MouvementStock, TypeCasse
from conftest import ClientFactory, ProduitFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def magasinier(fabrique_utilisateur):
    return fabrique_utilisateur(MAGASINIER, first_name="Paul", last_name="N'Guessan")


@pytest.fixture
def br15(magasinier):
    produit = ProduitFactory(code="BR-15", qte_par_palette=1250, seuil_min=5000)
    MouvementStock.objects.create(
        produit=produit,
        type="AJUSTEMENT",
        quantite=6770,
        date=maintenant(),
        auteur=magasinier,
        motif="Stock de reprise",
    )
    return produit


def commande_validee(produit, quantite, numero="CMD-0012", statut=StatutCommande.VALIDEE):
    cmd = Commande.objects.create(
        numero=numero,
        date=maintenant(),
        client=ClientFactory(),
        canal="EMAIL",
        mode_reglement="A_LA_LIVRAISON",
        statut=statut,
        total=quantite * 300,
    )
    LigneCommande.objects.create(
        commande=cmd, produit=produit, quantite=quantite, prix_unitaire=300, prix_palier=300, prix_applique=300
    )
    return cmd


def test_rg05_production_seules_les_conformes_entrent(magasinier, br15):
    services.enregistrer_production(magasinier, br15, 1200, 30, "Démoulage")
    assert services.stock_physique(br15) == 6770 + 1170
    casse = Casse.objects.get(produit=br15)
    assert (casse.type, casse.quantite, casse.mouvement) == (TypeCasse.PRODUCTION, 30, None)
    assert JournalAction.objects.filter(action=Action.PRODUCTION, objet="BR-15").exists()


@pytest.mark.parametrize(
    "produite, cassee, motif, message",
    [
        (1200, 1300, "x", "dépasser"),
        (1200, 30, "", "motif"),
        (0, 0, "", "positive"),
    ],
)
def test_rg05_production_incoherente(magasinier, br15, produite, cassee, motif, message):
    with pytest.raises(ErreurMetier, match=message):
        services.enregistrer_production(magasinier, br15, produite, cassee, motif)


def test_rg06_casse_stockage_sort_du_stock(magasinier, br15):
    casse = services.declarer_casse(magasinier, br15, TypeCasse.STOCKAGE, 60, "Palette renversée")
    assert casse.mouvement.quantite == -60 and services.stock_physique(br15) == 6710


def test_rg06_casse_transport_et_production_refusees_ici(magasinier, br15):
    with pytest.raises(ErreurMetier, match="à la livraison"):
        services.declarer_casse(magasinier, br15, TypeCasse.TRANSPORT, 40, "Choc")
    with pytest.raises(ErreurMetier, match="avec la production"):
        services.declarer_casse(magasinier, br15, TypeCasse.PRODUCTION, 10, "Démoulage")
    with pytest.raises(ErreurMetier, match="impossible"):
        services.declarer_casse(magasinier, br15, TypeCasse.STOCKAGE, 9999, "Effondrement")


@pytest.mark.parametrize("role", [COMMERCIAL, GERANT])
def test_rg09_seul_le_magasinier_modifie_le_stock(fabrique_utilisateur, br15, role):
    with pytest.raises(ErreurMetier, match="magasinier"):
        services.enregistrer_production(fabrique_utilisateur(role), br15, 100)


def test_f16_rg10_sortie_complete_libere_la_reservation(magasinier, br15):
    cmd = commande_validee(br15, 2500)
    assert services.stock_disponible(br15) == 6770 - 2500
    ligne = cmd.lignes.get()
    services.enregistrer_sortie(magasinier, cmd, {ligne.pk: 2500})
    cmd.refresh_from_db()
    assert cmd.statut == StatutCommande.EN_LIVRAISON
    assert (services.stock_physique(br15), services.stock_reserve(br15), services.stock_disponible(br15)) == (
        4270,
        0,
        4270,
    )
    assert MouvementStock.objects.get(commande=cmd).quantite == -2500


def test_f16_sortie_partielle_reste_en_preparation(magasinier, br15):
    cmd = commande_validee(br15, 2500)
    services.enregistrer_sortie(magasinier, cmd, {cmd.lignes.get().pk: 1250})
    cmd.refresh_from_db()
    assert cmd.statut == StatutCommande.EN_PREPARATION and services.stock_reserve(br15) == 1250


def test_rg10_pas_plus_que_commande_ni_sans_validation(magasinier, br15):
    cmd = commande_validee(br15, 2500)
    with pytest.raises(ErreurMetier, match="RG-10"):
        services.enregistrer_sortie(magasinier, cmd, {cmd.lignes.get().pk: 2600})
    attente = commande_validee(br15, 100, numero="CMD-0099", statut=StatutCommande.EN_ATTENTE)
    with pytest.raises(ErreurMetier, match="pas une commande validée"):
        services.enregistrer_sortie(magasinier, attente, {attente.lignes.get().pk: 100})


def test_rg08_ecart_justifie_ajuste_et_alerte(magasinier, br15, instant_demo):
    with pytest.raises(ErreurMetier, match="justifié"):
        services.valider_inventaire(magasinier, br15, 6600)
    inventaire = services.valider_inventaire(magasinier, br15, 6600, "Casse non déclarée", "Fond de l'aire")
    assert (inventaire.qte_theorique, inventaire.ecart, inventaire.valide) == (6770, -170, True)
    assert services.stock_physique(br15) == 6600
    ajustement = MouvementStock.objects.filter(type="AJUSTEMENT", produit=br15).order_by("-id").first()
    assert ajustement.quantite == -170 and "Casse non déclarée" in ajustement.motif
    assert any(a.type == "ecart_inventaire" for a in alertes())  # 2,5 % > 1 %


def test_rg08_petit_ecart_sans_alerte_et_sans_ecart_sans_mouvement(magasinier, br15, instant_demo):
    Parametres.courants()
    services.valider_inventaire(magasinier, br15, 6770)
    assert MouvementStock.objects.filter(type="AJUSTEMENT", produit=br15).count() == 1  # la reprise seule
    services.valider_inventaire(magasinier, br15, 6760, "Erreur du comptage précédent")
    assert not any(a.type == "ecart_inventaire" for a in alertes())  # 0,15 % < 1 %


def test_rg08_comptage_du_matin_valide_apres_une_sortie(magasinier, br15, instant_demo):
    """Le comptage garde son heure : une sortie entre la saisie et la validation ne fausse pas l'écart."""
    from apps.stock.models import Inventaire

    Inventaire.objects.create(
        produit=br15,
        date=maintenant(),
        qte_theorique=6770,
        qte_comptee=6730,
        ecart=-40,
        justification="Casse non déclarée",
        utilisateur=magasinier,
    )
    commande = commande_validee(br15, 2500)
    services.enregistrer_sortie(magasinier, commande, {commande.lignes.get().pk: 2500})
    inventaire = services.valider_inventaire(magasinier, br15, 6730, "Casse non déclarée")
    assert (inventaire.qte_theorique, inventaire.ecart) == (6770, -40)
    assert services.stock_physique(br15) == 6770 - 2500 - 40
    # Un nouveau chiffre est un nouveau comptage, mesuré sur le stock du moment.
    nouveau = services.valider_inventaire(magasinier, br15, 4230)
    assert (nouveau.qte_theorique, nouveau.ecart) == (4230, 0)


def test_f19_historique_avec_solde(client, magasinier, br15):
    services.declarer_casse(magasinier, br15, TypeCasse.STOCKAGE, 60, "Palette renversée")
    client.force_login(magasinier)
    reponse = client.get(reverse("stock:historique", args=["BR-15"]))
    soldes = [ligne["solde"] for ligne in reponse.context["lignes"]]
    assert soldes == [6710, 6770]


def test_ecrans_du_magasinier(client, magasinier, br15):
    client.force_login(magasinier)
    for nom in ("stock:etat", "stock:production", "stock:inventaire", "stock:sorties"):
        assert client.get(reverse(nom)).status_code == 200, nom
    reponse = client.post(
        reverse("stock:production"),
        {
            "action": "production",
            "production-produit": br15.pk,
            "production-produite": "1 500",
            "production-cassee": "20",
            "production-motif_casse": "Démoulage",
        },
    )
    assert reponse.status_code == 302 and services.stock_physique(br15) == 6770 + 1480


def test_ecran_sortie(client, magasinier, br15):
    cmd = commande_validee(br15, 2500)
    client.force_login(magasinier)
    assert client.get(reverse("stock:sorties"), {"commande": "CMD-0012"}).status_code == 200
    reponse = client.post(reverse("stock:sorties"), {"commande": "CMD-0012", f"ligne-{cmd.lignes.get().pk}": "2 500"})
    assert reponse.status_code == 302
    cmd.refresh_from_db()
    assert cmd.statut == StatutCommande.EN_LIVRAISON


def test_ecran_inventaire_terrain(client, magasinier, br15):
    client.force_login(magasinier)
    reponse = client.post(reverse("stock:inventaire"), {"produit": "BR-15", "qte_comptee": "6 700"})
    assert reponse.status_code == 400 and "justifié" in reponse.content.decode()
    reponse = client.post(
        reverse("stock:inventaire"), {"produit": "BR-15", "qte_comptee": "6 700", "justification": "Casse non déclarée"}
    )
    assert reponse.status_code == 302 and services.stock_physique(br15) == 6700


def test_rg22_gerant_voit_le_stock_sans_le_modifier(client, fabrique_utilisateur, br15):
    client.force_login(fabrique_utilisateur(GERANT))
    assert client.get(reverse("stock:etat")).status_code == 200
    assert client.get(reverse("stock:production")).status_code == 403
    assert client.get(reverse("stock:sorties")).status_code == 403
