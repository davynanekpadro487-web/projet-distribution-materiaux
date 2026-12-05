"""Sprint 3 : planification, livraison, facture, encaissement, rapprochement.

F-36 à F-38, F-42, F-43, RG-06, RG-12, RG-16, RG-23.

Le parcours suit « Après 10:42 » du jeu de démonstration : CMD-0012 à 11:05, CMD-0013 à 13:40,
puis le rapprochement de fin de journée (940 500 FCFA).
"""

import base64
import io
from datetime import date, time

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from PIL import Image, ImageDraw

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.dashboard.services import alertes
from apps.deliveries import services
from apps.deliveries.models import Camion, Chauffeur, Livraison, StatutLivraison
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import valider_commande
from apps.payments.models import Encaissement, Facture, StatutFacture
from apps.payments.services import confirmer_encaissement, enregistrer_encaissement
from apps.stock.models import Casse, MouvementStock
from apps.stock.services import enregistrer_sortie, stock_physique

pytestmark = pytest.mark.django_db
S = StatutCommande


def signature():
    image = Image.new("RGB", (200, 80), "white")
    ImageDraw.Draw(image).line([(10, 60), (60, 20), (120, 65), (190, 15)], fill="black", width=3)
    tampon = io.BytesIO()
    image.save(tampon, format="PNG")
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def livraison(numero):
    return Livraison.objects.get(commande__numero=numero, statut__in=services.ACTIVES)


def charger(numero):
    commande = Commande.objects.get(numero=numero)
    enregistrer_sortie(u("p.nguessan"), commande, {ligne.pk: ligne.quantite for ligne in commande.lignes.all()})


def test_parcours_complet_de_la_journee(demo, client):
    kone = u("i.kone")
    br15 = Produit.objects.get(code="BR-15")
    # 11:05 — CMD-0012 : 2 460 livrées sur 2 500, 40 cassées en transport, Wave 738 000.
    l12 = livraison("CMD-0012")
    ligne = l12.lignes.get()
    services.confirmer_livraison(
        kone,
        l12,
        {ligne.pk: (2460, services.MOTIF_CASSE)},
        "Yao Konan",
        signature=signature(),
        encaissement={"montant": 738_000, "canal": "WAVE", "reference": "WV-58A21K"},
    )
    l12.refresh_from_db()
    assert l12.statut == StatutLivraison.LIVREE_PARTIELLEMENT and l12.signature
    assert Commande.objects.get(numero="CMD-0012").statut == S.LIVREE_PARTIELLEMENT
    casse = Casse.objects.get(type="TRANSPORT")
    assert (casse.quantite, casse.mouvement, casse.livraison) == (40, None, l12)
    assert stock_physique(br15) == 5380  # RG-06 : aucune nouvelle sortie
    fac101 = Facture.objects.get(numero="FAC-0101")
    assert (fac101.montant, fac101.statut, fac101.echeance) == (738_000, StatutFacture.IMPAYEE, None)

    # 13:40 — CMD-0013 : chargée au dépôt, livrée, 202 500 en espèces.
    charger("CMD-0013")
    l13 = livraison("CMD-0013")
    assert l13.statut == StatutLivraison.EN_COURS
    services.confirmer_livraison(
        kone,
        l13,
        {},
        "Aya Koffi",
        signature=signature(),
        encaissement={"montant": 202_500, "canal": "ESPECES", "reference": ""},
    )
    assert Facture.objects.get(commande__numero="CMD-0013").numero == "FAC-0102"
    assert Commande.objects.get(numero="CMD-0013").statut == S.LIVREE

    # Écran du chauffeur : 940 500 encaissés, dont 202 500 en espèces.
    client.force_login(kone)
    reponse = client.get(reverse("deliveries:encaissements"))
    assert (reponse.context["total"], reponse.context["especes"], reponse.context["mobile"]) == (
        940_500,
        202_500,
        738_000,
    )

    # Fin de journée — Marie Kouassi confirme les encaissements du jour.
    for e in Encaissement.objects.filter(confirme=False, livraison__isnull=False):
        confirmer_encaissement(u("m.kouassi"), e, e.montant)
    assert {f.statut for f in Facture.objects.filter(numero__in=["FAC-0101", "FAC-0102"])} == {StatutFacture.PAYEE}
    assert Commande.objects.get(numero="CMD-0013").statut == S.CLOTUREE
    assert not any(a.type == "encaissement_non_confirme" for a in alertes())


def test_rg12_preuve_et_receptionnaire_obligatoires(demo):
    l12 = livraison("CMD-0012")
    with pytest.raises(ErreurMetier, match="RG-12"):
        services.confirmer_livraison(u("i.kone"), l12, {}, "Yao Konan")
    with pytest.raises(ErreurMetier, match="réceptionne"):
        services.confirmer_livraison(u("i.kone"), l12, {}, "", signature=signature())


def test_confirmation_reservee_au_chauffeur_de_la_livraison_et_apres_chargement(demo):
    with pytest.raises(ErreurMetier, match="autre chauffeur"):
        services.confirmer_livraison(u("m.traore"), livraison("CMD-0012"), {}, "X", signature=signature())
    with pytest.raises(ErreurMetier, match="pas encore chargée"):
        services.confirmer_livraison(u("i.kone"), livraison("CMD-0013"), {}, "X", signature=signature())


def test_ecart_sans_motif_refuse(demo):
    l12 = livraison("CMD-0012")
    with pytest.raises(ErreurMetier, match="motif"):
        services.confirmer_livraison(
            u("i.kone"), l12, {l12.lignes.get().pk: (2460, "")}, "Yao Konan", signature=signature()
        )


def test_rg13_f39_refus_partiel_retour_en_stock(demo):
    l12 = livraison("CMD-0012")
    services.confirmer_livraison(
        u("i.kone"), l12, {l12.lignes.get().pk: (2000, services.MOTIF_REFUS)}, "Yao Konan", signature=signature()
    )
    retour = MouvementStock.objects.get(type="RETOUR")
    assert retour.quantite == 500 and stock_physique(Produit.objects.get(code="BR-15")) == 5880
    assert Facture.objects.get(commande__numero="CMD-0012").montant == 600_000


def test_differe_facture_a_30_jours_et_creance(demo):
    charger("CMD-0010")  # vendredi 6, chargé en avance pour le test
    l10 = Livraison.objects.get(commande__numero="CMD-0010")
    l10.date = date(2026, 11, 5)
    l10.save()
    services.confirmer_livraison(u("i.kone"), l10, {}, "Jean-Marc Kouadio", signature=signature())
    facture = Facture.objects.get(commande__numero="CMD-0010")
    assert facture.echeance == date(2026, 12, 5)
    assert facture.creances.get().montant_du == 320_000
    assert not Encaissement.objects.filter(livraison=l10).exists()


def test_f42_idempotence_par_uuid(demo):
    l12 = livraison("CMD-0012")
    services.confirmer_livraison(u("i.kone"), l12, {}, "Yao Konan", signature=signature())
    cle = "6f0d2a8e-2f6d-4c55-9f0e-2b1f5c3a9d11"
    premier = enregistrer_encaissement(u("i.kone"), l12, 750_000, "WAVE", "WV-1", uuid_client=cle)
    second = enregistrer_encaissement(u("i.kone"), l12, 750_000, "WAVE", "WV-1", uuid_client=cle)
    assert premier.pk == second.pk and Encaissement.objects.filter(livraison=l12).count() == 1


def test_f42_reference_obligatoire_pour_wave(demo):
    l12 = livraison("CMD-0012")
    services.confirmer_livraison(u("i.kone"), l12, {}, "Yao Konan", signature=signature())
    with pytest.raises(ErreurMetier, match="référence"):
        enregistrer_encaissement(u("i.kone"), l12, 750_000, "WAVE", "")


def test_rg16_ecart_de_remise_alerte_le_gerant(demo):
    l12 = livraison("CMD-0012")
    services.confirmer_livraison(
        u("i.kone"),
        l12,
        {},
        "Yao Konan",
        signature=signature(),
        encaissement={"montant": 750_000, "canal": "ESPECES", "reference": ""},
    )
    encaissement = Encaissement.objects.get(livraison=l12)
    with pytest.raises(ErreurMetier, match="commercial"):
        confirmer_encaissement(u("p.nguessan"), encaissement, 750_000)
    confirmer_encaissement(u("m.kouassi"), encaissement, 700_000)
    ecarts = [a for a in alertes() if a.type == "ecart_encaissement"]
    assert len(ecarts) == 2  # celui de CMD-0009 et celui-ci
    assert Commande.objects.get(numero="CMD-0012").statut == S.LIVREE  # pas de clôture avec un écart


def test_f36_planification_capacite_et_disponibilite(demo):
    commercial = u("m.kouassi")
    commande = Commande.objects.get(numero="CMD-0016")
    valider_commande(commercial, commande)
    ab1234, ab5678 = Camion.objects.get(immatriculation="AB-1234-CI"), Camion.objects.get(immatriculation="AB-5678-CI")
    kone = Chauffeur.objects.get(nom="Koné Ibrahim")
    with pytest.raises(ErreurMetier, match="indisponible"):
        services.planifier_livraison(commercial, commande, ab5678, kone, date(2026, 11, 5))
    ab1234.capacite = 7
    ab1234.save()
    with pytest.raises(ErreurMetier, match="capacité"):
        services.planifier_livraison(commercial, commande, ab1234, kone, date(2026, 11, 5))
    livraison_planifiee = services.planifier_livraison(
        commercial, commande, ab5678, kone, date(2026, 11, 10), time(8, 0)
    )
    commande.refresh_from_db()
    assert commande.statut == S.EN_PREPARATION and livraison_planifiee.statut == StatutLivraison.PLANIFIEE
    assert services.charge(ab5678, date(2026, 11, 10)) == 2  # 600 BR-20 + 400 BR-PL
    with pytest.raises(ErreurMetier, match="déjà planifiée"):
        services.planifier_livraison(commercial, commande, ab5678, kone, date(2026, 11, 10))


def test_ecrans_du_chauffeur(demo, client):
    client.force_login(u("i.kone"))
    contenu = client.get(reverse("deliveries:tournee")).content.decode()
    assert "Arrivé, confirmer la livraison" in contenu and "952" in contenu  # 750 000 + 202 500
    l12 = livraison("CMD-0012")
    reponse = client.post(
        reverse("deliveries:confirmer", args=[l12.uuid_client]),
        {
            f"livree-{l12.lignes.get().pk}": "2 460",
            f"motif-{l12.lignes.get().pk}": services.MOTIF_CASSE,
            "nom_receptionnaire": "Yao Konan",
            "signature": signature(),
            "montant": "738 000",
            "canal": "WAVE",
            "reference": "WV-58A21K",
            "uuid_client": "0b9a6a35-0f0e-4f43-8a4b-1d2c3e4f5a6b",
        },
    )
    assert reponse.status_code == 302
    assert Encaissement.objects.get(uuid_client="0b9a6a35-0f0e-4f43-8a4b-1d2c3e4f5a6b").montant == 738_000


def test_ecran_planification_et_rapprochement(demo, client):
    client.force_login(u("m.kouassi"))
    assert client.get(reverse("deliveries:planification")).status_code == 200
    assert client.get(reverse("payments:encaissements")).status_code == 200
    client.force_login(u("p.nguessan"))
    assert client.get(reverse("deliveries:planification")).status_code == 403


def test_f11_camions(demo, client):
    client.force_login(u("a.coulibaly"))
    camion = Camion.objects.get(immatriculation="AB-5678-CI")
    reponse = client.post(
        reverse("deliveries:camions"),
        {
            "camion": camion.pk,
            "immatriculation": "AB-5678-CI",
            "capacite": "12",
            "disponible": "on",
            "chauffeurs": [Chauffeur.objects.get(nom="Traoré Moussa").pk],
        },
    )
    assert reponse.status_code == 302
    camion.refresh_from_db()
    assert camion.disponible and camion.indisponible_jusqu_au is None
