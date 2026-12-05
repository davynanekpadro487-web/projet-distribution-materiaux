"""Répétition de la soutenance : la journée du jeudi 5 novembre jouée en entier (docs/DEMONSTRATION.md).

Chaque étape du scénario est jouée dans l'ordre conseillé, avec les chiffres annoncés dans le document
(F-18, F-23, F-38, F-43, F-47, F-48, RG-08, RG-15, RG-16, RG-18).
"""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Produit
from apps.clients.models import Client
from apps.clients.services import valider_compte
from apps.dashboard.services import alertes, indicateurs, resoudre_ecart
from apps.deliveries import services as livraisons
from apps.deliveries.models import Livraison
from apps.deliveries.tests.test_livraisons import signature
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import decider_accord, valider_commande
from apps.payments.models import Encaissement, Facture, StatutFacture
from apps.payments.services import confirmer_encaissement, total_a_echoir, total_echu
from apps.stock.services import enregistrer_sortie, stock_disponible, stock_physique, valider_inventaire

pytestmark = pytest.mark.django_db
S = StatutCommande


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    return settings


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def a_heure(settings, heure):
    settings.AYKAN_INSTANT_DEMO = f"2026-11-05T{heure}"


def test_journee_de_demonstration(demo):
    br15, br20, brpl, pvab = (Produit.objects.get(code=c) for c in ("BR-15", "BR-20", "BR-PL", "PV-AB"))

    # 10:42 — état de départ.
    assert [a.type for a in alertes()] == ["ecart_encaissement", "accord_credit", "creances_echues", "stock_minimal"]
    assert (total_echu(), total_a_echoir()) == (2_398_000, 918_800)

    # 11:05 — Koné Ibrahim livre CMD-0012 (ici en ligne ; hors ligne, voir test_e2e_hors_ligne).
    a_heure(demo, "11:05")
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    livraisons.confirmer_livraison(
        u("i.kone"),
        l12,
        {l12.lignes.get().pk: (2460, livraisons.MOTIF_CASSE)},
        "Yao Konan",
        signature=signature(),
        encaissement={"montant": 738_000, "canal": "WAVE", "reference": "WV-58A21K"},
    )
    assert Facture.objects.get(commande__numero="CMD-0012").numero == "FAC-0101"
    assert stock_physique(br15) == 5380  # la casse en transport n'est pas une sortie (RG-06)

    # 11:15 — Paul N'Guessan valide le comptage de BR-PL saisi à 08:15 : écart −40, le gérant est alerté.
    a_heure(demo, "11:15")
    inventaire = valider_inventaire(u("p.nguessan"), brpl, 2260, "Casse non déclarée")
    assert (inventaire.qte_theorique, inventaire.ecart, inventaire.ecart_pourcent) == (2300, -40, -1.7)
    assert ("ecart_inventaire", str(inventaire)) in [(a.type, str(a.objet)) for a in alertes()]

    # 11:30 — le gérant accorde le dépassement de CMD-0014, Marie Kouassi la valide : le stock est réservé.
    a_heure(demo, "11:30")
    cmd14 = Commande.objects.get(numero="CMD-0014")
    decider_accord(u("s.aka"), cmd14, True, "Client régulier depuis mars")
    valider_commande(u("m.kouassi"), cmd14)
    assert Commande.objects.get(numero="CMD-0014").statut == S.VALIDEE
    assert (stock_disponible(br20), stock_disponible(pvab)) == (2600, 700)  # BR-20 passe sous son seuil de 5 000

    # 11:40 — Marie Kouassi valide le compte portail de SCI Les Palmiers.
    a_heure(demo, "11:40")
    sci = Client.objects.get(nom_raison="SCI Les Palmiers")
    valider_compte(u("m.kouassi"), sci)

    # 13:00 — Paul charge CMD-0013 ; 13:40 — Koné la livre à Mme Aya Koffi, 202 500 en espèces.
    a_heure(demo, "13:00")
    cmd13 = Commande.objects.get(numero="CMD-0013")
    enregistrer_sortie(u("p.nguessan"), cmd13, {cmd13.lignes.get().pk: 450})
    a_heure(demo, "13:40")
    l13 = Livraison.objects.get(commande=cmd13)
    livraisons.confirmer_livraison(
        u("i.kone"),
        l13,
        {},
        "Aya Koffi",
        signature=signature(),
        encaissement={"montant": 202_500, "canal": "ESPECES", "reference": ""},
    )
    assert Facture.objects.get(commande=cmd13).numero == "FAC-0102"
    assert stock_physique(brpl) == stock_disponible(brpl) == 1810

    # 17:30 — Marie Kouassi confirme les encaissements du jour : 940 500, sans écart.
    a_heure(demo, "17:30")
    du_jour = Encaissement.objects.filter(confirme=False, livraison__isnull=False)
    assert sum(e.montant for e in du_jour) == 940_500
    for e in du_jour:
        confirmer_encaissement(u("m.kouassi"), e, e.montant)
    assert {f.statut for f in Facture.objects.filter(numero__in=["FAC-0101", "FAC-0102"])} == {StatutFacture.PAYEE}
    assert Commande.objects.get(numero="CMD-0013").statut == S.CLOTUREE

    # 17:45 — le gérant résout l'écart de caisse de CMD-0009.
    a_heure(demo, "17:45")
    ecart = Encaissement.objects.get(livraison__commande__numero="CMD-0009")
    resoudre_ecart(u("s.aka"), ecart, "Explication du chauffeur vérifiée")

    # Fin de journée : ce que le gérant voit sur son tableau de bord.
    jour = indicateurs("jour")
    assert jour["ventes"] == 268_800 + 738_000 + 202_500
    assert sorted(a.type for a in alertes()) == [
        "creances_echues",
        "ecart_inventaire",
        "stock_minimal",
        "stock_minimal",
    ]
    assert {str(a.objet).split(" ")[0] for a in alertes() if a.type == "stock_minimal"} == {"BR-20", "BR-PL"}
    assert (total_echu(), total_a_echoir()) == (2_398_000, 918_800)  # payées à la livraison : pas de créance
