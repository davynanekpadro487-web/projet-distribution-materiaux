"""F-04, F-08, RG-15, RG-18, NF-11 : clients, invitations, validation et crédit."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.clients import services
from apps.clients.models import Client, TypeClient
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.core.roles import ADMINISTRATEUR, COMMERCIAL, GERANT
from conftest import ClientFactory

pytestmark = pytest.mark.django_db

INSCRIPTION = {
    "type": "SOCIETE",
    "nom_raison": "SCI Les Palmiers",
    "contact": "Aminata Sangaré",
    "telephone": "07 11 22 33 44",
    "adresse_livraison": "Les Palmiers, Angré 8e tranche",
    "identifiant": "sci.palmiers",
    "mot_de_passe": "Palmiers-Angre-8",
    "mot_de_passe_bis": "Palmiers-Angre-8",
    "consentement": "on",
}


@pytest.fixture
def commercial(fabrique_utilisateur):
    return fabrique_utilisateur(COMMERCIAL, first_name="Marie", last_name="Kouassi")


@pytest.fixture
def admin(fabrique_utilisateur):
    return fabrique_utilisateur(ADMINISTRATEUR)


def lien(invitation):
    return reverse("portal:inscription", args=[services.jeton_signe(invitation)])


def test_f04_parcours_invitation_inscription_validation(client, commercial):
    invitation = services.creer_invitation(commercial, "SCI Les Palmiers")
    assert client.get(lien(invitation)).status_code == 200
    reponse = client.post(lien(invitation), INSCRIPTION)
    assert reponse.status_code == 302 and reponse["Location"] == reverse("portal:catalogue")
    nouveau = Client.objects.get(nom_raison="SCI Les Palmiers")
    assert not nouveau.compte_valide and nouveau.consentement_le is not None
    assert not nouveau.paiement_differe_autorise and nouveau.plafond_credit == 0
    assert nouveau.utilisateur.role == "Client"
    # RG-18 : le portail signale que le compte attend sa validation.
    assert "attend sa validation" in client.get(reverse("portal:catalogue")).content.decode()
    services.valider_compte(commercial, nouveau)
    nouveau.refresh_from_db()
    assert nouveau.compte_valide
    assert JournalAction.objects.filter(action=Action.VALIDATION_COMPTE_CLIENT).exists()


def test_f04_lien_a_usage_unique(client, commercial):
    invitation = services.creer_invitation(commercial)
    client.post(lien(invitation), INSCRIPTION)
    client.logout()
    reponse = client.get(lien(invitation))
    assert reponse.status_code == 410 and "déjà servi" in reponse.content.decode()


def test_f04_lien_expire_ou_falsifie(client, commercial):
    invitation = services.creer_invitation(commercial)
    invitation.expire_le -= timedelta(days=8)
    invitation.save()
    assert client.get(lien(invitation)).status_code == 410
    assert client.get(reverse("portal:inscription", args=["faux-jeton"])).status_code == 410
    jeton = services.jeton_signe(invitation)
    assert client.get(reverse("portal:inscription", args=[jeton[:-2] + "xx"])).status_code == 410


def test_f04_q23_duree_du_lien_reglee_dans_les_parametres(client, commercial, admin):
    """Q23, choix de Davyna du 04/12 : l'administrateur règle la durée ; 7 jours par défaut, de 1 à 30 (NF-02)."""
    invitation = services.creer_invitation(commercial)
    assert invitation.expire_le - invitation.cree_le == timedelta(days=7)
    client.force_login(admin)
    valeurs = {
        "validite_devis_jours": "15",
        "seuil_ecart_inventaire": "1",
        "capacite_camion_palettes": "12",
        "delai_paiement_jours_defaut": "30",
        "seuil_retard_fort_jours": "15",
    }
    for refusee in ("0", "31"):
        assert client.post(reverse("core:parametres"), dict(valeurs, duree_invitation_jours=refusee)).status_code == 400
    assert client.post(reverse("core:parametres"), dict(valeurs, duree_invitation_jours="3")).status_code == 302
    assert "7 → 3" in JournalAction.objects.get(action=Action.MODIFICATION_PARAMETRES).detail
    nouvelle = services.creer_invitation(commercial)
    assert nouvelle.expire_le - nouvelle.cree_le == timedelta(days=3)
    invitation.refresh_from_db()
    assert invitation.expire_le - invitation.cree_le == timedelta(days=7)  # les liens déjà envoyés gardent leur durée
    client.force_login(commercial)
    page = client.post(reverse("clients:invitations"), {"destinataire": "SCI Les Palmiers"}).content.decode()
    assert "valable 3\u00a0jours" in page or "valable 3 jours" in page


def test_nf11_consentement_obligatoire(client, commercial):
    invitation = services.creer_invitation(commercial)
    donnees = dict(INSCRIPTION)
    donnees.pop("consentement")
    reponse = client.post(lien(invitation), donnees)
    assert reponse.status_code == 400 and not Client.objects.exists()


def test_inscription_mot_de_passe_trop_simple(client, commercial):
    invitation = services.creer_invitation(commercial)
    reponse = client.post(lien(invitation), dict(INSCRIPTION, mot_de_passe="12345678", mot_de_passe_bis="12345678"))
    assert reponse.status_code == 400 and not Client.objects.exists()


def test_rg18_seul_le_commercial_valide(admin):
    client_attente = ClientFactory(compte_valide=False)
    with pytest.raises(ErreurMetier):
        services.valider_compte(admin, client_attente)


def test_f08_fiche_par_le_commercial(client, commercial, instant_demo):
    client.force_login(commercial)
    reponse = client.post(
        reverse("clients:nouveau"),
        {
            "nom_raison": "Bâti Plus",
            "type": "SOCIETE",
            "contact": "M. Diallo, 07 00 00 00 00",
            "adresse_livraison": "Marcory",
        },
    )
    nouveau = Client.objects.get(nom_raison="Bâti Plus")
    assert reponse["Location"] == reverse("clients:fiche", args=[nouveau.pk])
    assert nouveau.compte_valide and nouveau.delai_paiement_jours == 30
    assert client.get(reponse["Location"]).status_code == 200


def test_rg15_credit_fixe_par_l_administrateur_seulement(admin, commercial):
    societe = ClientFactory(type=TypeClient.SOCIETE, plafond_credit=0, paiement_differe_autorise=False)
    services.modifier_credit(admin, societe, 2_000_000, Decimal("4"), 30, True)
    societe.refresh_from_db()
    assert (societe.plafond_credit, societe.remise, societe.paiement_differe_autorise) == (2_000_000, 4, True)
    detail = JournalAction.objects.get(action=Action.MODIFICATION_CREDIT).detail
    assert "plafond : 0 FCFA → 2 000 000 FCFA" in detail
    with pytest.raises(ErreurMetier):
        services.modifier_credit(commercial, societe, 9_000_000, Decimal("0"), 30, True)


def test_rg15_differe_reserve_aux_societes(admin):
    particulier = ClientFactory(type=TypeClient.PARTICULIER, paiement_differe_autorise=False)
    with pytest.raises(ErreurMetier, match="sociétés"):
        services.modifier_credit(admin, particulier, 0, Decimal("0"), 30, True)


def test_rg22_ecrans_clients_par_role(client, fabrique_utilisateur, admin, commercial):
    cible = ClientFactory()
    client.force_login(commercial)
    assert client.get(reverse("clients:liste")).status_code == 200
    assert client.get(reverse("clients:credit_modifier", args=[cible.pk])).status_code == 403
    client.force_login(admin)
    assert client.get(reverse("clients:credit_modifier", args=[cible.pk])).status_code == 200
    assert client.get(reverse("clients:fiche", args=[cible.pk])).status_code == 403
    client.force_login(fabrique_utilisateur(GERANT))
    assert client.post(reverse("clients:valider", args=[cible.pk])).status_code == 403


def test_ecran_credit_modifier(client, admin):
    societe = ClientFactory(type=TypeClient.SOCIETE)
    client.force_login(admin)
    reponse = client.post(
        reverse("clients:credit_modifier", args=[societe.pk]),
        {
            "plafond_credit": "1 500 000",
            "remise": "0",
            "delai_paiement_jours": "30",
            "paiement_differe_autorise": "on",
        },
    )
    assert reponse.status_code == 302
    societe.refresh_from_db()
    assert societe.plafond_credit == 1_500_000 and societe.paiement_differe_autorise


def test_filtres_de_la_liste(client, commercial):
    ClientFactory(nom_raison="Ébène Construction")
    ClientFactory(nom_raison="Mme Aya Koffi", type=TypeClient.PARTICULIER)
    client.force_login(commercial)
    reponse = client.get(reverse("clients:liste"), {"q": "ébène"})
    assert [ligne["client"].nom_raison for ligne in reponse.context["lignes"]] == ["Ébène Construction"]
    reponse = client.get(reverse("clients:liste"), {"type": "PARTICULIER"})
    assert [ligne["client"].nom_raison for ligne in reponse.context["lignes"]] == ["Mme Aya Koffi"]
