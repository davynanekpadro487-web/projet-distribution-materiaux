"""Authentification par identifiant et mot de passe, avec le verrou des tentatives (NF-01, audit B1)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from . import verrou


class ConnexionLimitee(ModelBackend):
    """Le modèle de Django, mais un identifiant ou une adresse bloqués ne se connectent pas.

    Couvre toutes les entrées, y compris la connexion de l'administration Django. ``PermissionDenied``
    arrête Django sans essayer d'autre moyen, et l'échec est signalé (journal, compteur).
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifiant = username if username is not None else kwargs.get(get_user_model().USERNAME_FIELD)
        if identifiant and verrou.bloquee(identifiant, request):
            raise PermissionDenied
        return super().authenticate(request, username=username, password=password, **kwargs)
