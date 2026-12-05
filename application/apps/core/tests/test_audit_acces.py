"""Audit des accès (RG-22, NF-01, NF-02) : chaque URL de l'application est passée en revue.

- Un visiteur anonyme n'obtient aucune page, sauf la courte liste des pages publiques.
- Un client du portail n'atteint aucun écran de l'espace interne.
"""

import uuid

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from apps.core.roles import CLIENT

pytestmark = pytest.mark.django_db

PUBLIQUES = {
    "accounts:connexion",
    "accounts:mot_de_passe_oublie",
    "core:robots",
    "core:service_worker",
    "core:manifeste",
    "core:hors_ligne",
    "portal:inscription",
}
CLIENT_AUTORISE = {
    "portal:catalogue",
    "portal:commande",
    "portal:suivi",
    "portal:factures",
    "portal:compte",
    "portal:panier",
    "payments:facture",
    "payments:facture_pdf",
    "orders:bon",
    "deliveries:bon",
    "accounts:accueil",
    "accounts:changer_mdp",
    "accounts:deconnexion",
}
VALEURS = {"int": 1, "str": "X-0001", "uuid": uuid.UUID("00000000-0000-4000-8000-000000000000")}


def urls_nommees(motifs=None, espace=""):
    for motif in motifs if motifs is not None else get_resolver().url_patterns:
        if isinstance(motif, URLResolver):
            if motif.namespace == "admin":
                continue
            yield from urls_nommees(motif.url_patterns, f"{motif.namespace}:" if motif.namespace else espace)
        elif isinstance(motif, URLPattern) and motif.name:
            nom = f"{espace}{motif.name}"
            convertisseurs = getattr(motif.pattern, "converters", {})
            kwargs = {
                cle: VALEURS.get(type(c).__name__.replace("Converter", "").lower(), "X-0001")
                for cle, c in convertisseurs.items()
            }
            yield nom, reverse(nom, kwargs=kwargs or None)


TOUTES = sorted(set(urls_nommees()))


def test_l_audit_couvre_toute_l_application():
    assert len(TOUTES) > 60


@pytest.mark.parametrize("nom, url", TOUTES)
def test_rg22_aucune_page_pour_un_anonyme(client, nom, url):
    if nom in PUBLIQUES:
        return
    for methode in (client.get, client.post):
        reponse = methode(url)
        assert reponse.status_code in (302, 403, 404, 405), f"{nom} ({url}) répond {reponse.status_code}"
        if reponse.status_code == 302:
            assert reponse["Location"].startswith(reverse("accounts:connexion")), f"{nom} redirige ailleurs"


@pytest.mark.parametrize("nom, url", TOUTES)
def test_rg22_un_client_n_atteint_pas_l_espace_interne(client, fabrique_utilisateur, nom, url):
    if nom in PUBLIQUES or nom in CLIENT_AUTORISE:
        return
    client.force_login(fabrique_utilisateur(CLIENT))
    reponse = client.get(url)
    assert reponse.status_code in (403, 404, 405), f"{nom} ({url}) répond {reponse.status_code} à un client"
