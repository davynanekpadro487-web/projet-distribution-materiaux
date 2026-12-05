"""Réglages de production : HTTPS forcé, cookies sécurisés, fichiers statiques compressés, journal d'erreurs."""

from pathlib import Path

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, env

DEBUG = False
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# Cache partagé par les processus de gunicorn : les compteurs d'échecs de connexion (audit B1) valent pour
# tout le serveur, pas pour un seul processus. Un dossier local suffit, sans dépendance de plus.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": env("AYKAN_DOSSIER_CACHE", default=str(BASE_DIR / "var" / "cache")),
    }
}

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Pas d'inscription à la liste « preload » HSTS : c'est un engagement définitif auprès des navigateurs,
# à décider seulement quand le nom de domaine d'AYKAN sera fixé.
SILENCED_SYSTEM_CHECKS = ["security.W021"]

# Journal du serveur (audit B7). Deux fichiers tournants dans var/journaux (ou AYKAN_DOSSIER_JOURNAUX) :
# - aykan.log : informations, avertissements et erreurs, 10 fichiers de 5 Mo au plus ;
# - erreurs.log : les erreurs seules (erreurs 500 avec leur trace), à lire par l'administrateur.
# La sortie de gunicorn garde les avertissements. Pas d'envoi par e-mail : les notifications sont hors périmètre (F-35).
DOSSIER_JOURNAUX = Path(env("AYKAN_DOSSIER_JOURNAUX", default=str(BASE_DIR / "var" / "journaux")))
DOSSIER_JOURNAUX.mkdir(parents=True, exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "detaille": {"format": "{asctime} {levelname} {name} : {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "level": "WARNING", "formatter": "detaille"},
        "fichier": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": DOSSIER_JOURNAUX / "aykan.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 10,
            "encoding": "utf-8",
            "level": "INFO",
            "formatter": "detaille",
        },
        "erreurs": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": DOSSIER_JOURNAUX / "erreurs.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 10,
            "encoding": "utf-8",
            "level": "ERROR",
            "formatter": "detaille",
        },
    },
    "root": {"handlers": ["console", "fichier", "erreurs"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console", "fichier", "erreurs"], "level": "INFO", "propagate": False},
    },
}
