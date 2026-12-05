"""L'administration Django en lecture seule pour les données métier (RG-07, RG-09, F-05, audit B2).

Avant : commandes, devis, livraisons, créances, casses, inventaires… y étaient modifiables par un
superutilisateur, sans contrôle des statuts ni journal. Maintenant, toute modification passe par les écrans,
qui appliquent les règles et journalisent. Les fournisseurs aussi, depuis leur écran dans Catalogue et prix
(F-12, Q71).
"""

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse

from apps.catalog.models import Fournisseur
from apps.orders.models import Commande

pytestmark = pytest.mark.django_db

EDITABLES = set()


@pytest.fixture
def racine(db):
    return get_user_model().objects.create_superuser("racine", password="racine-essai-2026")


def requete(utilisateur):
    r = RequestFactory().get("/admin/")
    r.user = utilisateur
    return r


def test_b2_tous_les_modeles_metier_en_lecture_seule(racine):
    r = requete(racine)
    modifiables = []
    for modele, modele_admin in admin.site._registry.items():
        if modele in EDITABLES:
            continue
        assert modele_admin.has_view_permission(r), modele
        droits = (
            modele_admin.has_add_permission(r),
            modele_admin.has_change_permission(r),
            modele_admin.has_delete_permission(r),
        )
        if any(droits):
            modifiables.append(modele._meta.label)
        for classe in modele_admin.inlines:
            en_ligne = classe(modele, admin.site)
            if (
                en_ligne.has_add_permission(r, None)
                or en_ligne.has_change_permission(r)
                or en_ligne.has_delete_permission(r)
            ):
                modifiables.append(f"{modele._meta.label} > {en_ligne.model._meta.label}")
    assert not modifiables, modifiables


def test_b2_f12_les_fournisseurs_en_lecture_seule_dans_l_administration(racine):
    modele_admin = admin.site._registry[Fournisseur]
    r = requete(racine)
    assert modele_admin.has_view_permission(r)
    assert not (modele_admin.has_add_permission(r) or modele_admin.has_change_permission(r))


def test_b2_modifier_une_commande_par_l_administration_refuse(settings, racine, client):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)
    commande = Commande.objects.get(numero="CMD-0012")
    client.force_login(racine)
    url = reverse("admin:orders_commande_change", args=[commande.pk])
    assert client.get(url).status_code == 200  # consultation
    reponse = client.post(url, {"statut": "CLOTUREE"})
    assert reponse.status_code == 403
    commande.refresh_from_db()
    assert commande.statut == "EN_LIVRAISON"
