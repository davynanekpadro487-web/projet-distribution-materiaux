"""Fixtures et fabriques partagées par les tests (pytest-django, factory_boy)."""

import factory
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.catalog.models import Categorie, PrixPalier, Produit, Unite
from apps.clients.models import Client, TypeClient
from apps.core.horloge import maintenant

MOT_DE_PASSE_TEST = "essai-aykan-2026"

# Navigateurs et appareils des essais de bout en bout (marqueur e2e, facultatifs).
pytest_plugins = ["apps.core.tests.navigateurs"]


@pytest.fixture(autouse=True)
def _cache_vide():
    """Chaque test part d'un cache vide : les échecs de connexion d'un test ne bloquent pas le suivant (B1)."""
    from django.core.cache import cache

    cache.clear()


class UtilisateurFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = get_user_model()
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"utilisateur{n}")
    first_name = "Awa"
    last_name = "Test"
    password = factory.PostGenerationMethodCall("set_password", MOT_DE_PASSE_TEST)

    @factory.post_generation
    def role(self, create, nom_role, **kwargs):
        if create and nom_role:
            self.groups.add(Group.objects.get_or_create(name=nom_role)[0])
        if create:
            self.save()


class ProduitFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Produit

    code = factory.Sequence(lambda n: f"PR-{n:02d}")
    designation = "Brique d'essai"
    categorie = Categorie.BRIQUE
    unite = Unite.PIECE
    qte_par_palette = 1000
    prix = 400
    seuil_min = 100


class PrixPalierFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PrixPalier

    produit = factory.SubFactory(ProduitFactory)
    qte_min = 5000
    prix = 375


class ClientFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Client

    nom_raison = factory.Sequence(lambda n: f"Société {n}")
    type = TypeClient.SOCIETE
    plafond_credit = 1_000_000
    compte_valide = True
    paiement_differe_autorise = True
    cree_le = factory.LazyFunction(maintenant)


@pytest.fixture(autouse=True)
def media_temporaire(settings, tmp_path):
    """Les preuves de livraison des tests (signatures, photos) vont dans un dossier jetable."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def fabrique_utilisateur(db):
    def fabriquer(role=None, **kwargs):
        return UtilisateurFactory(role=role, **kwargs)

    return fabriquer


@pytest.fixture
def instant_demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    return settings
