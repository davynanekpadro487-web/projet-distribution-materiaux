"""F-12 : fournisseurs de matières premières, saisis par l'administrateur et journalisés (F-05, Q71)."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.catalog import services
from apps.catalog.models import Fournisseur, MatierePremiere
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.core.roles import ADMINISTRATEUR, COMMERCIAL, GERANT, MAGASINIER

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(fabrique_utilisateur):
    return fabrique_utilisateur(ADMINISTRATEUR)


@pytest.fixture
def matieres(admin):
    ciment = services.enregistrer_matiere(admin, MatierePremiere(), "Ciment", "sac de 50 kg", Decimal("40"))
    sable = services.enregistrer_matiere(admin, MatierePremiere(), "Sable", "tonne", Decimal("10"))
    return ciment, sable


def test_f12_creer_un_fournisseur_et_ses_matieres(admin, matieres):
    ciment, sable = matieres
    fournisseur = services.enregistrer_fournisseur(
        admin, Fournisseur(), "  Cimenterie   du Sud ", "M. Diabaté, 07 00 00 00", "Zone industrielle", [ciment]
    )
    assert fournisseur.nom == "Cimenterie du Sud"
    assert list(fournisseur.matieres.all()) == [ciment]
    ligne = JournalAction.objects.get(action=Action.MODIFICATION_FOURNISSEUR)
    assert ligne.objet == "Cimenterie du Sud" and "Ciment" in ligne.detail and ligne.utilisateur == admin


def test_f12_modification_journalisee_avec_avant_apres(admin, matieres):
    ciment, sable = matieres
    fournisseur = services.enregistrer_fournisseur(admin, Fournisseur(), "Carrière Bingerville", matieres=[sable])
    services.enregistrer_fournisseur(admin, fournisseur, "Carrière Bingerville", "07 11 22 33", "", [sable, ciment])
    detail = JournalAction.objects.filter(action=Action.MODIFICATION_FOURNISSEUR).first().detail
    assert "contact : — → 07 11 22 33" in detail and "matières : Sable → Ciment, Sable" in detail
    nombre = JournalAction.objects.count()
    services.enregistrer_fournisseur(admin, fournisseur, "Carrière Bingerville", "07 11 22 33", "", [sable, ciment])
    assert JournalAction.objects.count() == nombre  # rien n'a changé : rien au journal


def test_f12_nom_obligatoire_et_unique(admin):
    services.enregistrer_fournisseur(admin, Fournisseur(), "Cimenterie du Sud")
    with pytest.raises(ErreurMetier, match="existe déjà"):
        services.enregistrer_fournisseur(admin, Fournisseur(), "cimenterie du sud")
    with pytest.raises(ErreurMetier, match="obligatoire"):
        services.enregistrer_fournisseur(admin, Fournisseur(), "  ")


@pytest.mark.parametrize("role", [GERANT, COMMERCIAL, MAGASINIER])
def test_f12_rg09_reserve_a_l_administrateur(fabrique_utilisateur, role):
    with pytest.raises(ErreurMetier):
        services.enregistrer_fournisseur(fabrique_utilisateur(role), Fournisseur(), "Cimenterie du Sud")
    assert not Fournisseur.objects.exists()


def test_f12_ecran_fournisseurs(admin, matieres, client):
    ciment, _ = matieres
    client.force_login(admin)
    page = client.get(reverse("catalog:catalogue") + "?vue=fournisseurs").content.decode()
    assert "Aucun fournisseur enregistré" in page and "Nouveau fournisseur" in page
    page = client.get(reverse("catalog:catalogue") + "?vue=fournisseurs&nouveau_fournisseur=1").content.decode()
    assert 'name="matieres"' in page and "Ciment" in page
    reponse = client.post(
        reverse("catalog:fournisseur_nouveau"),
        {"nom": "Cimenterie du Sud", "contact": "", "adresse": "", "matieres": [ciment.pk]},
    )
    assert reponse.status_code == 302
    fournisseur = Fournisseur.objects.get()
    page = client.get(reverse("catalog:catalogue") + "?vue=fournisseurs").content.decode()
    assert "Cimenterie du Sud" in page
    reponse = client.post(reverse("catalog:fournisseur_enregistrer", args=[fournisseur.pk]), {"nom": ""})
    assert reponse.status_code == 400


def test_f12_ecran_refuse_aux_autres_roles(fabrique_utilisateur, client):
    client.force_login(fabrique_utilisateur(COMMERCIAL))
    assert client.post(reverse("catalog:fournisseur_nouveau"), {"nom": "X"}).status_code == 403
    assert not Fournisseur.objects.exists()
