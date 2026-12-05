"""Synchronisation du terrain (NF-06) : heure de saisie, saisie mal formée, collision de clé (audit § 5).

Complète la couverture de ``apps/core/terrain.py`` sur les cas que les essais par l'API n'atteignent pas :
une heure illisible ou incohérente, et deux envois de la même clé qui se croisent.
"""

import uuid
from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.core import terrain
from apps.core.horloge import maintenant
from apps.core.models import SaisieHorsLigne
from conftest import UtilisateurFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def instant_fige(settings):
    settings.AYKAN_INSTANT_DEMO = "2026-11-05T10:42"


# ---------------------------------------------------------------- heure de la saisie sur le téléphone


@pytest.mark.parametrize("brut", [None, "", "hier soir", "2026-13-45T99:00", 12])
def test_nf06_heure_absente_ou_illisible_ramenee_a_maintenant(brut):
    avant = maintenant()
    instant = terrain.heure_de_saisie(brut)
    assert avant <= instant <= maintenant()


def test_nf06_heure_du_telephone_gardee_si_plausible():
    instant = terrain.heure_de_saisie("2026-11-05T08:15:00+00:00")
    assert instant.isoformat() == "2026-11-05T08:15:00+00:00"


def test_nf06_heure_au_format_z_et_heure_naive():
    assert terrain.heure_de_saisie("2026-11-05T08:15:00Z").isoformat() == "2026-11-05T08:15:00+00:00"
    naive = terrain.heure_de_saisie("2026-11-05T08:15:00")
    assert timezone.is_aware(naive) and naive.hour == 8


@pytest.mark.parametrize("decalage", [timedelta(hours=1), timedelta(days=-8)])
def test_nf06_heure_dans_le_futur_ou_trop_ancienne_ramenee_a_maintenant(decalage):
    """Téléphone mal réglé : plus de 5 minutes d'avance ou plus de 7 jours de retard."""
    saisie = (maintenant() + decalage).isoformat()
    instant = terrain.heure_de_saisie(saisie)
    assert abs(instant - maintenant()) < timedelta(seconds=5)


# ---------------------------------------------------------------- envoi par l'API (traiter)


def requete(donnees, utilisateur=None):
    return SimpleNamespace(data=donnees, user=utilisateur or UtilisateurFactory())


def test_nf06_corps_qui_n_est_pas_un_objet_refuse_en_422():
    reponse = terrain.traiter(requete(["pas", "un", "objet"]), "essai", lambda instant: "fait")
    assert reponse.status_code == 422 and reponse.data["erreur"] == terrain.SAISIE_ILLISIBLE


def test_nf06_saisie_sans_identifiant_refusee_en_400():
    reponse = terrain.traiter(requete({"uuid_client": "abc"}), "essai", lambda instant: "fait")
    assert reponse.status_code == 400


def test_nf06_collision_de_cle_entre_deux_envois_croises():
    """Deux envois de la même saisie arrivent ensemble : le second bute sur la clé unique et répond « déjà reçue »."""
    action = mock.Mock(return_value="fait")
    with mock.patch.object(SaisieHorsLigne.objects, "create", side_effect=IntegrityError("doublon")):
        reponse = terrain.traiter(requete({"uuid_client": str(uuid.uuid4())}), "essai", action)
    assert reponse.status_code == 200 and reponse.data["statut"] == "deja_recue"
    action.assert_not_called()


def test_nf06_message_long_tronque_a_200_caracteres():
    cle = uuid.uuid4()
    reponse = terrain.traiter(requete({"uuid_client": str(cle)}), "essai", lambda instant: "x" * 500)
    assert reponse.status_code == 201
    assert len(SaisieHorsLigne.objects.get(uuid_client=cle).resultat) == 200


# ---------------------------------------------------------------- formulaires envoyés en ligne (une_seule_fois)


def formulaire(cle, utilisateur=None):
    return SimpleNamespace(POST={"uuid_saisie": str(cle)}, user=utilisateur or UtilisateurFactory())


def test_nf06_formulaire_sans_cle_execute_simplement():
    assert terrain.une_seule_fois(formulaire(""), "essai", lambda: "fait") == "fait"
    assert not SaisieHorsLigne.objects.exists()


def test_nf06_formulaire_deja_recu_ne_refait_rien():
    cle = uuid.uuid4()
    assert terrain.une_seule_fois(formulaire(cle), "essai", lambda: "fait") == "fait"
    action = mock.Mock()
    with pytest.raises(terrain.DejaRecue):
        terrain.une_seule_fois(formulaire(cle), "essai", action)
    action.assert_not_called()


def test_nf06_formulaire_croise_avec_la_file_la_premiere_l_emporte():
    """La file du téléphone enregistre la clé pendant l'envoi du formulaire : celui-ci répond « déjà reçue »."""
    recherche = mock.Mock()
    recherche.return_value.exists.side_effect = [False, True]  # absente avant, présente après la collision
    action = mock.Mock()
    with (
        mock.patch.object(SaisieHorsLigne.objects, "filter", recherche),
        mock.patch.object(SaisieHorsLigne.objects, "create", side_effect=IntegrityError("doublon")),
    ):
        with pytest.raises(terrain.DejaRecue):
            terrain.une_seule_fois(formulaire(uuid.uuid4()), "essai", action)
    action.assert_not_called()


def test_nf06_autre_erreur_d_integrite_remonte():
    """Une erreur d'intégrité qui ne vient pas de la clé n'est pas maquillée en « déjà reçue »."""

    def action():
        raise IntegrityError("autre contrainte")

    with pytest.raises(IntegrityError):
        terrain.une_seule_fois(formulaire(uuid.uuid4()), "essai", action)
