"""RG-07, NF-09 : mouvements, encaissements, factures et journal ne se suppriment ni ne se modifient."""

import pytest
from django.contrib import admin
from django.test import RequestFactory

from apps.core.exceptions import ModificationInterdite
from apps.core.horloge import maintenant
from apps.core.models import Action, JournalAction
from apps.core.roles import MAGASINIER
from apps.core.services import journaliser
from apps.payments.models import Encaissement, Facture, StatutFacture
from apps.stock.models import MouvementStock, TypeMouvement
from conftest import ClientFactory, ProduitFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def mouvement(fabrique_utilisateur):
    return MouvementStock.objects.create(
        produit=ProduitFactory(),
        type=TypeMouvement.PRODUCTION,
        quantite=1200,
        date=maintenant(),
        auteur=fabrique_utilisateur(MAGASINIER),
        motif="Production",
    )


@pytest.fixture
def facture():
    return Facture.objects.create(numero="FAC-0101", montant=738_000, date=maintenant().date(), client=ClientFactory())


@pytest.fixture
def encaissement(facture):
    return Encaissement.objects.create(montant=738_000, date=maintenant(), facture=facture, reference="WV-58A21K")


@pytest.fixture
def ligne_journal(fabrique_utilisateur):
    return journaliser(fabrique_utilisateur(), Action.CONNEXION, objet="essai")


@pytest.mark.parametrize("nom", ["mouvement", "encaissement", "facture", "ligne_journal"])
def test_rg07_suppression_interdite(request, nom):
    objet = request.getfixturevalue(nom)
    with pytest.raises(ModificationInterdite):
        objet.delete()
    with pytest.raises(ModificationInterdite):
        type(objet).objects.filter(pk=objet.pk).delete()
    assert type(objet).objects.filter(pk=objet.pk).exists()


@pytest.mark.parametrize("nom", ["mouvement", "encaissement", "facture", "ligne_journal"])
def test_rg07_modification_en_masse_interdite(request, nom):
    objet = request.getfixturevalue(nom)
    with pytest.raises(ModificationInterdite):
        type(objet).objects.filter(pk=objet.pk).update(id=objet.pk)


def test_rg07_mouvement_fige(mouvement):
    mouvement.quantite = 1500
    with pytest.raises(ModificationInterdite):
        mouvement.save()
    mouvement.refresh_from_db()
    assert mouvement.quantite == 1200


def test_rg07_montant_encaissement_fige_mais_confirmation_possible(encaissement, fabrique_utilisateur):
    encaissement.confirme, encaissement.montant_remis = True, 738_000
    encaissement.confirme_par = fabrique_utilisateur()
    encaissement.save()
    encaissement.montant = 700_000
    with pytest.raises(ModificationInterdite):
        encaissement.save()


def test_rg07_facture_seul_le_statut_change(facture):
    facture.statut = StatutFacture.PAYEE
    facture.save()
    facture.montant = 1
    with pytest.raises(ModificationInterdite):
        facture.save()


def test_rg07_journal_fige(ligne_journal):
    ligne_journal.detail = "réécrit"
    with pytest.raises(ModificationInterdite):
        ligne_journal.save()


@pytest.mark.parametrize("modele", [MouvementStock, Encaissement, Facture, JournalAction])
def test_rg07_admin_lecture_seule_sans_suppression(modele, fabrique_utilisateur):
    requete = RequestFactory().get("/admin/")
    requete.user = fabrique_utilisateur(is_superuser=True, is_staff=True)
    modele_admin = admin.site._registry[modele]
    assert not modele_admin.has_delete_permission(requete)
    assert not modele_admin.has_change_permission(requete)
    assert not modele_admin.has_add_permission(requete)
