"""F-21 à F-25 : saisie, validation et réservation, accords de crédit, statuts (RG-03, RG-04, RG-11, RG-15, RG-18)."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Action, JournalAction
from apps.core.roles import COMMERCIAL, GERANT, MAGASINIER
from apps.core.services import fixer_sequence
from apps.orders import services
from apps.orders.models import ModeReglement, StatutCommande
from apps.payments.models import Creance, Facture
from apps.stock.models import MouvementStock
from apps.stock.services import stock_disponible, stock_reserve
from conftest import ClientFactory, PrixPalierFactory, ProduitFactory

pytestmark = pytest.mark.django_db
S = StatutCommande


@pytest.fixture
def commercial(fabrique_utilisateur):
    return fabrique_utilisateur(COMMERCIAL, first_name="Marie", last_name="Kouassi")


@pytest.fixture
def gerant(fabrique_utilisateur):
    return fabrique_utilisateur(GERANT)


@pytest.fixture
def produits(fabrique_utilisateur):
    magasinier = fabrique_utilisateur(MAGASINIER)
    br20 = ProduitFactory(code="BR-20", prix=400, qte_par_palette=1000, seuil_min=5000)
    PrixPalierFactory(produit=br20, qte_min=5000, prix=375)
    pvab = ProduitFactory(code="PV-AB", prix=6500, unite="M2", qte_par_palette=12, seuil_min=300)
    PrixPalierFactory(produit=pvab, qte_min=100, prix=6250)
    for p, q in ((br20, 6400), (pvab, 820)):
        MouvementStock.objects.create(
            produit=p, type="AJUSTEMENT", quantite=q, date=maintenant(), auteur=magasinier, motif="Stock de reprise"
        )
    return {"BR-20": br20, "PV-AB": pvab}


@pytest.fixture
def ebene():
    """Ébène Construction : plafond 2 000 000, encours 650 000 (FAC-0098)."""
    client = ClientFactory(nom_raison="Ébène Construction", plafond_credit=2_000_000, paiement_differe_autorise=True)
    facture = Facture.objects.create(numero="FAC-0098", montant=650_000, date=maintenant().date(), client=client)
    Creance.objects.create(facture=facture, client=client, montant_du=650_000, echeance=maintenant().date())
    return client


def cmd14(commercial, client, produits, reglement=ModeReglement.DIFFERE):
    fixer_sequence("CMD", 13)
    return services.creer_commande(
        commercial,
        client,
        [(produits["BR-20"], 3000), (produits["PV-AB"], 120)],
        canal="WHATSAPP",
        mode_reception="LIVRAISON",
        mode_reglement=reglement,
    )


def test_f22_rg21_saisie_numero_et_prix(commercial, ebene, produits):
    commande = cmd14(commercial, ebene, produits)
    assert commande.numero == "CMD-0014" and commande.statut == S.EN_ATTENTE and commande.total == 1_950_000
    pvab = commande.lignes.get(produit__code="PV-AB")
    assert (pvab.prix_unitaire, pvab.prix_palier, pvab.prix_applique) == (6500, 6250, 6250)
    assert commande.saisie_par == commercial and commande.adresse_livraison == ebene.adresse_livraison
    assert JournalAction.objects.filter(action=Action.SAISIE_COMMANDE, objet="CMD-0014").exists()


def test_f22_lignes_regroupees_par_produit(commercial, produits):
    client = ClientFactory(remise=Decimal("4"))
    commande = services.creer_commande(
        commercial,
        client,
        [(produits["PV-AB"], 100), (produits["PV-AB"], 50)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    ligne = commande.lignes.get()
    assert (ligne.quantite, ligne.prix_applique, commande.total) == (150, 6000, 900_000)


def test_rg15_differe_reserve_aux_clients_autorises(commercial, produits):
    particulier = ClientFactory(type="PARTICULIER", paiement_differe_autorise=False)
    with pytest.raises(ErreurMetier, match="pas autorisé au paiement différé"):
        cmd14(commercial, particulier, produits)


def test_f23_rg03_validation_reserve_le_stock(commercial, produits):
    client = ClientFactory()
    commande = services.creer_commande(
        commercial,
        client,
        [(produits["BR-20"], 800)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    assert stock_reserve(produits["BR-20"]) == 0  # en attente : rien n'est réservé
    services.valider_commande(commercial, commande)
    commande.refresh_from_db()
    assert commande.statut == S.VALIDEE and commande.validee_par == commercial
    assert stock_disponible(produits["BR-20"]) == 5600


def test_rg04_stock_insuffisant(commercial, produits):
    commande = services.creer_commande(
        commercial,
        ClientFactory(),
        [(produits["PV-AB"], 900)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    with pytest.raises(ErreurMetier, match="Stock insuffisant pour PV-AB : 820 disponibles"):
        services.valider_commande(commercial, commande)
    commande.refresh_from_db()
    assert commande.statut == S.EN_ATTENTE


def test_rg18_compte_non_valide(commercial, produits):
    commande = services.creer_commande(
        commercial,
        ClientFactory(compte_valide=False),
        [(produits["BR-20"], 10)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    with pytest.raises(ErreurMetier, match="RG-18"):
        services.valider_commande(commercial, commande)


def test_rg15_plafond_depasse_accord_du_gerant(commercial, gerant, ebene, produits):
    commande = cmd14(commercial, ebene, produits)
    assert services.accord_requis(commande)
    with pytest.raises(ErreurMetier, match="accord du gérant"):
        services.valider_commande(commercial, commande)
    services.demander_accord(commercial, commande)
    with pytest.raises(ErreurMetier, match="gérant"):
        services.decider_accord(commercial, commande, True)
    services.decider_accord(gerant, commande, True, "Bon payeur")
    commande.refresh_from_db()
    assert not services.accord_requis(commande)
    services.valider_commande(commercial, commande)
    commande.refresh_from_db()
    assert commande.statut == S.VALIDEE
    actions = set(JournalAction.objects.filter(objet="CMD-0014").values_list("action", flat=True))
    assert {Action.DEMANDE_ACCORD, Action.DECISION_ACCORD, Action.VALIDATION} <= actions


def test_rg15_refus_du_gerant_motive(commercial, gerant, ebene, produits):
    commande = cmd14(commercial, ebene, produits)
    services.demander_accord(commercial, commande)
    with pytest.raises(ErreurMetier, match="motif"):
        services.decider_accord(gerant, commande, False)
    services.decider_accord(gerant, commande, False, "Régler FAC-0098 d'abord")
    with pytest.raises(ErreurMetier):
        services.valider_commande(commercial, commande)


def test_rg15_passer_a_la_livraison_et_valider(commercial, ebene, produits):
    commande = cmd14(commercial, ebene, produits)
    services.passer_a_la_livraison_et_valider(commercial, commande)
    commande.refresh_from_db()
    assert (commande.mode_reglement, commande.statut) == (ModeReglement.A_LA_LIVRAISON, S.VALIDEE)


def test_rg22_le_gerant_ne_valide_pas(gerant, commercial, produits):
    commande = services.creer_commande(
        commercial,
        ClientFactory(),
        [(produits["BR-20"], 10)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    with pytest.raises(ErreurMetier, match="commercial"):
        services.valider_commande(gerant, commande)


@pytest.mark.parametrize(
    "actuel, cible",
    [
        (S.EN_LIVRAISON, S.EN_ATTENTE),
        (S.VALIDEE, S.EN_ATTENTE),
        (S.EN_PREPARATION, S.ANNULEE),
        (S.LIVREE, S.EN_LIVRAISON),
        (S.ANNULEE, S.VALIDEE),
        (S.EN_ATTENTE, S.LIVREE),
    ],
)
def test_rg11_transitions_interdites(actuel, cible):
    with pytest.raises(ErreurMetier, match="RG-11"):
        services.verifier_transition(actuel, cible)


def test_f25_rg03_annulation_libere_le_stock(commercial, produits):
    commande = services.creer_commande(
        commercial,
        ClientFactory(),
        [(produits["BR-20"], 800)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    services.valider_commande(commercial, commande)
    with pytest.raises(ErreurMetier, match="motif"):
        services.annuler_commande(commercial, commande, "")
    services.annuler_commande(commercial, commande, "Chantier reporté")
    commande.refresh_from_db()
    assert commande.statut == S.ANNULEE and stock_disponible(produits["BR-20"]) == 6400


def test_f23_refus_avec_motif(commercial, produits):
    commande = services.creer_commande(
        commercial,
        ClientFactory(),
        [(produits["BR-20"], 10)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement="A_LA_LIVRAISON",
    )
    services.refuser_commande(commercial, commande, "Client injoignable")
    commande.refresh_from_db()
    assert commande.statut == S.ANNULEE and commande.motif_refus == "Client injoignable"


def test_modification_annule_l_accord_demande(commercial, ebene, produits):
    commande = cmd14(commercial, ebene, produits)
    services.demander_accord(commercial, commande)
    services.modifier_commande(
        commercial,
        commande,
        [(produits["BR-20"], 2000)],
        canal="WHATSAPP",
        mode_reception="LIVRAISON",
        mode_reglement="DIFFERE",
    )
    commande.refresh_from_db()
    assert commande.total == 800_000 and commande.accord_demande_le is None


def test_parcours_demontrable_commande_validation_sortie(client, commercial, fabrique_utilisateur, produits):
    """Sortie du Sprint 2 : créer une commande, la valider, voir le stock bouger."""
    acheteur = ClientFactory(nom_raison="Kouadio Bâtiment")
    client.force_login(commercial)
    reponse = client.post(
        reverse("orders:nouvelle"),
        {
            "client": acheteur.pk,
            "canal": "BUREAU",
            "mode_reception": "LIVRAISON",
            "mode_reglement": "A_LA_LIVRAISON",
            "ligne-TOTAL_FORMS": "1",
            "ligne-INITIAL_FORMS": "0",
            "ligne-MIN_NUM_FORMS": "1",
            "ligne-MAX_NUM_FORMS": "12",
            "ligne-0-produit": produits["BR-20"].pk,
            "ligne-0-quantite": "800",
        },
    )
    assert reponse.status_code == 302
    numero = reponse["Location"].rstrip("/").split("/")[-1]
    assert client.post(reverse("orders:valider", args=[numero])).status_code == 302
    assert stock_disponible(produits["BR-20"]) == 5600
    magasinier = fabrique_utilisateur(MAGASINIER)
    client.force_login(magasinier)
    from apps.orders.models import Commande

    ligne = Commande.objects.get(numero=numero).lignes.get()
    client.post(reverse("stock:sorties"), {"commande": numero, f"ligne-{ligne.pk}": "800"})
    assert Commande.objects.get(numero=numero).statut == S.EN_LIVRAISON
    assert stock_disponible(produits["BR-20"]) == 5600 and stock_reserve(produits["BR-20"]) == 0


def test_apercu_htmx(client, commercial, produits):
    acheteur = ClientFactory(remise=Decimal("4"))
    client.force_login(commercial)
    reponse = client.post(
        reverse("orders:apercu"),
        {
            "client": acheteur.pk,
            "mode_reglement": "A_LA_LIVRAISON",
            "ligne-TOTAL_FORMS": "1",
            "ligne-INITIAL_FORMS": "0",
            "ligne-MIN_NUM_FORMS": "1",
            "ligne-MAX_NUM_FORMS": "12",
            "ligne-0-produit": produits["PV-AB"].pk,
            "ligne-0-quantite": "150",
        },
        HTTP_HX_REQUEST="true",
    )
    assert reponse.context["apercu"]["total"] == 900_000
    html = reponse.content.decode()
    assert "150\u00a0m²" in html and "remise 4\u202f%" in html  # fragment seul : typographie appliquée aussi


@pytest.fixture
def demo(settings):
    from django.core.management import call_command

    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def test_cmd0014_du_jeu_de_donnees(client, demo):
    from django.contrib.auth import get_user_model

    client.force_login(get_user_model().objects.get(username="m.kouassi"))
    contenu = client.get(reverse("orders:detail", args=["CMD-0014"])).content.decode()
    assert "Plafond de crédit dépassé" in contenu and "Accord demandé au gérant" in contenu
    assert "saisie par Marie Kouassi" in contenu
    client.force_login(get_user_model().objects.get(username="s.aka"))
    contenu = client.get(reverse("orders:accords_credit")).content.decode()
    assert "CMD-0014" in contenu and "Accorder le dépassement" in contenu
    reponse = client.post(reverse("orders:decision", args=["CMD-0014"]), {"accorde": "1", "retour": "accords"})
    assert reponse["Location"] == reverse("orders:accords_credit")


def test_liste_filtres(client, demo):
    from django.contrib.auth import get_user_model

    client.force_login(get_user_model().objects.get(username="m.kouassi"))
    reponse = client.get(reverse("orders:liste"))
    assert len(reponse.context["lignes"]) == 6 and reponse.context["total_en_cours"] == 3_738_500
    reponse = client.get(reverse("orders:liste"), {"vue": "a_valider"})
    assert [x["c"].numero for x in reponse.context["lignes"]] == ["CMD-0016", "CMD-0015", "CMD-0014"]
    client.force_login(get_user_model().objects.get(username="p.nguessan"))
    assert client.get(reverse("orders:liste")).status_code == 403


# ---------------------------------------------------------------- audit A1 : commandes validées non facturées (RG-15)


def commande_differee(commercial, client, produits, quantite):
    return services.creer_commande(
        commercial,
        client,
        [(produits["BR-20"], quantite)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement=ModeReglement.DIFFERE,
    )


def test_rg15_commandes_validees_non_facturees_comptent_dans_l_encours(commercial, ebene, produits):
    """Audit A1 : trois commandes de 500 000 validées l'une après l'autre ne passent plus sous le plafond.

    Encours 650 000 (FAC-0098), plafond 2 000 000. Chaque commande seule tient sous le plafond ; mais tant
    qu'elles ne sont pas livrées, elles n'ont ni facture ni créance : elles comptent quand même (RG-15).
    """
    premiere = commande_differee(commercial, ebene, produits, 1250)  # 500 000
    services.valider_commande(commercial, premiere)
    seconde = commande_differee(commercial, ebene, produits, 1250)
    credit = services.controle_credit(seconde)
    assert (credit["creances"], credit["engage"], credit["encours"]) == (650_000, 500_000, 1_150_000)
    assert credit["apres"] == 1_650_000 and not credit["depasse"]
    services.valider_commande(commercial, seconde)
    troisieme = commande_differee(commercial, ebene, produits, 1250)
    assert services.controle_credit(troisieme)["apres"] == 2_150_000
    assert services.accord_requis(troisieme)
    with pytest.raises(ErreurMetier, match="2\u202f150\u202f000\u00a0FCFA.*RG-15"):
        services.valider_commande(commercial, troisieme)


def test_rg15_la_commande_elle_meme_n_est_pas_comptee_deux_fois(commercial, ebene, produits):
    commande = commande_differee(commercial, ebene, produits, 1250)
    services.valider_commande(commercial, commande)
    commande.refresh_from_db()
    credit = services.controle_credit(commande)  # sur la fiche d'une commande déjà validée
    assert (credit["encours"], credit["apres"]) == (650_000, 1_150_000)


def test_rg15_seules_les_commandes_differees_en_cours_sont_engagees(commercial, ebene, produits):
    from apps.clients.services import depasse_plafond, encours, encours_engage

    a_la_livraison = services.creer_commande(
        commercial,
        ebene,
        [(produits["BR-20"], 2000)],
        canal="BUREAU",
        mode_reception="LIVRAISON",
        mode_reglement=ModeReglement.A_LA_LIVRAISON,
    )
    services.valider_commande(commercial, a_la_livraison)  # payée à la livraison : pas de crédit
    en_attente = commande_differee(commercial, ebene, produits, 1000)  # pas encore validée
    annulee = commande_differee(commercial, ebene, produits, 1000)
    services.valider_commande(commercial, annulee)
    services.annuler_commande(commercial, annulee, "Chantier reporté")
    assert encours_engage(ebene) == encours(ebene) == 650_000
    validee = commande_differee(commercial, ebene, produits, 1000)  # 400 000
    services.valider_commande(commercial, validee)
    for statut in (S.VALIDEE, S.EN_PREPARATION, S.EN_LIVRAISON):
        validee.statut = statut
        validee.save(update_fields=["statut"])
        assert encours_engage(ebene) == 1_050_000
        assert encours_engage(ebene, sauf=validee) == 650_000
    assert encours(ebene) == 650_000  # l'encours affiché reste celui des créances (RG-17)
    assert depasse_plafond(ebene, 1_000_000) and not depasse_plafond(ebene, 950_000)
    assert en_attente.statut == S.EN_ATTENTE


def test_rg15_fiche_commande_detaille_l_encours_engage(client, commercial, ebene, produits):
    premiere = commande_differee(commercial, ebene, produits, 1250)
    services.valider_commande(commercial, premiere)
    seconde = commande_differee(commercial, ebene, produits, 1250)
    client.force_login(commercial)
    page = client.get(reverse("orders:detail", args=[seconde.numero])).content.decode()
    assert "Encours\u00a0: 650\u202f000\u00a0FCFA de créances et 500\u202f000\u00a0FCFA de commandes différées" in page
    assert "Encours <b>1\u202f150\u202f000</b>" in page
