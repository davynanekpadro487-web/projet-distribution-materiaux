"""F-40 incidents de livraison et F-20 matières premières (RG-07, RG-09, RG-19), aussi hors ligne."""

import uuid
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.catalog.models import MatierePremiere
from apps.catalog.services import mouvement_matiere
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.dashboard.services import alertes
from apps.deliveries.models import Livraison
from apps.deliveries.services import signaler_incident

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"
    settings.DEMO_PASSWORD = "demo-essai-2026"
    call_command("seed_demo", verbosity=0)


def u(identifiant):
    return get_user_model().objects.get(username=identifiant)


def test_f40_incident_signale_et_visible(demo, client):
    l13 = Livraison.objects.get(commande__numero="CMD-0013")
    signaler_incident(u("i.kone"), l13, "CLIENT_ABSENT", "Rappel prévu à 14 h")
    l13.refresh_from_db()
    assert l13.incident == "Client absent : Rappel prévu à 14 h" and l13.statut == "PLANIFIEE"
    assert JournalAction.objects.filter(action=Action.INCIDENT, objet="CMD-0013").exists()
    client.force_login(u("m.kouassi"))
    assert "Client absent" in client.get(reverse("deliveries:planification")).content.decode()
    with pytest.raises(ErreurMetier, match="autre chauffeur"):
        signaler_incident(u("m.traore"), l13, "RETARD")
    with pytest.raises(ErreurMetier, match="Décrivez"):
        signaler_incident(u("i.kone"), l13, "AUTRE")


def test_f40_incident_hors_ligne(demo):
    navigateur = Client(enforce_csrf_checks=True)
    navigateur.force_login(u("i.kone"))
    jeton = navigateur.get(reverse("api:etat")).json()["csrf"]
    l12 = Livraison.objects.get(commande__numero="CMD-0012")
    saisie = {"uuid_client": str(uuid.uuid4()), "nature": "RETARD", "note": "Bouchon à Cocody"}
    url = reverse("api:incident", args=[l12.uuid_client])
    assert navigateur.post(url, saisie, content_type="application/json", HTTP_X_CSRFTOKEN=jeton).status_code == 201
    assert navigateur.post(url, saisie, content_type="application/json", HTTP_X_CSRFTOKEN=jeton).status_code == 200
    assert JournalAction.objects.filter(action=Action.INCIDENT).count() == 1


def test_f20_entrees_consommations_et_alerte(demo, client):
    ciment = MatierePremiere.objects.create(designation="Ciment", unite="sac", seuil_min=Decimal("40"))
    assert any(a.type == "matiere_minimale" for a in alertes())  # RG-19 : 0 sac pour un seuil de 40
    mouvement_matiere(u("p.nguessan"), ciment, Decimal("100"), "ENTREE", "Bon 214")
    mouvement_matiere(u("p.nguessan"), ciment, Decimal("30"), "SORTIE", "Production BR-20")
    ciment.refresh_from_db()
    assert ciment.stock == 70 and not any(a.type == "matiere_minimale" for a in alertes())
    with pytest.raises(ErreurMetier, match="Il ne reste que 70"):
        mouvement_matiere(u("p.nguessan"), ciment, Decimal("80"), "SORTIE")
    with pytest.raises(ErreurMetier, match="magasinier"):
        mouvement_matiere(u("m.kouassi"), ciment, Decimal("1"), "ENTREE")
    assert JournalAction.objects.filter(action=Action.MOUVEMENT_MATIERE).count() == 2
    client.force_login(u("p.nguessan"))
    reponse = client.post(
        reverse("stock:production"),
        {"action": "matiere", "matiere-matiere": ciment.pk, "matiere-sens": "ENTREE", "matiere-quantite": "10"},
    )
    assert reponse.status_code == 302
    ciment.refresh_from_db()
    assert ciment.stock == 80
