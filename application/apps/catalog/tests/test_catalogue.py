"""F-07, F-09, F-10, RG-02, RG-21 : catalogue, paliers, matières premières."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.catalog import services
from apps.catalog.models import MatierePremiere, Produit
from apps.core.exceptions import ErreurMetier
from apps.core.forms import EntierLisibleField
from apps.core.horloge import maintenant
from apps.core.models import Action, JournalAction
from apps.core.roles import ADMINISTRATEUR, COMMERCIAL, MAGASINIER
from apps.stock.models import MouvementStock
from conftest import PrixPalierFactory, ProduitFactory

pytestmark = pytest.mark.django_db

DONNEES = {
    "code": "BR-10",
    "designation": "Brique creuse de 10",
    "categorie": "BRIQUE",
    "dimensions": "",
    "unite": "PIECE",
    "qte_par_palette": 1500,
    "prix": 250,
    "seuil_min": 3000,
}


@pytest.fixture
def admin(fabrique_utilisateur):
    return fabrique_utilisateur(ADMINISTRATEUR)


@pytest.mark.parametrize("saisie, attendu", [("6 500", 6500), ("1 950 000 FCFA", 1950000), ("6500", 6500)])
def test_saisie_des_montants_lisible(saisie, attendu):
    assert EntierLisibleField().clean(saisie) == attendu


def test_f07_creation_avec_palier_et_journal(admin):
    produit = services.enregistrer_produit(admin, Produit(), DONNEES, [(5000, 230)])
    assert produit.code == "BR-10" and list(produit.paliers.values_list("qte_min", "prix")) == [(5000, 230)]
    assert JournalAction.objects.get(action=Action.MODIFICATION_CATALOGUE, objet="BR-10")


def test_f07_code_unique(admin):
    ProduitFactory(code="BR-10")
    with pytest.raises(ErreurMetier, match="existe déjà"):
        services.enregistrer_produit(admin, Produit(), dict(DONNEES, code="br-10"), [])


@pytest.mark.parametrize(
    "paliers, message",
    [
        ([(5000, 260)], "moins cher"),
        ([(1, 240)], "au-delà de 1"),
        ([(5000, 240), (5000, 230)], "même quantité"),
        ([(5000, 240), (10000, 245)], "moins cher"),
    ],
)
def test_rg21_paliers_coherents(admin, paliers, message):
    with pytest.raises(ErreurMetier, match=message):
        services.enregistrer_produit(admin, Produit(), DONNEES, paliers)


def test_f09_modification_prix_tracee_avant_apres(admin):
    produit = ProduitFactory(code="PV-AB", prix=6500, unite="M2")
    PrixPalierFactory(produit=produit, qte_min=100, prix=6250)
    donnees = {c: getattr(produit, c) for c in services.CHAMPS_PRODUIT}
    services.enregistrer_produit(admin, produit, dict(donnees, prix=6600), [(100, 6300)])
    detail = JournalAction.objects.get(objet="PV-AB").detail
    assert "prix catalogue : 6 500 → 6 600" in detail
    assert "paliers : 6 250 dès 100 → 6 300 dès 100" in detail


def test_rg02_unite_verrouillee_des_qu_un_mouvement_existe(admin, fabrique_utilisateur):
    produit = ProduitFactory(unite="PIECE")
    assert not services.unite_verrouillee(produit)
    MouvementStock.objects.create(
        produit=produit,
        type="AJUSTEMENT",
        quantite=10,
        date=maintenant(),
        auteur=fabrique_utilisateur(MAGASINIER),
        motif="reprise",
    )
    assert services.unite_verrouillee(produit)
    donnees = {c: getattr(produit, c) for c in services.CHAMPS_PRODUIT}
    with pytest.raises(ErreurMetier, match="RG-02"):
        services.enregistrer_produit(admin, produit, dict(donnees, unite="M2"), [])


def test_us_b1_desactiver_sans_supprimer(admin):
    produit = ProduitFactory()
    services.changer_activite_produit(admin, produit, False)
    assert Produit.objects.get(pk=produit.pk).actif is False


def test_rg22_seul_l_administrateur_modifie_le_catalogue(fabrique_utilisateur):
    with pytest.raises(ErreurMetier):
        services.enregistrer_produit(fabrique_utilisateur(COMMERCIAL), Produit(), DONNEES, [])


def test_ecran_catalogue_jauge_et_seuil(client, admin, fabrique_utilisateur):
    produit = ProduitFactory(code="BR-PL", seuil_min=2000)
    MouvementStock.objects.create(
        produit=produit,
        type="AJUSTEMENT",
        quantite=1850,
        date=maintenant(),
        auteur=fabrique_utilisateur(MAGASINIER),
        motif="reprise",
    )
    client.force_login(admin)
    contenu = client.get(reverse("catalog:catalogue")).content.decode()
    assert "Sous le seuil" in contenu and "ak-jauge--critique" in contenu and "1 850" in contenu


def test_ecran_fiche_et_enregistrement_avec_espaces(client, admin):
    produit = ProduitFactory(code="PV-AB", prix=6500, unite="M2", qte_par_palette=12, seuil_min=300)
    PrixPalierFactory(produit=produit, qte_min=100, prix=6250)
    client.force_login(admin)
    assert client.get(reverse("catalog:catalogue"), {"produit": "PV-AB"}).status_code == 200
    reponse = client.post(
        reverse("catalog:produit_enregistrer", args=["PV-AB"]),
        {
            "designation": "Pavé autobloquant",
            "categorie": "PAVE",
            "unite": "M2",
            "dimensions": "",
            "qte_par_palette": "12",
            "prix": "6 500",
            "seuil_min": "300",
            "palier-TOTAL_FORMS": "2",
            "palier-INITIAL_FORMS": "1",
            "palier-MIN_NUM_FORMS": "0",
            "palier-MAX_NUM_FORMS": "6",
            "palier-0-qte_min": "100",
            "palier-0-prix": "6 250",
            "palier-1-qte_min": "500",
            "palier-1-prix": "6 000",
        },
    )
    assert reponse.status_code == 302
    assert list(produit.paliers.values_list("qte_min", "prix")) == [(100, 6250), (500, 6000)]


def test_ecran_palier_incoherent_400(client, admin):
    ProduitFactory(code="PV-HX", prix=7000, unite="M2")
    client.force_login(admin)
    reponse = client.post(
        reverse("catalog:produit_enregistrer", args=["PV-HX"]),
        {
            "designation": "Pavé hexagonal",
            "categorie": "PAVE",
            "unite": "M2",
            "dimensions": "",
            "qte_par_palette": "10",
            "prix": "7000",
            "seuil_min": "200",
            "palier-TOTAL_FORMS": "1",
            "palier-INITIAL_FORMS": "0",
            "palier-MIN_NUM_FORMS": "0",
            "palier-MAX_NUM_FORMS": "6",
            "palier-0-qte_min": "100",
            "palier-0-prix": "7200",
        },
    )
    assert reponse.status_code == 400
    assert "moins cher" in reponse.content.decode()


def test_f10_matiere_premiere(admin):
    matiere = services.enregistrer_matiere(admin, MatierePremiere(), "Ciment", "sac de 50 kg", Decimal("40"))
    assert matiere.stock == 0
    with pytest.raises(ErreurMetier, match="existe déjà"):
        services.enregistrer_matiere(admin, MatierePremiere(), "ciment", "sac", Decimal("1"))
    assert JournalAction.objects.filter(action=Action.MODIFICATION_MATIERE).count() == 1
