"""Livraison en plusieurs tours (F-36, F-38, F-42, RG-23, Q41).

CMD-0014 d'Ébène Construction (3 000 BR-20 + 120 m² PV-AB, 13 palettes) ne tient pas dans un camion de 12
palettes : la maquette Planification annonce « deux camions ou deux tours ». Chaque tour porte une partie de
la commande ; la facture et le paiement à la livraison suivent le dernier tour, qui solde la commande.
"""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.tests.test_hors_ligne import signature
from apps.deliveries import services
from apps.deliveries.models import Camion, Chauffeur, StatutLivraison
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import decider_accord, valider_commande
from apps.payments.models import Creance, Encaissement, Facture
from apps.payments.services import enregistrer_encaissement, livrees_non_encaissees, passer_en_creance
from apps.stock.services import enregistrer_sortie

pytestmark = pytest.mark.django_db
S = StatutCommande
JEUDI, VENDREDI, SAMEDI = date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 7)


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def camion(immatriculation):
    return Camion.objects.get(immatriculation=immatriculation)


def chauffeur(nom):
    return Chauffeur.objects.get(nom=nom)


def lignes(commande):
    return {ligne.produit.code: ligne for ligne in commande.lignes.select_related("produit")}


@pytest.fixture
def cmd14(demo):
    """CMD-0014 validée après l'accord du gérant sur le plafond (RG-15)."""
    commande = Commande.objects.get(numero="CMD-0014")
    decider_accord(u("s.aka"), commande, True)
    valider_commande(u("m.kouassi"), commande)
    commande.refresh_from_db()
    return commande


def planifier(commande, jour, quantites=None, immatriculation="AB-1234-CI", nom="Koné Ibrahim"):
    return services.planifier_livraison(
        u("m.kouassi"), commande, camion(immatriculation), chauffeur(nom), jour, None, quantites
    )


def deux_tours(cmd14):
    lc = lignes(cmd14)
    premier = planifier(cmd14, VENDREDI, {lc["PV-AB"].pk: 120, lc["BR-20"].pk: 2000}, "AB-5678-CI", "Traoré Moussa")
    second = planifier(cmd14, SAMEDI)  # AB-1234-CI, Koné Ibrahim
    return premier, second


def quantites(livraison):
    return {x.ligne_commande.produit.code: x.qte_chargee for x in livraison.lignes.select_related("ligne_commande")}


# ---------------------------------------------------------------- planification


def test_q41_proposition_remplit_un_camion_en_palettes_pleines(cmd14):
    restes = services.reste_a_planifier(cmd14)
    proposition = services.proposition_de_tour(restes, 12)
    lc = lignes(cmd14)
    assert proposition == {lc["PV-AB"].pk: 120, lc["BR-20"].pk: 2000}  # 10 + 2 palettes


def test_q41_cmd0014_ne_tient_pas_dans_un_seul_camion(cmd14):
    with pytest.raises(ErreurMetier, match="plusieurs tours"):
        planifier(cmd14, VENDREDI)
    assert not cmd14.livraisons.exists()


def test_q41_quantite_d_un_tour_bornee_au_reste(cmd14):
    lc = lignes(cmd14)
    with pytest.raises(ErreurMetier, match="restant à planifier"):
        planifier(cmd14, VENDREDI, {lc["BR-20"].pk: 3500})
    with pytest.raises(ErreurMetier, match="au moins une quantité"):
        planifier(cmd14, VENDREDI, {lc["BR-20"].pk: 0, lc["PV-AB"].pk: 0})


def test_q41_cmd0014_planifiee_en_deux_tours(cmd14):
    premier, second = deux_tours(cmd14)
    cmd14.refresh_from_db()
    assert cmd14.statut == S.EN_PREPARATION
    assert quantites(premier) == {"PV-AB": 120, "BR-20": 2000}
    assert quantites(second) == {"BR-20": 1000}  # par défaut, tout le reste
    assert services.charge(camion("AB-5678-CI"), VENDREDI) == 12
    assert not any(reste for _, reste in services.reste_a_planifier(cmd14))
    with pytest.raises(ErreurMetier, match="déjà planifiée"):
        planifier(cmd14, SAMEDI)


def test_q41_chaque_tour_part_quand_ses_quantites_sont_chargees(cmd14):
    premier, second = deux_tours(cmd14)
    lc = lignes(cmd14)
    tour, a_sortir = services.prochain_tour(cmd14)
    assert tour == premier and a_sortir == {lc["PV-AB"].pk: 120, lc["BR-20"].pk: 2000}
    enregistrer_sortie(u("p.nguessan"), cmd14, {lc["BR-20"].pk: 1000})
    premier.refresh_from_db()
    assert premier.statut == StatutLivraison.PLANIFIEE  # pas encore tout le premier tour
    assert services.prochain_tour(cmd14)[1] == {lc["PV-AB"].pk: 120, lc["BR-20"].pk: 1000}
    enregistrer_sortie(u("p.nguessan"), cmd14, {lc["BR-20"].pk: 1000, lc["PV-AB"].pk: 120})
    premier.refresh_from_db()
    second.refresh_from_db()
    cmd14.refresh_from_db()
    assert premier.statut == StatutLivraison.EN_COURS and premier.chargee_le is not None
    assert second.statut == StatutLivraison.PLANIFIEE and cmd14.statut == S.EN_PREPARATION
    assert services.prochain_tour(cmd14) == (second, {lc["PV-AB"].pk: 0, lc["BR-20"].pk: 1000})
    enregistrer_sortie(u("p.nguessan"), cmd14, {lc["BR-20"].pk: 1000})
    second.refresh_from_db()
    cmd14.refresh_from_db()
    assert second.statut == StatutLivraison.EN_COURS and cmd14.statut == S.EN_LIVRAISON


# ---------------------------------------------------------------- confirmation, facture (RG-23)


def charger_et_livrer_le_premier_tour(cmd14):
    premier, second = deux_tours(cmd14)
    lc = lignes(cmd14)
    enregistrer_sortie(u("p.nguessan"), cmd14, {lc["BR-20"].pk: 2000, lc["PV-AB"].pk: 120})
    services.confirmer_livraison(u("m.traore"), premier, {}, "Awa Diallo", signature=signature())
    premier.refresh_from_db()
    return premier, second


def test_rg23_tour_intermediaire_sans_facture_ni_changement_de_statut(cmd14):
    premier, second = charger_et_livrer_le_premier_tour(cmd14)
    cmd14.refresh_from_db()
    assert premier.statut == StatutLivraison.LIVREE and premier.tour_intermediaire
    assert cmd14.statut == S.EN_PREPARATION
    assert not Facture.objects.filter(commande=cmd14).exists()
    assert services.est_dernier_tour(second) and not services.est_dernier_tour(premier)


def test_rg23_facture_du_total_au_dernier_tour(cmd14):
    premier, second = charger_et_livrer_le_premier_tour(cmd14)
    enregistrer_sortie(u("p.nguessan"), cmd14, {lignes(cmd14)["BR-20"].pk: 1000})
    second.refresh_from_db()
    services.confirmer_livraison(u("i.kone"), second, {}, "Awa Diallo", signature=signature())
    second.refresh_from_db()
    cmd14.refresh_from_db()
    assert not second.tour_intermediaire and cmd14.statut == S.LIVREE
    facture = Facture.objects.get(commande=cmd14)
    assert facture.montant == cmd14.total
    assert Creance.objects.get(facture=facture).montant_du == cmd14.total  # paiement différé (RG-17)


def test_rg23_ecart_au_dernier_tour_facture_le_livre_de_tous_les_tours(cmd14, client):
    premier, second = charger_et_livrer_le_premier_tour(cmd14)
    lc = lignes(cmd14)
    enregistrer_sortie(u("p.nguessan"), cmd14, {lc["BR-20"].pk: 1000})
    second.refresh_from_db()
    ligne = second.lignes.get()
    services.confirmer_livraison(
        u("i.kone"), second, {ligne.pk: (900, services.MOTIF_CASSE)}, "Awa Diallo", signature=signature()
    )
    cmd14.refresh_from_db()
    assert cmd14.statut == S.LIVREE_PARTIELLEMENT
    assert services.quantites_livrees(cmd14) == {lc["BR-20"].pk: 2900, lc["PV-AB"].pk: 120}
    facture = Facture.objects.get(commande=cmd14)
    assert facture.montant == cmd14.total - 100 * lc["BR-20"].prix_applique
    from apps.payments.views import _contexte_facture

    assert {x["l"].produit.code: x["quantite"] for x in _contexte_facture(facture)["lignes"]} == {
        "BR-20": 2900,
        "PV-AB": 120,
    }


# ---------------------------------------------------------------- paiement à la livraison (F-42)


@pytest.fixture
def cmd16_en_deux_tours(demo):
    """CMD-0016 (600 BR-20 + 400 BR-PL, paiement à la livraison), livrée jeudi en deux tours, tout chargé."""
    commande = Commande.objects.get(numero="CMD-0016")
    valider_commande(u("m.kouassi"), commande)
    lc = lignes(commande)
    premier = planifier(commande, JEUDI, {lc["BR-20"].pk: 600})
    second = planifier(commande, JEUDI, {lc["BR-PL"].pk: 400})
    enregistrer_sortie(u("p.nguessan"), commande, {lc["BR-20"].pk: 600, lc["BR-PL"].pk: 400})
    premier.refresh_from_db()
    second.refresh_from_db()
    assert premier.statut == second.statut == StatutLivraison.EN_COURS
    return commande, premier, second


def test_f42_rien_a_encaisser_tant_qu_un_autre_tour_est_en_route(cmd16_en_deux_tours, client):
    commande, premier, second = cmd16_en_deux_tours
    assert services.montant_a_encaisser(premier) == services.montant_a_encaisser(second) == 0
    client.force_login(u("i.kone"))
    tournee = client.get(reverse("deliveries:tournee")).content.decode()
    assert "le paiement se fait à la dernière" in tournee
    page = client.get(reverse("deliveries:confirmer", args=[premier.uuid_client])).content.decode()
    assert 'name="canal"' not in page and "rien à encaisser à ce tour" in page


def test_f42_le_dernier_tour_encaisse_toute_la_commande(cmd16_en_deux_tours, client):
    commande, premier, second = cmd16_en_deux_tours
    services.confirmer_livraison(u("i.kone"), premier, {}, "Jean-Marc Kouadio", signature=signature())
    premier.refresh_from_db()
    with pytest.raises(ErreurMetier, match="plusieurs tours"):
        enregistrer_encaissement(u("i.kone"), premier, 100_000, "ESPECES")
    assert services.montant_a_encaisser(second) == commande.total == 420_000
    client.force_login(u("i.kone"))
    page = client.get(reverse("deliveries:confirmer", args=[second.uuid_client])).content.decode()
    assert 'data-base="240000"' in page  # 600 BR-20 livrées au premier tour, ajoutées au montant
    services.confirmer_livraison(
        u("i.kone"),
        second,
        {},
        "Jean-Marc Kouadio",
        signature=signature(),
        encaissement={"montant": 420_000, "canal": "ESPECES", "reference": "", "uuid_client": None},
    )
    commande.refresh_from_db()
    assert commande.statut == S.LIVREE
    encaissement = Encaissement.objects.get(facture__commande=commande)
    assert encaissement.montant == 420_000 and encaissement.livraison == second


def test_n1_tour_intermediaire_jamais_signale_comme_non_encaisse(cmd16_en_deux_tours, settings):
    commande, premier, second = cmd16_en_deux_tours
    services.confirmer_livraison(u("i.kone"), premier, {}, "Jean-Marc Kouadio", signature=signature())
    services.confirmer_livraison(u("i.kone"), second, {}, "Jean-Marc Kouadio", signature=signature())
    settings.AYKAN_INSTANT_DEMO = "2026-11-06T09:00"  # le lendemain, rien n'est encaissé
    signalees = list(livrees_non_encaissees())
    assert second in signalees and premier not in signalees
    premier.refresh_from_db()
    with pytest.raises(ErreurMetier, match="plusieurs tours"):
        passer_en_creance(u("m.kouassi"), premier)
    passer_en_creance(u("m.kouassi"), second)
    assert Creance.objects.get(facture__commande=commande).montant_du == 420_000


# ---------------------------------------------------------------- écrans


def test_q41_ecran_planification_maquette_et_quantites_du_tour(demo, client):
    client.force_login(u("m.kouassi"))
    page = client.get(reverse("deliveries:planification")).content.decode()
    assert "plus qu'un camion. Il faudra deux camions ou deux tours." in page  # maquette Planification
    assert "Bloquée jusqu'à l'accord du gérant sur le plafond de crédit" in page
    commande = Commande.objects.get(numero="CMD-0014")
    decider_accord(u("s.aka"), commande, True)
    valider_commande(u("m.kouassi"), commande)
    reponse = client.get(reverse("deliveries:planification") + "?commande=CMD-0014")
    page = reponse.content.decode()
    lc = lignes(commande)
    assert "Quantités de ce tour" in page and f'name="qte_{lc["PV-AB"].pk}"' in page
    # 13 palettes ne tiennent dans aucun camion : le plus libre ce jour-là est proposé, rempli en palettes pleines.
    initial = reponse.context["form"].initial  # samedi 7 (date souhaitée) : les deux camions sont vides
    assert initial["camion"] == camion("AB-1234-CI").pk
    assert (initial[f"qte_{lc['PV-AB'].pk}"], initial[f"qte_{lc['BR-20'].pk}"]) == (120, 2000)
    Commande.objects.filter(pk=commande.pk).update(date_souhaitee=VENDREDI)  # AB-1234-CI y porte déjà CMD-0010
    initial = client.get(reverse("deliveries:planification") + "?commande=CMD-0014").context["form"].initial
    assert initial["camion"] == camion("AB-5678-CI").pk
    assert (initial[f"qte_{lc['PV-AB'].pk}"], initial[f"qte_{lc['BR-20'].pk}"]) == (120, 2000)
    reponse = client.post(
        reverse("deliveries:planification"),
        {
            "commande": "CMD-0014",
            "repartir": "1",
            "jour": "2026-11-06",
            "camion": camion("AB-5678-CI").pk,
            "chauffeur": chauffeur("Traoré Moussa").pk,
            f"qte_{lc['PV-AB'].pk}": "120",
            f"qte_{lc['BR-20'].pk}": "2 000",
        },
    )
    assert reponse.status_code == 302
    assert quantites(commande.livraisons.get()) == {"PV-AB": 120, "BR-20": 2000}
    page = client.get(reverse("deliveries:planification")).content.decode()
    assert "Reste à planifier" in page and "tour 1" in page


def test_q41_ecran_sorties_propose_le_tour_a_charger(cmd14, client):
    deux_tours(cmd14)
    client.force_login(u("p.nguessan"))
    page = client.get(reverse("stock:sorties") + "?commande=CMD-0014").content.decode()
    lc = lignes(cmd14)
    assert "Livraison en plusieurs tours" in page
    assert f'name="ligne-{lc["BR-20"].pk}" value="2' in page  # 2 000 pour le premier tour, pas 3 000
