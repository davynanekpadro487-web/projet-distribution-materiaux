"""Typographie des écrans rendus : jamais d'espace ordinaire entre un nombre et son unité (CONVENTIONS, audit § 5).

L'audit relevait une cinquantaine de « 30 jours », « 12 % », « 3 palettes » écrits avec une espace ordinaire :
la ligne pouvait se couper entre le nombre et l'unité. Ce test parcourt tous les écrans de la démonstration,
et quelques fiches, et cherche ces espaces dans le texte affiché, balises comprises (« <b>30</b> jours »).
"""

import re

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.core.navigation import ECRANS
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER

pytestmark = pytest.mark.django_db

COMPTES = {
    GERANT: "s.aka",
    ADMINISTRATEUR: "a.coulibaly",
    COMMERCIAL: "m.kouassi",
    MAGASINIER: "p.nguessan",
    CHAUFFEUR: "i.kone",
    CLIENT: "kouadio.batiment",
}

UNITES = r"jours?|%|palettes?|FCFA|m²|pièces?|mois|ans?"
# Un chiffre, d'éventuelles balises fermantes ou ouvrantes, une espace ordinaire, puis l'unité.
FAUTE = re.compile(rf"\d(?:</?[a-z][^>]*>)* (?:<[a-z][^>]*>)*(?:{UNITES})(?![\w²])")


def texte_visible(html):
    """Le corps de la page, sans les scripts ni les attributs (un aria-label se lit, mais ne se coupe pas)."""
    corps = html.split("<body", 1)[-1]
    corps = re.sub(r"<script\b.*?</script>", "", corps, flags=re.S)
    corps = re.sub(r"<template\b.*?</template>", "", corps, flags=re.S)
    return re.sub(r"<([a-z0-9]+)\b[^>]*>", r"<\1>", corps)


def fautes(html):
    return sorted({m.group(0) for m in FAUTE.finditer(texte_visible(html))})


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_typographie_tous_les_ecrans(demo, client):
    releve = {}
    for cle, ecran in ECRANS.items():
        client.force_login(u(COMPTES[ecran.roles[0]]))
        trouve = fautes(client.get(reverse(ecran.url)).content.decode())
        if trouve:
            releve[cle] = trouve
    assert not releve, releve


@pytest.mark.parametrize(
    "identifiant, nom, args",
    [
        ("m.kouassi", "orders:detail", ["CMD-0014"]),
        ("m.kouassi", "orders:detail", ["CMD-0010"]),
        ("m.kouassi", "orders:devis_detail", ["DEV-0008"]),
        ("m.kouassi", "orders:devis_detail", ["DEV-0007"]),
        ("s.aka", "orders:accords_credit", []),
        ("m.kouassi", "clients:liste", []),
        ("s.aka", "dashboard:rapports", []),
        ("m.kouassi", "payments:creances", []),
        ("kouadio.batiment", "payments:facture", ["FAC-0091"]),
    ],
)
def test_typographie_fiches(demo, client, identifiant, nom, args):
    client.force_login(u(identifiant))
    reponse = client.get(reverse(nom, args=args))
    assert reponse.status_code == 200
    assert not fautes(reponse.content.decode())


def test_typographie_fiches_clients_et_tournee(demo, client):
    """Chaque fiche client (commercial) et chaque livraison de la tournée (chauffeur)."""
    from apps.clients.models import Client
    from apps.deliveries.models import Livraison

    releve = {}
    client.force_login(u("m.kouassi"))
    for pk in Client.objects.values_list("pk", flat=True):
        trouve = fautes(client.get(reverse("clients:fiche", args=[pk])).content.decode())
        if trouve:
            releve[f"client {pk}"] = trouve
    client.force_login(u("i.kone"))
    for livraison in Livraison.objects.filter(chauffeur__utilisateur__username="i.kone"):
        reponse = client.get(reverse("deliveries:confirmer", args=[livraison.uuid_client]))
        if reponse.status_code == 200 and fautes(reponse.content.decode()):
            releve[str(livraison.uuid_client)] = fautes(reponse.content.decode())
    assert not releve, releve


@pytest.fixture
def html_des_pdf(monkeypatch):
    """Capture le HTML donné à WeasyPrint (le PDF lui-même n'est pas produit : plus rapide)."""
    import weasyprint

    rendus = []

    class FauxHTML:
        def __init__(self, string, base_url):
            rendus.append(string)

        def write_pdf(self):
            return b"%PDF-"

    monkeypatch.setattr(weasyprint, "HTML", FauxHTML)
    return rendus


def test_typographie_et_jetons_des_pdf(demo, client, html_des_pdf):
    """Les 5 documents PDF : typographie française, styles par les jetons du design (F-28, F-41, F-49)."""
    from apps.deliveries.models import Livraison

    livraison = Livraison.objects.exclude(confirmee_le=None).first()
    client.force_login(u("m.kouassi"))
    for url in [
        reverse("orders:bon", args=["CMD-0014"]),
        reverse("orders:devis_pdf", args=["DEV-0008"]),
        reverse("payments:facture_pdf", args=["FAC-0091"]),
        reverse("deliveries:bon", args=[livraison.uuid_client]),
    ]:
        assert client.get(url).status_code == 200
    client.force_login(u("s.aka"))
    assert client.get(reverse("dashboard:rapports") + "?format=pdf").status_code == 200
    assert len(html_des_pdf) == 5
    for html in html_des_pdf:
        assert not fautes(html)
        assert '<link rel="stylesheet" href="aykan/tokens.css">' in html
        assert "<style" not in html and not re.search(r"#[0-9a-fA-F]{6}\b", html)
