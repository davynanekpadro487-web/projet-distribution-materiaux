"""Livrée, jamais encaissée : le bureau est prévenu et le dû passe en créance (F-42, F-46, F-48, RG-17, audit N1).

Avant : une livraison payable à la livraison, confirmée sans encaissement, sortait de l'écran du chauffeur le
lendemain, et rien ne prévenait le bureau : 750 000 FCFA pouvaient être oubliés. Maintenant :

- le chauffeur la retrouve dans ses encaissements pendant 7 jours ;
- le gérant voit l'alerte « Livrée, non encaissée » dès le lendemain ;
- le commercial passe le dû en créance, suivie comme les autres (relance, paiement du reste, encours).
"""

import uuid
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.core.tests.test_hors_ligne import connecte, poster, signature
from apps.dashboard.services import alertes
from apps.deliveries import services as livraisons
from apps.deliveries.models import Livraison
from apps.payments import services
from apps.payments.models import Creance, Facture, StatutFacture

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def l12():
    return Livraison.objects.get(commande__numero="CMD-0012")


@pytest.fixture
def livree_hier(demo, settings):
    """CMD-0012 (750 000 FCFA à la livraison) livrée le 05/11 sans encaissement ; on est le vendredi 6."""
    livraison = l12()
    livraisons.confirmer_livraison(u("i.kone"), livraison, {}, "Yao Konan", signature=signature())
    settings.AYKAN_INSTANT_DEMO = "2026-11-06T09:15"
    livraison.refresh_from_db()
    return livraison


def non_encaissees():
    return [a for a in alertes() if a.type == "livraison_non_encaissee"]


def test_n1_jeu_de_demonstration_sans_livraison_oubliee(demo):
    assert not non_encaissees()
    assert not services.livrees_non_encaissees().exists()


def test_f48_n1_pas_d_alerte_le_jour_meme(demo):
    livraisons.confirmer_livraison(u("i.kone"), l12(), {}, "Yao Konan", signature=signature())
    assert not non_encaissees()  # le chauffeur peut encore encaisser dans la journée


def test_f48_n1_alerte_le_lendemain(livree_hier):
    (alerte,) = non_encaissees()
    assert alerte.gravite == "danger" and alerte.objet == livree_hier
    assert alerte.valeurs == {"du": 750_000, "date": date(2026, 11, 5)}


def test_f48_n1_alerte_affichee_au_gerant(livree_hier, client):
    client.force_login(u("s.aka"))
    page = client.get(reverse("dashboard:accueil")).content.decode()
    assert "Livrée, non encaissée" in page and "CMD-0012" in page
    assert reverse("orders:detail", args=["CMD-0012"]) in page


def test_f42_n1_le_chauffeur_retrouve_la_livraison_d_hier_et_l_encaisse(livree_hier, client):
    client.force_login(u("i.kone"))
    url = reverse("deliveries:encaissements")
    page = client.get(url).content.decode()
    assert "CMD-0012" in page and "Livrée le 05/11" in page
    reponse = client.post(
        url,
        {
            "livraison": str(livree_hier.uuid_client),
            "montant": "750 000",
            "canal": "ESPECES",
            "reference": "",
            "uuid_client": str(uuid.uuid4()),
        },
    )
    assert reponse.status_code == 302
    assert livree_hier.encaissements.get().montant == 750_000
    assert not non_encaissees()


def test_f42_n1_au_dela_de_7_jours_la_livraison_n_est_plus_proposee_au_chauffeur(livree_hier, client, settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-13T09:00"
    client.force_login(u("i.kone"))
    assert "CMD-0012" not in client.get(reverse("deliveries:encaissements")).content.decode()
    assert non_encaissees()  # le bureau, lui, la voit toujours


def test_f46_rg17_n1_le_commercial_passe_le_du_en_creance(livree_hier):
    creance = services.passer_en_creance(u("m.kouassi"), livree_hier)
    facture = Facture.objects.get(commande__numero="CMD-0012")
    assert (creance.facture, creance.montant_du, creance.echeance) == (facture, 750_000, date(2026, 11, 5))
    assert creance in services.liste_de_relance()  # relancée comme les autres (F-46)
    trace = JournalAction.objects.get(action=Action.MISE_EN_CREANCE)
    assert trace.objet == "CMD-0012" and trace.utilisateur.username == "m.kouassi"
    assert "750" in trace.detail
    assert not non_encaissees() and not services.livrees_non_encaissees().exists()


def test_f42_n1_apres_passage_en_creance_le_chauffeur_n_encaisse_plus(livree_hier, client):
    services.passer_en_creance(u("m.kouassi"), livree_hier)
    with pytest.raises(ErreurMetier, match="en créance"):
        services.enregistrer_encaissement(u("i.kone"), livree_hier, 750_000, "ESPECES")
    client.force_login(u("i.kone"))
    assert "CMD-0012" not in client.get(reverse("deliveries:encaissements")).content.decode()


def test_f42_n1_hors_ligne_apres_passage_en_creance_saisie_refusee(livree_hier):
    services.passer_en_creance(u("m.kouassi"), livree_hier)
    client, jeton = connecte("i.kone")
    saisie = {
        "livraison": str(livree_hier.uuid_client),
        "montant": 750_000,
        "canal": "ESPECES",
        "uuid_client": str(uuid.uuid4()),
    }
    reponse = poster(client, jeton, reverse("api:encaissement"), saisie)
    assert reponse.status_code == 422 and "en créance" in reponse.json()["erreur"]


def test_f44_n1_la_creance_se_regle_comme_les_autres(livree_hier):
    creance = services.passer_en_creance(u("m.kouassi"), livree_hier)
    facture = creance.facture
    services.enregistrer_paiement(u("m.kouassi"), facture, 750_000, "ESPECES")
    facture.refresh_from_db()
    creance.refresh_from_db()
    assert facture.statut == StatutFacture.PAYEE and creance.montant_du == 0


@pytest.mark.parametrize("identifiant", ["s.aka", "i.kone", "p.nguessan", "a.coulibaly"])
def test_rg09_n1_seul_le_commercial_passe_en_creance(livree_hier, identifiant):
    with pytest.raises(ErreurMetier, match="commercial"):
        services.passer_en_creance(u(identifiant), livree_hier)
    assert not Creance.objects.filter(facture__commande__numero="CMD-0012").exists()


def test_n1_passage_refuse_si_deja_encaissee(livree_hier):
    services.enregistrer_encaissement(u("i.kone"), livree_hier, 750_000, "ESPECES")
    with pytest.raises(ErreurMetier, match="encaissement"):
        services.passer_en_creance(u("m.kouassi"), livree_hier)


def test_n1_passage_refuse_deux_fois(livree_hier):
    services.passer_en_creance(u("m.kouassi"), livree_hier)
    with pytest.raises(ErreurMetier, match="déjà en créance"):
        services.passer_en_creance(u("m.kouassi"), livree_hier)
    assert Creance.objects.filter(facture__commande__numero="CMD-0012").count() == 1


def test_n1_passage_refuse_si_pas_livree(demo):
    with pytest.raises(ErreurMetier, match="pas encore livrée"):
        services.passer_en_creance(u("m.kouassi"), l12())


def test_n1_passage_refuse_en_paiement_differe(demo, settings):
    from apps.orders.models import Commande
    from apps.stock.services import enregistrer_sortie

    commande = Commande.objects.get(numero="CMD-0010")  # différé à 30 jours
    enregistrer_sortie(u("p.nguessan"), commande, {ligne.pk: ligne.quantite for ligne in commande.lignes.all()})
    l10 = Livraison.objects.get(commande=commande)
    livraisons.confirmer_livraison(u("i.kone"), l10, {}, "Jean-Marc Kouadio", signature=signature())
    with pytest.raises(ErreurMetier, match="différé"):
        services.passer_en_creance(u("m.kouassi"), l10)


def test_f43_n1_ecran_de_rapprochement_liste_et_passe_en_creance(livree_hier, client):
    client.force_login(u("m.kouassi"))
    page = client.get(reverse("payments:encaissements")).content.decode()
    assert "Livrées, non encaissées" in page and "CMD-0012" in page
    url = reverse("payments:passer_en_creance", args=[livree_hier.uuid_client])
    assert f'action="{url}"' in page
    reponse = client.post(url)
    assert reponse.status_code == 302 and reponse.url == reverse("payments:encaissements")
    assert Creance.objects.get(facture__commande__numero="CMD-0012").montant_du == 750_000
    page = client.get(reverse("payments:encaissements")).content.decode()
    assert "Livrées, non encaissées" not in page


def test_rg09_n1_lien_direct_refuse_au_gerant(livree_hier, client):
    client.force_login(u("s.aka"))
    reponse = client.post(reverse("payments:passer_en_creance", args=[livree_hier.uuid_client]))
    assert reponse.status_code == 403
    assert not Creance.objects.filter(facture__commande__numero="CMD-0012").exists()


def test_n1_passage_en_creance_en_get_refuse(livree_hier, client):
    client.force_login(u("m.kouassi"))
    assert client.get(reverse("payments:passer_en_creance", args=[livree_hier.uuid_client])).status_code == 405
