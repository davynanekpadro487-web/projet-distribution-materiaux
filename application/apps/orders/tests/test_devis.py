"""F-26, RG-20 : devis au prix courant, validité, transformation aux prix du devis, réédition."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.orders import services
from apps.orders.models import Devis, StatutDevis

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_f26_devis_au_prix_courant_valable_15_jours(demo):
    from apps.clients.models import Client

    riviera = Client.objects.get(nom_raison="Promotion Riviera Sud")
    devis = services.creer_devis(u("m.kouassi"), riviera, [(Produit.objects.get(code="PV-AB"), 150)])
    assert devis.numero == "DEV-0010" and devis.total == 900_000
    assert (devis.date_validite - devis.date).days == 15 and devis.statut == StatutDevis.ENVOYE


def test_rg20_transformation_garde_les_prix_du_devis(demo):
    devis = Devis.objects.get(numero="DEV-0008")
    pvab = Produit.objects.get(code="PV-AB")
    pvab.prix = 7000  # le catalogue change après l'envoi du devis
    pvab.save()
    commande = services.transformer_devis(
        u("m.kouassi"), devis, mode_reception="LIVRAISON", mode_reglement="A_LA_LIVRAISON"
    )
    assert commande.numero == "CMD-0017" and commande.total == 3_132_000
    assert commande.lignes.get(produit=pvab).prix_applique == 6000
    devis.refresh_from_db()
    assert devis.statut == StatutDevis.TRANSFORME and devis.commande == commande
    with pytest.raises(ErreurMetier, match="déjà transformé"):
        services.transformer_devis(u("m.kouassi"), devis)


def test_rg20_devis_expire_a_reediter(demo):
    services.expirer_devis()
    expire = Devis.objects.get(numero="DEV-0007")
    assert expire.statut == StatutDevis.EXPIRE
    with pytest.raises(ErreurMetier, match="RG-20"):
        services.transformer_devis(u("m.kouassi"), expire)
    nouveau = services.reediter_devis(u("m.kouassi"), expire)
    assert nouveau.numero == "DEV-0010" and nouveau.total == 1_250_000 and nouveau.statut == StatutDevis.ENVOYE
    with pytest.raises(ErreurMetier, match="encore valable"):
        services.reediter_devis(u("m.kouassi"), Devis.objects.get(numero="DEV-0008"))


def test_ecrans_devis(demo, client):
    client.force_login(u("m.kouassi"))
    assert client.get(reverse("orders:devis")).status_code == 200
    contenu = client.get(reverse("orders:devis_detail", args=["DEV-0008"])).content.decode()
    assert "3 132 000" in contenu and "Transformer en commande" in contenu and "CMD-0014" in contenu
    pdf = client.get(reverse("orders:devis_pdf", args=["DEV-0008"]))
    assert pdf["Content-Type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    reponse = client.post(
        reverse("orders:devis_transformer", args=["DEV-0008"]),
        {"mode_reception": "LIVRAISON", "mode_reglement": "DIFFERE"},
    )
    assert reponse.status_code == 302 and reponse["Location"] == reverse("orders:detail", args=["CMD-0017"])
    client.force_login(u("p.nguessan"))
    assert client.get(reverse("orders:devis")).status_code == 403


def test_rg20_q66_un_devis_se_reedite_plusieurs_fois(demo):
    """Choix de Davyna du 04/12 : un devis se réédite autant de fois que nécessaire, sous un nouveau numéro."""
    expire = Devis.objects.get(numero="DEV-0007")
    premier = services.reediter_devis(u("m.kouassi"), expire, reeditions_vues=0)
    second = services.reediter_devis(u("m.kouassi"), Devis.objects.get(numero="DEV-0007"), reeditions_vues=1)
    assert (premier.numero, second.numero) == ("DEV-0010", "DEV-0011")
    assert premier.total == second.total == 1_250_000 and second.statut == StatutDevis.ENVOYE
    assert services.reeditions(Devis.objects.get(numero="DEV-0007")) == ["DEV-0010", "DEV-0011"]
    assert JournalAction.objects.filter(action=Action.REEDITION_DEVIS, objet="DEV-0007").count() == 2


def test_rg20_b9_q66_double_clic_refuse(demo):
    """Double clic sur « Rééditer » : le second envoi porte le même nombre de rééditions vues, il est refusé."""
    expire = Devis.objects.get(numero="DEV-0007")
    nouveau = services.reediter_devis(u("m.kouassi"), expire, reeditions_vues=0)
    with pytest.raises(ErreurMetier, match=f"vient d'être réédité : {nouveau.numero}"):
        services.reediter_devis(u("m.kouassi"), Devis.objects.get(numero="DEV-0007"), reeditions_vues=0)
    assert Devis.objects.filter(numero__gt=nouveau.numero).count() == 0


def test_rg20_b9_q66_double_envoi_a_l_ecran(demo, client):
    client.force_login(u("m.kouassi"))
    avant = Devis.objects.count()
    url = reverse("orders:devis_reediter", args=["DEV-0007"])
    client.post(url, {"reeditions_vues": "0"})
    client.post(url, {"reeditions_vues": "0"})
    assert Devis.objects.count() == avant + 1  # un seul devis pour un double clic
    fiche = client.get(reverse("orders:devis_detail", args=["DEV-0007"])).content.decode()
    assert "Déjà réédité" in fiche and "DEV-0010" in fiche and 'name="reeditions_vues" value="1"' in fiche
    assert "Rééditer à nouveau" in fiche
    client.post(url, {"reeditions_vues": "1"})
    assert Devis.objects.count() == avant + 2  # nouvelle réédition voulue (Q66)
    client.post(url)  # formulaire sans le nombre de rééditions vues : refusé
    assert Devis.objects.count() == avant + 2


def test_rg20_consulter_les_devis_n_ecrit_rien(demo, client):
    """La liste et la fiche lisent le statut du jour sans écrire en base (tâche de la nuit)."""
    Devis.objects.filter(numero="DEV-0007").update(statut=StatutDevis.ENVOYE)  # périmé, la nuit n'est pas passée
    client.force_login(u("m.kouassi"))
    liste = client.get(reverse("orders:devis")).content.decode()
    client.get(reverse("orders:devis_detail", args=["DEV-0007"]))
    expire = Devis.objects.get(numero="DEV-0007")
    assert expire.statut == StatutDevis.ENVOYE  # rien d'écrit
    assert expire.statut_du_jour == StatutDevis.EXPIRE and expire.get_statut_du_jour_display() == "Expiré"
    assert "Expiré" in liste


def test_rg20_tache_de_la_nuit_expire_les_devis(demo):
    from io import StringIO

    Devis.objects.filter(numero="DEV-0007").update(statut=StatutDevis.ENVOYE)
    sortie = StringIO()
    call_command("taches_du_jour", stdout=sortie)
    assert Devis.objects.get(numero="DEV-0007").statut == StatutDevis.EXPIRE
    assert "Devis passés « Expiré » : " in sortie.getvalue()
