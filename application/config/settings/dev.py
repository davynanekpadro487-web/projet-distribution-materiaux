"""Réglages de développement (poste local)."""

from .base import *  # noqa: F401,F403

DEBUG = True
# « .localhost » accepte aussi gerant.localhost, chauffeur.localhost… : un rôle par onglet pendant la
# démonstration, car chaque nom garde sa propre session (les cookies ne dépendent pas du port).
ALLOWED_HOSTS = ["127.0.0.1", ".localhost"]

# Essai sur un téléphone du réseau local, en HTTPS : « python manage.py servir_https » donne ici
# l'adresse du Mac. Django vérifie alors l'origine des formulaires (CSRF) sur cette même adresse.
HOTE_ESSAI = env("AYKAN_HOTE_ESSAI", default="")
if HOTE_ESSAI:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, HOTE_ESSAI]
