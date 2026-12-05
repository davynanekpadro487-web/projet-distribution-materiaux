"""Écrans des clients (F-04, F-08, F-13, RG-15, RG-18) : gestes du commercial et de l'administratrice."""

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from apps.clients.models import Client, Invitation, TypeClient
from apps.core.roles import ADMINISTRATEUR, CLIENT, COMMERCIAL
from conftest import ClientFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def commercial(fabrique_utilisateur):
    return fabrique_utilisateur(COMMERCIAL, first_name="Marie", last_name="Kouassi")


@pytest.fixture
def en_attente(fabrique_utilisateur):
    """Client inscrit par le lien d'invitation, compte pas encore validé (RG-18)."""
    return ClientFactory(nom_raison="SCI Les Palmiers", compte_valide=False, utilisateur=fabrique_utilisateur(CLIENT))


def dernier_message(reponse):
    return [str(m) for m in get_messages(reponse.wsgi_request)][-1]


def noms(reponse):
    return [ligne["client"].nom_raison for ligne in reponse.context["lignes"]]


def test_f13_filtre_par_etat_du_compte_portail(client, commercial, en_attente):
    ClientFactory(nom_raison="Ébène Construction")
    client.force_login(commercial)
    assert noms(client.get(reverse("clients:liste"), {"compte": "attente"})) == ["SCI Les Palmiers"]
    assert noms(client.get(reverse("clients:liste"), {"compte": "sans"})) == ["Ébène Construction"]
    reponse = client.get(reverse("clients:liste"), {"compte": "inconnu"})
    assert len(noms(reponse)) == 2 and reponse.context["nb_attente"] == 1


def test_f08_nouveau_client_incomplet_garde_la_saisie(client, commercial):
    client.force_login(commercial)
    assert client.get(reverse("clients:nouveau")).status_code == 200
    reponse = client.post(reverse("clients:nouveau"), {"type": "SOCIETE", "contact": "M. Diallo"})
    assert reponse.status_code == 400 and reponse.context["form"].errors["nom_raison"]
    assert not Client.objects.exists()


def test_f08_modifier_la_fiche(client, commercial):
    fiche = ClientFactory(nom_raison="Groupe Lagune BTP", contact="Yao Konan")
    client.force_login(commercial)
    url = reverse("clients:fiche", args=[fiche.pk])
    donnees = {"nom_raison": "Groupe Lagune BTP", "type": "SOCIETE", "contact": "Yao Konan, 07 58 44 21 09"}
    reponse = client.post(url, {**donnees, "adresse_livraison": "Riviera Faya, Cocody"})
    assert reponse.status_code == 302 and reponse.url == url
    fiche.refresh_from_db()
    assert (fiche.contact, fiche.adresse_livraison) == ("Yao Konan, 07 58 44 21 09", "Riviera Faya, Cocody")
    assert client.post(url, {**donnees, "nom_raison": ""}).status_code == 400


def test_rg18_valider_le_compte_a_l_ecran(client, commercial, en_attente):
    client.force_login(commercial)
    url = reverse("clients:valider", args=[en_attente.pk])
    assert client.get(url).status_code == 405
    reponse = client.post(url)
    assert reponse.url == reverse("clients:fiche", args=[en_attente.pk])
    assert "peut commander" in dernier_message(reponse)
    en_attente.refresh_from_db()
    assert en_attente.compte_valide
    assert "déjà validé" in dernier_message(client.post(url))


def test_f06_mot_de_passe_provisoire_d_un_client(client, commercial, en_attente):
    client.force_login(commercial)
    reponse = client.post(reverse("clients:mot_de_passe", args=[en_attente.pk]))
    assert reponse.status_code == 200
    assert reponse.context["retour_url"] == reverse("clients:fiche", args=[en_attente.pk])
    en_attente.utilisateur.refresh_from_db()
    assert en_attente.utilisateur.check_password(reponse.context["mot_de_passe"])
    sans_compte = ClientFactory()
    assert client.post(reverse("clients:mot_de_passe", args=[sans_compte.pk])).status_code == 404


def test_f04_creer_un_lien_d_invitation_a_l_ecran(client, commercial):
    client.force_login(commercial)
    assert client.get(reverse("clients:invitations")).context["lien"] is None
    reponse = client.post(reverse("clients:invitations"), {"destinataire": "SCI Les Palmiers"})
    assert reponse.status_code == 200
    assert "/portail/invitation/" in reponse.context["lien"] and reponse.context["lien"].startswith("http")
    invitation = Invitation.objects.get()
    assert invitation.cree_par == commercial and list(reponse.context["invitations"]) == [invitation]
    assert not reponse.context["form"].is_bound  # formulaire vidé pour le lien suivant


def test_rg15_differe_grise_pour_un_particulier(client, fabrique_utilisateur):
    particulier = ClientFactory(
        nom_raison="Mme Aya Koffi", type=TypeClient.PARTICULIER, paiement_differe_autorise=False
    )
    client.force_login(fabrique_utilisateur(ADMINISTRATEUR))
    url = reverse("clients:credit_modifier", args=[particulier.pk])
    assert client.get(url).context["form"].fields["paiement_differe_autorise"].disabled
    # Même forcé dans la requête, le différé reste refusé : le champ grisé garde sa valeur.
    reponse = client.post(
        url, {"plafond_credit": "0", "remise": "0", "delai_paiement_jours": "30", "paiement_differe_autorise": "on"}
    )
    assert reponse.status_code == 302
    particulier.refresh_from_db()
    assert not particulier.paiement_differe_autorise


def test_rg15_donnee_incoherente_corrigee_a_l_enregistrement(client, fabrique_utilisateur):
    """Un particulier marqué « différé » (reprise de données) : l'écran propose « non » et le corrige."""
    particulier = ClientFactory(type=TypeClient.PARTICULIER, paiement_differe_autorise=True)
    client.force_login(fabrique_utilisateur(ADMINISTRATEUR))
    url = reverse("clients:credit_modifier", args=[particulier.pk])
    assert client.get(url).context["form"].initial["paiement_differe_autorise"] is False
    reponse = client.post(url, {"plafond_credit": "0", "remise": "0", "delai_paiement_jours": "30"})
    assert reponse.status_code == 302
    particulier.refresh_from_db()
    assert not particulier.paiement_differe_autorise


def test_rg15_liste_du_credit_filtrable(client, fabrique_utilisateur):
    ClientFactory(nom_raison="Ébène Construction", plafond_credit=2_000_000)
    ClientFactory(nom_raison="Mme Aya Koffi", type=TypeClient.PARTICULIER, plafond_credit=0)
    client.force_login(fabrique_utilisateur(ADMINISTRATEUR))
    reponse = client.get(reverse("clients:credit"), {"type": "SOCIETE"})
    assert reponse.status_code == 200 and noms(reponse) == ["Ébène Construction"]
    assert "2\u202f000\u202f000" in reponse.content.decode()
