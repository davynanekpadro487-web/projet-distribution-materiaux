"""F-05 : journal des actions, réservé au gérant et à l'administrateur, en lecture seule, filtrable."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from apps.core.models import Action, JournalAction
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER
from apps.core.services import journaliser

pytestmark = pytest.mark.django_db


def test_f05_journaliser_ecrit_qui_quoi_objet_quand(fabrique_utilisateur, instant_demo):
    utilisateur = fabrique_utilisateur(COMMERCIAL)
    ligne = journaliser(utilisateur, Action.VALIDATION, objet="CMD-0014", detail="Accord du gérant")
    assert (ligne.utilisateur, ligne.action, ligne.objet, ligne.detail) == (
        utilisateur,
        Action.VALIDATION,
        "CMD-0014",
        "Accord du gérant",
    )
    assert ligne.date.date().isoformat() == "2026-11-05"


def test_f05_action_inconnue_refusee(fabrique_utilisateur):
    with pytest.raises(ValueError):
        journaliser(fabrique_utilisateur(), "EFFACER_TOUT")


@pytest.mark.parametrize("role", [GERANT, ADMINISTRATEUR])
def test_f05_journal_visible_par_gerant_et_administrateur(client, fabrique_utilisateur, role):
    client.force_login(fabrique_utilisateur(role))
    reponse = client.get(reverse("core:journal"))
    assert reponse.status_code == 200
    assert "Journal des actions" in reponse.content.decode()


@pytest.mark.parametrize("role", [COMMERCIAL, MAGASINIER, CHAUFFEUR, CLIENT])
def test_f05_journal_interdit_aux_autres_roles(client, fabrique_utilisateur, role):
    client.force_login(fabrique_utilisateur(role))
    assert client.get(reverse("core:journal")).status_code == 403


def test_f05_journal_en_lecture_seule(client, fabrique_utilisateur):
    client.force_login(fabrique_utilisateur(GERANT))
    assert client.post(reverse("core:journal")).status_code == 405


def test_f05_filtres_utilisateur_action_date(client, fabrique_utilisateur):
    gerant = fabrique_utilisateur(GERANT)
    commercial = fabrique_utilisateur(COMMERCIAL)
    jour = datetime(2026, 11, 5, 9, 0, tzinfo=ZoneInfo("Africa/Abidjan"))
    JournalAction.objects.create(utilisateur=commercial, action=Action.VALIDATION, objet="CMD-0013", date=jour)
    JournalAction.objects.create(
        utilisateur=commercial, action=Action.CONNEXION, objet="m.kouassi", date=jour.replace(day=4)
    )
    client.force_login(gerant)

    def objets(**filtres):
        reponse = client.get(reverse("core:journal"), filtres)
        return [ligne.objet for ligne in reponse.context["page"]]

    assert objets(utilisateur=commercial.pk, action=Action.VALIDATION) == ["CMD-0013"]
    assert objets(utilisateur=commercial.pk, date="2026-11-04") == ["m.kouassi"]
    assert "CMD-0013" not in objets(action=Action.CONNEXION)


def test_f05_filtre_htmx_ne_renvoie_que_le_tableau(client, fabrique_utilisateur):
    client.force_login(fabrique_utilisateur(ADMINISTRATEUR))
    reponse = client.get(reverse("core:journal"), {"action": Action.CONNEXION}, HTTP_HX_REQUEST="true")
    contenu = reponse.content.decode()
    assert "<table" in contenu and "<nav" not in contenu.split("<table")[0]
    assert "ak-lateral" not in contenu
