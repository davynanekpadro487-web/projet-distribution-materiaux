"""Encaissement à la livraison : qui, quand, combien de fois, et pas plus que le dû (F-42, RG-16, RG-22).

Audit A4 et B5 : le service acceptait l'encaissement d'un autre chauffeur, avant la livraison, plusieurs
fois pour la même livraison, et un montant supérieur à la facture.
"""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.deliveries import services
from apps.deliveries.models import Livraison, StatutLivraison
from apps.payments.models import Encaissement, Facture
from apps.payments.services import enregistrer_encaissement

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def livraison(numero):
    return Livraison.objects.get(commande__numero=numero)


def livrer_12(**encaissement):
    l12 = livraison("CMD-0012")
    services.confirmer_livraison(
        u("i.kone"), l12, {}, "Yao Konan", signature=signature(), encaissement=encaissement or None
    )
    l12.refresh_from_db()
    return l12


def test_f42_rg22_encaissement_par_le_chauffeur_de_la_livraison_seulement(demo):
    l12 = livrer_12()
    with pytest.raises(ErreurMetier, match="autre chauffeur"):
        enregistrer_encaissement(u("m.traore"), l12, 750_000, "ESPECES")
    assert not Encaissement.objects.filter(livraison=l12).exists()
    enregistrer_encaissement(u("i.kone"), l12, 750_000, "ESPECES")
    assert Encaissement.objects.get(livraison=l12).chauffeur.utilisateur == u("i.kone")


def test_f42_rg22_api_refuse_l_encaissement_d_un_autre_chauffeur(demo):
    l12 = livrer_12()
    client, jeton = connecte("m.traore")
    donnees = {
        "livraison": str(l12.uuid_client),
        "montant": 750_000,
        "canal": "ESPECES",
        "uuid_client": str(uuid.uuid4()),
    }
    reponse = poster(client, jeton, reverse("api:encaissement"), donnees)
    assert reponse.status_code == 422 and "autre chauffeur" in reponse.json()["erreur"]
    assert not Encaissement.objects.filter(livraison=l12).exists()


def test_f42_pas_d_encaissement_avant_la_livraison(demo):
    l13 = livraison("CMD-0013")  # validée, pas encore chargée
    with pytest.raises(ErreurMetier, match="pas encore livrée"):
        enregistrer_encaissement(u("i.kone"), l13, 202_500, "ESPECES")
    assert not Encaissement.objects.filter(livraison=l13).exists()


def test_f42_un_seul_encaissement_par_livraison(demo):
    l12 = livrer_12(montant=750_000, canal="ESPECES", uuid_client=str(uuid.uuid4()))
    with pytest.raises(ErreurMetier, match="déjà enregistré"):
        enregistrer_encaissement(u("i.kone"), l12, 750_000, "ESPECES", uuid_client=uuid.uuid4())
    assert Encaissement.objects.filter(livraison=l12).count() == 1
    # CMD-0009, livrée la veille, a déjà son encaissement (450 000 déclarés).
    l09 = livraison("CMD-0009")
    with pytest.raises(ErreurMetier, match="déjà enregistré"):
        enregistrer_encaissement(u("i.kone"), l09, 50_000, "ESPECES")


def test_f42_renvoi_de_la_meme_saisie_reste_sans_doublon(demo):
    """La garde « un seul encaissement » ne casse pas l'idempotence : la même clé renvoie le même (NF-06)."""
    cle = uuid.uuid4()
    l12 = livrer_12(montant=750_000, canal="ESPECES", uuid_client=str(cle))
    premier = Encaissement.objects.get(livraison=l12)
    assert enregistrer_encaissement(u("i.kone"), l12, 750_000, "ESPECES", uuid_client=cle).pk == premier.pk


def test_rg16_montant_declare_superieur_au_du_refuse(demo):
    l12 = livraison("CMD-0012")
    ligne = l12.lignes.get()
    # 2 460 livrées sur 2 500 : 738 000 dus. Le chauffeur déclare les 750 000 prévus.
    with pytest.raises(ErreurMetier, match="dépasse le dû de CMD-0012"):
        services.confirmer_livraison(
            u("i.kone"),
            l12,
            {ligne.pk: (2460, services.MOTIF_CASSE)},
            "Yao Konan",
            signature=signature(),
            encaissement={"montant": 750_000, "canal": "ESPECES"},
        )
    l12.refresh_from_db()
    assert l12.statut == StatutLivraison.EN_COURS  # rien n'est enregistré : il corrige et recommence
    assert not Facture.objects.filter(commande__numero="CMD-0012").exists()
    services.confirmer_livraison(
        u("i.kone"),
        l12,
        {ligne.pk: (2460, services.MOTIF_CASSE)},
        "Yao Konan",
        signature=signature(),
        encaissement={"montant": 738_000, "canal": "ESPECES"},
    )
    assert Encaissement.objects.get(livraison=l12).montant == 738_000


def test_rg16_encaissement_apres_coup_limite_au_du(demo):
    l12 = livrer_12()
    with pytest.raises(ErreurMetier, match="750 000 FCFA au plus"):
        enregistrer_encaissement(u("i.kone"), l12, 750_001, "ESPECES")
    assert not Encaissement.objects.filter(livraison=l12).exists()


# ---------------------------------------------------------------- audit A5 : paiement partiel à la livraison


def test_rg17_reste_d_un_paiement_partiel_a_la_livraison_devient_une_creance(demo):
    from apps.clients.services import encours
    from apps.core.models import Action, JournalAction
    from apps.payments.models import Creance, StatutFacture
    from apps.payments.services import confirmer_encaissement, liste_de_relance

    l12 = livrer_12(montant=500_000, canal="ESPECES")  # 750 000 dus, le client n'a que 500 000
    lagune = l12.commande.client
    avant = encours(lagune)
    assert not Creance.objects.filter(facture__commande=l12.commande).exists()  # rien tant que le bureau n'a pas vu
    confirmer_encaissement(u("m.kouassi"), Encaissement.objects.get(livraison=l12), 500_000)
    facture = Facture.objects.get(commande=l12.commande)
    assert facture.statut == StatutFacture.PARTIELLE
    creance = Creance.objects.get(facture=facture)
    assert (creance.montant_du, creance.echeance, creance.client) == (250_000, facture.date, lagune)
    assert creance in liste_de_relance() and encours(lagune) == avant + 250_000
    detail = JournalAction.objects.filter(action=Action.CONFIRMATION_ENCAISSEMENT, objet="CMD-0012").get().detail
    assert "reste de 250 000 FCFA en créance" in detail


def test_rg17_cloture_avec_le_reste_en_creance_puis_paiement_du_reste(demo):
    from apps.orders.models import StatutCommande
    from apps.orders.services import cloturer_commande
    from apps.payments.models import Creance, StatutFacture
    from apps.payments.services import confirmer_encaissement, enregistrer_paiement

    l12 = livrer_12(montant=500_000, canal="ESPECES")
    confirmer_encaissement(u("m.kouassi"), Encaissement.objects.get(livraison=l12), 500_000)
    commande = cloturer_commande(u("m.kouassi"), l12.commande)
    assert commande.statut == StatutCommande.CLOTUREE
    facture = Facture.objects.get(commande=commande)
    enregistrer_paiement(u("m.kouassi"), facture, 250_000, "ESPECES")
    facture.refresh_from_db()
    assert facture.statut == StatutFacture.PAYEE and Creance.objects.get(facture=facture).montant_du == 0


def test_rg17_paiement_complet_sans_creance(demo):
    from apps.orders.models import StatutCommande
    from apps.payments.models import Creance
    from apps.payments.services import confirmer_encaissement

    l12 = livrer_12(montant=750_000, canal="ESPECES")
    confirmer_encaissement(u("m.kouassi"), Encaissement.objects.get(livraison=l12), 750_000)
    l12.commande.refresh_from_db()
    assert l12.commande.statut == StatutCommande.CLOTUREE  # clôture automatique, inchangée
    assert not Creance.objects.filter(facture__commande=l12.commande).exists()


def test_rg16_cloture_refusee_avec_le_bon_motif(demo):
    from apps.orders.services import cloturer_commande

    l12 = livrer_12()
    with pytest.raises(ErreurMetier, match="Aucun encaissement n'est enregistré pour CMD-0012"):
        cloturer_commande(u("m.kouassi"), l12.commande)
    enregistrer_encaissement(u("i.kone"), l12, 500_000, "ESPECES")
    with pytest.raises(ErreurMetier, match="pas encore confirmé"):
        cloturer_commande(u("m.kouassi"), l12.commande)
