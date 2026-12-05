"""F-02, F-03, F-06 : comptes de l'équipe, rôle unique, désactivation, mot de passe provisoire."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts import services
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER
from apps.deliveries.models import Chauffeur
from conftest import MOT_DE_PASSE_TEST

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(fabrique_utilisateur):
    return fabrique_utilisateur(ADMINISTRATEUR, username="a.coulibaly")


@pytest.mark.parametrize(
    "nom, attendu",
    [("Adjoua Kra", "a.kra"), ("Paul N'Guessan", "p.nguessan"), ("Koné Ibrahim", "k.ibrahim"), ("Awa", "awa")],
)
def test_identifiant_propose_a_partir_du_nom(nom, attendu):
    assert services.proposer_identifiant(nom) == attendu


def test_mot_de_passe_provisoire_lisible():
    mdp = services.generer_mot_de_passe_provisoire()
    assert len(mdp) == 14 and mdp.count("-") == 2
    assert not set(mdp) & set("0O1lI")


def test_f02_f03_creation_avec_role_et_mot_de_passe_provisoire(admin):
    compte, mdp = services.creer_compte_interne(admin, "Adjoua Kra", "a.kra", MAGASINIER)
    assert compte.role == MAGASINIER and compte.doit_changer_mdp
    assert compte.check_password(mdp)
    assert (compte.first_name, compte.last_name) == ("Adjoua", "Kra")
    ligne = JournalAction.objects.get(action=Action.CREATION_COMPTE)
    assert ligne.utilisateur == admin and ligne.objet == "a.kra"


def test_f03_un_chauffeur_a_sa_fiche_chauffeur(admin):
    compte, _ = services.creer_compte_interne(admin, "Bamba Sékou", "s.bamba", CHAUFFEUR)
    assert Chauffeur.objects.get(utilisateur=compte).nom == "Bamba Sékou"


def test_f02_identifiant_unique(admin, fabrique_utilisateur):
    fabrique_utilisateur(username="a.kra")
    with pytest.raises(ErreurMetier, match="déjà pris"):
        services.creer_compte_interne(admin, "Adjoua Kra", "A.Kra", MAGASINIER)


def test_rg22_seul_l_administrateur_cree_un_compte(fabrique_utilisateur):
    with pytest.raises(ErreurMetier):
        services.creer_compte_interne(fabrique_utilisateur(GERANT), "Adjoua Kra", "a.kra", MAGASINIER)


def test_f02_ecran_creation_montre_le_mot_de_passe_une_fois(client, admin):
    client.force_login(admin)
    reponse = client.post(
        reverse("accounts:compte_nouveau"), {"nom_complet": "Adjoua Kra", "identifiant": "a.kra", "role": MAGASINIER}
    )
    assert reponse.status_code == 200
    compte = get_user_model().objects.get(username="a.kra")
    assert compte.check_password(reponse.context["mot_de_passe"])
    assert reponse.context["mot_de_passe"] in reponse.content.decode()


def test_f02_ecran_creation_erreurs_conservent_la_saisie(client, admin):
    client.force_login(admin)
    reponse = client.post(reverse("accounts:compte_nouveau"), {"nom_complet": "Adjoua Kra", "identifiant": "a kra"})
    assert reponse.status_code == 400
    contenu = reponse.content.decode()
    assert 'value="Adjoua Kra"' in contenu and "aria-invalid" in contenu


@pytest.mark.parametrize("role", [GERANT, COMMERCIAL, MAGASINIER, CHAUFFEUR, CLIENT])
def test_rg22_creation_refusee_aux_autres_roles(client, fabrique_utilisateur, role):
    client.force_login(fabrique_utilisateur(role))
    reponse = client.post(
        reverse("accounts:compte_nouveau"), {"nom_complet": "Intrus", "identifiant": "intrus", "role": ADMINISTRATEUR}
    )
    assert reponse.status_code == 403
    assert not get_user_model().objects.filter(username="intrus").exists()


def test_f06_mot_de_passe_provisoire_a_changer_avant_tout(client, admin):
    compte, mdp = services.creer_compte_interne(admin, "Adjoua Kra", "a.kra", MAGASINIER)
    assert client.login(username="a.kra", password=mdp)
    reponse = client.get(reverse("stock:etat"))
    assert reponse.status_code == 302 and reponse["Location"] == reverse("accounts:changer_mdp")
    reponse = client.post(
        reverse("accounts:changer_mdp"),
        {
            "old_password": mdp,
            "new_password1": "Briques-Angre-2026",
            "new_password2": "Briques-Angre-2026",
        },
    )
    assert reponse.status_code == 302
    compte.refresh_from_db()
    assert not compte.doit_changer_mdp and compte.check_password("Briques-Angre-2026")
    assert client.get(reverse("stock:etat")).status_code == 200
    assert JournalAction.objects.filter(action=Action.CHANGEMENT_MDP, utilisateur=compte).exists()


def test_f06_reinitialisation_par_l_administrateur(admin, fabrique_utilisateur):
    commercial = fabrique_utilisateur(COMMERCIAL)
    mdp = services.reinitialiser_mot_de_passe(admin, commercial)
    commercial.refresh_from_db()
    assert commercial.check_password(mdp) and commercial.doit_changer_mdp
    assert not commercial.check_password(MOT_DE_PASSE_TEST)


def test_f06_le_commercial_aide_un_client_mais_pas_l_equipe(fabrique_utilisateur):
    commercial = fabrique_utilisateur(COMMERCIAL)
    assert services.reinitialiser_mot_de_passe(commercial, fabrique_utilisateur(CLIENT))
    with pytest.raises(ErreurMetier):
        services.reinitialiser_mot_de_passe(commercial, fabrique_utilisateur(MAGASINIER))


def test_f02_desactivation_conserve_le_compte(client, admin, fabrique_utilisateur, instant_demo):
    chauffeur = fabrique_utilisateur(CHAUFFEUR)
    services.desactiver_compte(admin, chauffeur)
    chauffeur.refresh_from_db()
    assert not chauffeur.is_active and chauffeur.desactive_le.date().isoformat() == "2026-11-05"
    assert not client.login(username=chauffeur.username, password=MOT_DE_PASSE_TEST)
    assert JournalAction.objects.filter(action=Action.DESACTIVATION_COMPTE, objet=chauffeur.username).exists()
    services.reactiver_compte(admin, chauffeur)
    chauffeur.refresh_from_db()
    assert chauffeur.is_active and chauffeur.desactive_le is None


def test_f02_garde_fous_de_desactivation(admin):
    with pytest.raises(ErreurMetier, match="propre compte"):
        services.desactiver_compte(admin, admin)


def test_f02_un_administrateur_peut_en_retirer_un_autre(admin, fabrique_utilisateur):
    autre = fabrique_utilisateur(ADMINISTRATEUR, username="k.adm")
    services.modifier_compte(admin, autre, "Kader Adm", "k.adm", GERANT)
    autre.refresh_from_db()
    assert autre.role == GERANT
    # Celui qui agit reste administrateur : on ne peut ni changer son propre rôle ni se désactiver.
    with pytest.raises(ErreurMetier):
        services.desactiver_compte(admin, admin)


def test_f03_changement_de_role_trace(admin, fabrique_utilisateur):
    membre = fabrique_utilisateur(MAGASINIER, username="p.nguessan")
    services.modifier_compte(admin, membre, "Paul N'Guessan", "p.nguessan", COMMERCIAL, intitule="")
    membre.refresh_from_db()
    assert membre.role == COMMERCIAL and membre.groups.count() == 1
    assert "rôle : Magasinier → Commercial" in JournalAction.objects.get(action=Action.MODIFICATION_COMPTE).detail


def test_f03_on_ne_change_pas_son_propre_role(admin):
    with pytest.raises(ErreurMetier, match="propre rôle"):
        services.modifier_compte(admin, admin, "Awa Coulibaly", "a.coulibaly", GERANT)


def test_intitule_affiche(admin, fabrique_utilisateur):
    membre = fabrique_utilisateur(COMMERCIAL)
    assert membre.intitule_affiche == COMMERCIAL
    membre.intitule = "Commerciale"
    assert membre.intitule_affiche == "Commerciale"


def test_derniere_connexion_suit_l_horloge_metier(client, fabrique_utilisateur, instant_demo):
    membre = fabrique_utilisateur(GERANT)
    client.post(reverse("accounts:connexion"), {"username": membre.username, "password": MOT_DE_PASSE_TEST})
    membre.refresh_from_db()
    assert membre.last_login.date().isoformat() == "2026-11-05"


def test_ecran_comptes_equipe_et_portail(client, admin, fabrique_utilisateur):
    fabrique_utilisateur(MAGASINIER, username="p.nguessan")
    fabrique_utilisateur(CLIENT, username="kouadio.batiment")
    client.force_login(admin)
    contenu = client.get(reverse("accounts:comptes")).content.decode()
    assert "p.nguessan" in contenu and "kouadio.batiment" not in contenu
    contenu = client.get(reverse("accounts:comptes"), {"vue": "clients"}).content.decode()
    assert "kouadio.batiment" in contenu
