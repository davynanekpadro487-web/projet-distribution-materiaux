"""Synchronisation des saisies du terrain (NF-06) : idempotence par ``uuid_client`` et heure de saisie.

Chaque point d'entrée JSON reçoit une saisie faite sur le téléphone, peut-être hors ligne et
il y a longtemps. Un renvoi de la même saisie (même ``uuid_client``) ne refait rien.
"""

import uuid
from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response

from .exceptions import ErreurMetier
from .horloge import maintenant
from .models import SaisieHorsLigne
from .permissions import a_un_role


class RoleTerrain(permissions.BasePermission):
    """Autorise les seuls rôles déclarés par la vue (``roles_requis``), vérifiés côté serveur (RG-22)."""

    message = "Votre rôle ne permet pas cette saisie."

    def has_permission(self, request, view):
        return a_un_role(request.user, *getattr(view, "roles_requis", ()))


def heure_de_saisie(brut):
    """Heure de la saisie sur le téléphone ; ramenée à maintenant si absente, illisible ou dans le futur."""
    instant = maintenant()
    if not brut:
        return instant
    try:
        saisie = datetime.fromisoformat(str(brut).replace("Z", "+00:00"))
    except ValueError:
        return instant
    if timezone.is_naive(saisie):
        saisie = timezone.make_aware(saisie)
    if saisie > instant + timedelta(minutes=5) or saisie < instant - timedelta(days=7):
        return instant
    return saisie


# ---------------------------------------------------------------- lecture des champs d'une saisie (audit A3)

SAISIE_ILLISIBLE = "Saisie illisible : recommencez-la depuis l'écran."


def entier(valeur, libelle):
    """Nombre entier d'une saisie ; « 2 500 » est lu, « deux mille » ou 2.5 sont refusés (ErreurMetier)."""
    if isinstance(valeur, bool) or valeur is None:
        raise ErreurMetier(f"{libelle} illisible : un nombre entier est attendu.")
    brut = str(valeur).replace(" ", "").replace("\u202f", "").replace("\u00a0", "")
    if not brut.lstrip("-").isdigit():
        raise ErreurMetier(f"{libelle} illisible : un nombre entier est attendu.")
    return int(brut)


def texte(valeur, libelle, longueur=None):
    """Texte d'une saisie (vide si absent) ; un autre type, ou un texte trop long, est refusé."""
    if valeur is None:
        return ""
    if not isinstance(valeur, str):
        raise ErreurMetier(f"{libelle} illisible.")
    if longueur is not None and len(valeur.strip()) > longueur:
        raise ErreurMetier(f"{libelle} : {longueur} caractères au plus.")
    return valeur


def cle(valeur, libelle):
    """Identifiant (UUID) d'une saisie, ou ``None`` s'il est absent."""
    if valeur in (None, ""):
        return None
    try:
        return uuid.UUID(str(valeur))
    except ValueError:
        raise ErreurMetier(f"{libelle} illisible.") from None


def trouver(queryset, libelle, **criteres):
    """Objet désigné par une saisie ; introuvable ou mal désigné, c'est un refus, pas une erreur 500."""
    try:
        return queryset.get(**criteres)
    except (queryset.model.DoesNotExist, ValueError, TypeError, ValidationError):
        raise ErreurMetier(f"{libelle} introuvable.") from None


def traiter(request, nature, action):
    """Exécute ``action(instant)`` une seule fois par ``uuid_client`` ; renvoie la réponse JSON.

    - 201 : saisie enregistrée ;
    - 200 : déjà reçue, rien n'est refait ;
    - 422 : refusée par une règle de gestion, ou illisible (inutile de la renvoyer telle quelle).

    ``action`` lit elle-même les champs de la saisie (``entier``, ``texte``, ``cle``, ``trouver``) : une valeur
    illisible ou trop longue est un refus clair (422), jamais une erreur 500 qui bloquerait la file (audit A3).
    """
    if not isinstance(request.data, dict):
        return Response({"statut": "refusee", "erreur": SAISIE_ILLISIBLE}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    try:
        cle = uuid.UUID(str(request.data.get("uuid_client", "")))
    except ValueError:
        return Response({"erreur": "Identifiant de saisie manquant."}, status=status.HTTP_400_BAD_REQUEST)
    existante = SaisieHorsLigne.objects.filter(uuid_client=cle).first()
    if existante is not None:
        return Response({"statut": "deja_recue", "message": existante.resultat}, status=status.HTTP_200_OK)
    instant = heure_de_saisie(request.data.get("saisie_le"))
    try:
        with transaction.atomic():
            SaisieHorsLigne.objects.create(
                uuid_client=cle, nature=nature, utilisateur=request.user, saisie_le=instant, recue_le=maintenant()
            )
            message = action(instant) or "Enregistrée"
            SaisieHorsLigne.objects.filter(uuid_client=cle).update(resultat=str(message)[:200])
    except IntegrityError:
        return Response({"statut": "deja_recue", "message": ""}, status=status.HTTP_200_OK)
    except ErreurMetier as erreur:
        return Response({"statut": "refusee", "erreur": str(erreur)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response({"statut": "enregistree", "message": str(message)}, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------- formulaires du terrain envoyés en ligne


class DejaRecue(Exception):
    """La même saisie (même clé) est déjà enregistrée : rien n'est refait (NF-06)."""


MESSAGE_DEJA_RECUE = "Cette saisie était déjà enregistrée : rien n'a été refait."


def une_seule_fois(request, nature, action):
    """Exécute ``action()`` une seule fois par clé ``uuid_saisie`` d'un formulaire du terrain (NF-06, Q58).

    En ligne, le téléphone envoie le formulaire avec une clé. Si la réponse ne lui parvient pas (réseau faible,
    Wi-Fi sans Internet), il garde la saisie dans sa file avec la même clé : l'API la reconnaît alors
    (``traiter``) et ne la refait pas. La clé est notée dans la même transaction que la saisie.
    Sans clé (navigateur sans JavaScript), ``action()`` s'exécute simplement. Lève ``DejaRecue``.
    """
    try:
        cle = uuid.UUID(str(request.POST.get("uuid_saisie", "")))
    except ValueError:
        return action()
    if SaisieHorsLigne.objects.filter(uuid_client=cle).exists():
        raise DejaRecue
    instant = maintenant()
    try:
        with transaction.atomic():
            SaisieHorsLigne.objects.create(
                uuid_client=cle,
                nature=nature,
                utilisateur=request.user,
                saisie_le=instant,
                recue_le=instant,
                resultat="Enregistrée en ligne",
            )
            return action()
    except IntegrityError:
        if SaisieHorsLigne.objects.filter(uuid_client=cle).exists():
            raise DejaRecue from None  # reçue entre-temps par la file : la première l'emporte
        raise


def reussite(request, url):
    """Réponse après un enregistrement : redirection, ou adresse en JSON pour un envoi du téléphone (NF-06).

    Le téléphone suit lui-même l'adresse : la page d'arrivée affiche le message de réussite.
    """
    from django.http import JsonResponse
    from django.shortcuts import redirect

    if request.headers.get("X-Aykan-Envoi"):
        return JsonResponse({"retour": url})
    return redirect(url)
