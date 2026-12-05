"""seed_demo reproduit exactement donnees/jeu-de-demonstration.md (jeudi 5 novembre 2026, 10:42)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db.models import Sum
from django.urls import reverse

from apps.catalog.models import Produit
from apps.clients.models import Client
from apps.clients.services import encours
from apps.core.services import prochain_numero
from apps.dashboard.services import alertes
from apps.deliveries.models import Livraison
from apps.orders.models import STATUTS_EN_COURS, Commande, Devis, StatutCommande
from apps.payments.models import Creance, Facture
from apps.payments.services import total_a_echoir, total_echu
from apps.stock.models import Casse, Inventaire, MouvementStock
from apps.stock.services import stock_disponible, stock_physique, stock_reserve

pytestmark = pytest.mark.django_db

MOT_DE_PASSE = "demo-essai-2026"


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = MOT_DE_PASSE
    call_command("seed_demo", verbosity=0)


def test_stock_physique_reserve_disponible(demo):
    attendu = {
        "BR-15": (5380, 0, 5380),
        "BR-20": (6400, 800, 5600),
        "BR-PL": (2300, 450, 1850),
        "PV-AB": (820, 0, 820),
        "PV-HX": (260, 0, 260),
    }
    for code, valeurs in attendu.items():
        produit = Produit.objects.get(code=code)
        assert (stock_physique(produit), stock_reserve(produit), stock_disponible(produit)) == valeurs, code


def test_stock_br15_semaine_du_2_novembre(demo):
    """§11.2 du cahier des charges : 6 770 en début de semaine, puis −60, +1 170, −2 500."""
    br15 = Produit.objects.get(code="BR-15")
    semaine = MouvementStock.objects.filter(produit=br15, date__date__gte="2026-11-02").order_by("date")
    assert [m.quantite for m in semaine] == [-60, 1170, -2500]
    assert stock_physique(br15) - sum(m.quantite for m in semaine) == 6770


def test_rg06_casse_transport_et_production_sans_mouvement(demo):
    assert Casse.objects.aggregate(t=Sum("quantite"))["t"] == 175
    for casse in Casse.objects.all():
        assert (casse.mouvement_id is not None) == (casse.type in ("STOCKAGE", "CHARGEMENT"))


def test_creances_echu_a_echoir_et_encours(demo, instant_demo):
    assert total_echu() == 2_398_000
    assert total_a_echoir() == 918_800
    assert total_echu() + total_a_echoir() == 3_316_800
    assert encours(Client.objects.get(nom_raison="Promotion Riviera Sud")) == 1_516_800
    assert encours(Client.objects.get(nom_raison="Ébène Construction")) == 650_000


def test_retards_des_creances(demo, instant_demo):
    retards = {f.numero: f.creances.get().retard for f in Facture.objects.filter(creances__isnull=False)}
    assert retards == {"FAC-0087": 24, "FAC-0091": 16, "FAC-0094": 8, "FAC-0098": 0, "FAC-0100": 0}


def test_commandes_en_cours(demo):
    assert Commande.objects.count() == 16
    en_cours = Commande.objects.filter(statut__in=STATUTS_EN_COURS)
    assert en_cours.count() == 6
    assert en_cours.aggregate(t=Sum("total"))["t"] == 3_738_500
    livrees = Commande.objects.filter(statut__in=[StatutCommande.LIVREE, StatutCommande.CLOTUREE])
    assert livrees.count() == 10


def test_montants_des_commandes_et_devis(demo):
    totaux = dict(Commande.objects.values_list("numero", "total"))
    assert totaux["CMD-0011"] == 268_800
    assert totaux["CMD-0014"] == 1_950_000
    assert totaux["CMD-0016"] == 420_000
    devis = {d.numero: d for d in Devis.objects.all()}
    assert devis["DEV-0008"].total == 3_132_000
    assert devis["DEV-0009"].commande.numero == "CMD-0015"
    assert devis["DEV-0007"].get_statut_display() == "Expiré"


def test_tournee_du_jour_7_palettes(demo):
    tournee = Livraison.objects.filter(date="2026-11-05", camion__immatriculation="AB-1234-CI")
    assert sorted(t.commande.numero for t in tournee) == ["CMD-0011", "CMD-0012", "CMD-0013"]
    palettes = sum(
        -(-ligne.qte_chargee // ligne.ligne_commande.produit.qte_par_palette)
        for t in tournee
        for ligne in t.lignes.select_related("ligne_commande__produit")
    )
    assert palettes == 7


def test_inventaire_br_pl_a_valider(demo):
    inv = Inventaire.objects.get(produit__code="BR-PL")
    assert (inv.qte_theorique, inv.qte_comptee, inv.ecart, inv.ecart_pourcent, inv.valide) == (
        2300,
        2260,
        -40,
        -1.7,
        False,
    )


def test_rg08_inventaire_br_pl_valide_apres_le_chargement_de_cmd_0013(demo):
    """Scénario de démonstration : Paul charge CMD-0013 (−450) avant de valider le comptage de 08:15."""
    from apps.orders.models import Commande
    from apps.stock import services

    paul = get_user_model().objects.get(username="p.nguessan")
    cmd13 = Commande.objects.get(numero="CMD-0013")
    services.enregistrer_sortie(paul, cmd13, {cmd13.lignes.get().pk: 450})
    inv = services.valider_inventaire(paul, cmd13.lignes.get().produit, 2260, "Casse non déclarée")
    assert (inv.qte_theorique, inv.ecart) == (2300, -40)
    assert services.stock_physique(inv.produit) == 2300 - 450 - 40


def test_alertes_du_tableau_de_bord(demo):
    resultat = [(a.type, str(a.objet) if a.type != "ecart_encaissement" else a.valeurs) for a in alertes()]
    assert resultat == [
        ("ecart_encaissement", {"declare": 450_000, "remis": 400_000}),
        ("accord_credit", "CMD-0014"),
        ("creances_echues", str(Creance.objects.get(facture__numero="FAC-0087"))),
        ("stock_minimal", "BR-PL · Brique pleine"),
    ]
    accord = next(a for a in alertes() if a.type == "accord_credit")
    assert accord.valeurs == {"encours": 2_600_000, "plafond": 2_000_000}


def test_f48_q68_creances_echues_a_traiter(demo, client):
    """F-48, Q68 (choix de Davyna du 04/12) : les créances échues ont aussi leur ligne dans « À traiter »."""
    echues = next(a for a in alertes() if a.type == "creances_echues")
    assert echues.gravite == "attention" and echues.objet.facture.numero == "FAC-0087"
    assert echues.valeurs == {"montant": 2_398_000, "societes": 3, "retard": 24}
    client.force_login(get_user_model().objects.get(username="s.aka"))
    page = client.get(reverse("dashboard:accueil")).content.decode()
    a_traiter = page.split('id="a-traiter"')[1].split("</section>")[0]
    assert "Créances échues" in a_traiter and "Voir les créances" in a_traiter
    assert reverse("payments:creances") in a_traiter
    # Tout payé : la ligne disparaît.
    Creance.objects.update(montant_du=0)
    assert not any(a.type == "creances_echues" for a in alertes())


def test_numerotation_continue(demo):
    assert prochain_numero("FAC") == "FAC-0101"
    assert prochain_numero("CMD") == "CMD-0017"
    assert prochain_numero("DEV") == "DEV-0010"


def test_comptes_par_role_et_connexion(demo, client):
    attendus = {
        "s.aka": "dashboard:accueil",
        "a.coulibaly": "accounts:comptes",
        "m.kouassi": "orders:liste",
        "p.nguessan": "stock:etat",
        "i.kone": "deliveries:tournee",
        "kouadio.batiment": "portal:catalogue",
    }
    for identifiant, page in attendus.items():
        reponse = client.post(reverse("accounts:connexion"), {"username": identifiant, "password": MOT_DE_PASSE})
        assert reponse.status_code == 302, identifiant
        assert client.get(reponse["Location"]).url == reverse(page)
        client.post(reverse("accounts:deconnexion"))
    assert not get_user_model().objects.get(username="y.kouame").is_active
    assert not client.login(username="y.kouame", password=MOT_DE_PASSE)


def test_seed_rejouable(demo):
    call_command("seed_demo", verbosity=0)
    assert Commande.objects.count() == 16
    assert MouvementStock.objects.count() == 22
    assert stock_disponible(Produit.objects.get(code="BR-PL")) == 1850


def test_seed_refuse_hors_demonstration(settings):
    settings.AYKAN_INSTANT_DEMO = ""
    settings.DEMO_PASSWORD = MOT_DE_PASSE
    with pytest.raises(CommandError):
        call_command("seed_demo", verbosity=0)
