"""Retrait au dépôt : remise au client par le magasinier (F-16, RG-12, RG-23, F-44, audit N2, Q70).

Une commande en « retrait au dépôt » passait « En livraison » à la sortie, puis plus rien : ni remise, ni
facture, ni encaissement, ni clôture. Le magasinier la remet désormais au client contre une preuve, la facture
est émise, et le commercial enregistre le paiement au bureau.
"""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.tests.test_hors_ligne import signature
from apps.deliveries import services
from apps.deliveries.models import Livraison, StatutLivraison
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import cloturer_commande, valider_commande
from apps.payments.models import Creance, Facture, StatutFacture
from apps.payments.services import enregistrer_encaissement
from apps.stock.services import enregistrer_sortie

pytestmark = pytest.mark.django_db
S = StatutCommande


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


@pytest.fixture
def retrait(demo):
    """CMD-0016 (600 BR-20 + 400 BR-PL, 420 000 FCFA, payée au retrait), validée puis sortie du stock."""
    Commande.objects.filter(numero="CMD-0016").update(mode_reception="RETRAIT", adresse_livraison="")
    commande = Commande.objects.get(numero="CMD-0016")
    valider_commande(u("m.kouassi"), commande)
    lignes = {ligne.produit.code: ligne for ligne in commande.lignes.select_related("produit")}
    enregistrer_sortie(u("p.nguessan"), commande, {lignes["BR-20"].pk: 600, lignes["BR-PL"].pk: 400})
    commande.refresh_from_db()
    assert commande.statut == S.EN_LIVRAISON
    return commande


def remettre(commande, **kwargs):
    kwargs.setdefault("signature", signature())
    return services.remettre_au_depot(u("p.nguessan"), commande, kwargs.pop("nom", "Jean-Marc Kouadio"), **kwargs)


def test_n2_retrait_remis_au_client_facture_emise(retrait):
    assert list(services.retraits_a_remettre()) == [retrait]
    livraison = remettre(retrait)
    retrait.refresh_from_db()
    assert retrait.statut == S.LIVREE
    assert livraison.remise_au_depot and livraison.chauffeur is None
    assert livraison.statut == StatutLivraison.LIVREE and livraison.signature
    assert {x.ligne_commande.produit.code: x.qte_livree for x in livraison.lignes.all()} == {"BR-20": 600, "BR-PL": 400}
    facture = Facture.objects.get(commande=retrait)
    assert facture.montant == retrait.total == 420_000 and facture.echeance is None
    assert not services.retraits_a_remettre().exists()


def test_n2_remise_refusee_avant_la_sortie_complete(demo):
    Commande.objects.filter(numero="CMD-0016").update(mode_reception="RETRAIT", adresse_livraison="")
    commande = Commande.objects.get(numero="CMD-0016")
    valider_commande(u("m.kouassi"), commande)
    with pytest.raises(ErreurMetier, match="sortez d'abord toute la commande"):
        remettre(commande)


def test_n2_remise_reservee_au_magasinier_avec_preuve(retrait):
    with pytest.raises(ErreurMetier, match="magasinier"):
        services.remettre_au_depot(u("m.kouassi"), retrait, "Jean-Marc Kouadio", signature=signature())
    with pytest.raises(ErreurMetier, match="preuve de remise est obligatoire"):
        remettre(retrait, signature="")
    with pytest.raises(ErreurMetier, match="nom de la personne"):
        remettre(retrait, nom=" ")
    assert not retrait.livraisons.exists()


def test_n2_une_seule_remise(retrait):
    remettre(retrait)
    with pytest.raises(ErreurMetier):
        remettre(retrait)
    assert Livraison.objects.filter(commande=retrait).count() == 1


def test_n2_commande_livree_par_camion_non_remise_au_depot(demo):
    commande = Commande.objects.get(numero="CMD-0016")  # livraison par camion
    valider_commande(u("m.kouassi"), commande)
    with pytest.raises(ErreurMetier, match="le chauffeur confirme"):
        remettre(commande)


def test_n2_pas_d_encaissement_du_chauffeur_sur_une_remise(retrait):
    livraison = remettre(retrait)
    with pytest.raises(ErreurMetier, match="paiement se règle au bureau|autre chauffeur"):
        enregistrer_encaissement(u("i.kone"), livraison, 420_000, "ESPECES")


def test_n2_retrait_en_differe_ouvre_la_creance(retrait):
    Commande.objects.filter(pk=retrait.pk).update(mode_reglement="DIFFERE")
    retrait.refresh_from_db()
    remettre(retrait)
    facture = Facture.objects.get(commande=retrait)
    assert facture.echeance is not None
    assert Creance.objects.get(facture=facture).montant_du == 420_000


# ---------------------------------------------------------------- écrans


def test_n2_ecran_sorties_et_remise(retrait, client):
    client.force_login(u("p.nguessan"))
    page = client.get(reverse("stock:sorties")).content.decode()
    assert "À remettre au client" in page and reverse("deliveries:remise", args=["CMD-0016"]) in page
    url = reverse("deliveries:remise", args=["CMD-0016"])
    page = client.get(url).content.decode()
    assert 'id="signature"' in page and "Remettre au client" in page
    reponse = client.post(url, {"nom_receptionnaire": "", "signature": signature()})
    assert reponse.status_code == 400 and "emporte la commande" in reponse.content.decode()
    reponse = client.post(url, {"nom_receptionnaire": "Jean-Marc Kouadio", "signature": signature()})
    assert reponse.status_code == 302
    retrait.refresh_from_db()
    assert retrait.statut == S.LIVREE
    assert client.get(url).status_code == 404  # plus à remettre


def test_n2_remise_interdite_aux_autres_roles(retrait, client):
    url = reverse("deliveries:remise", args=["CMD-0016"])
    for identifiant in ("m.kouassi", "i.kone", "s.aka"):
        client.force_login(u(identifiant))
        assert client.post(url, {"nom_receptionnaire": "X", "signature": signature()}).status_code == 403
    retrait.refresh_from_db()
    assert retrait.statut == S.EN_LIVRAISON


def test_n2_paiement_au_bureau_puis_cloture(retrait, client):
    remettre(retrait)
    client.force_login(u("m.kouassi"))
    page = client.get(reverse("orders:detail", args=["CMD-0016"])).content.decode()
    assert "Paiement au bureau" in page and "Remise au dépôt" in page
    assert "Au retrait, au bureau" in page and "<dd>À la livraison" not in page  # Q70 : pas « à la livraison »
    url = reverse("payments:paiement_au_bureau", args=["CMD-0016"])
    client.post(url, {"montant": "420 000", "canal": "WAVE", "reference": ""})
    facture = Facture.objects.get(commande=retrait)
    assert facture.statut != StatutFacture.PAYEE  # référence Wave manquante
    client.post(url, {"montant": "420 000", "canal": "ESPECES", "reference": ""})
    facture.refresh_from_db()
    assert facture.statut == StatutFacture.PAYEE
    page = client.get(reverse("orders:detail", args=["CMD-0016"])).content.decode()
    assert "Paiement au bureau" not in page
    # F-05 : l'historique de la commande reprend l'émission de sa facture et le paiement, journalisés sous FAC-xxxx.
    historique = page.split('id="titre-historique"')[1]
    assert "Facture émise" in historique and "Paiement de facture" in historique
    assert "reçus de Kouadio Bâtiment" in historique
    cloturer_commande(u("m.kouassi"), retrait)
    retrait.refresh_from_db()
    assert retrait.statut == S.CLOTUREE


def test_n2_paiement_au_bureau_reserve_au_commercial(retrait, client):
    remettre(retrait)
    client.force_login(u("p.nguessan"))
    url = reverse("payments:paiement_au_bureau", args=["CMD-0016"])
    assert client.post(url, {"montant": "420 000", "canal": "ESPECES"}).status_code == 403
    assert Facture.objects.get(commande=retrait).statut != StatutFacture.PAYEE


def test_n2_bon_de_remise_sans_camion(retrait, client, monkeypatch):
    import weasyprint

    rendus = []

    class FauxHTML:
        def __init__(self, string, base_url):
            rendus.append(string)

        def write_pdf(self):
            return b"%PDF-"

    monkeypatch.setattr(weasyprint, "HTML", FauxHTML)
    livraison = remettre(retrait)
    client.force_login(u("m.kouassi"))
    assert client.get(reverse("deliveries:bon", args=[livraison.uuid_client])).status_code == 200
    assert "Remise au dépôt" in rendus[0] and "Camion" not in rendus[0]


def test_q70_le_client_voit_un_paiement_au_retrait(retrait, client):
    """Portail : un retrait en cours se règle au retrait, pas « à la livraison » (Q70)."""
    client.force_login(u("kouadio.batiment"))
    page = client.get(reverse("portal:suivi")).content.decode()
    carte = page.split("CMD-0016")[1].split("</article>")[0]
    assert "à régler au retrait" in carte and "à la livraison" not in carte
