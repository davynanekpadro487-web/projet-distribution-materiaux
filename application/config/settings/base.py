"""Réglages communs d'AYKAN Gestion (développement et production)."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, []),
    AYKAN_INSTANT_DEMO=(str, ""),
    SESSION_INACTIVITE_SECONDES=(int, 30 * 60),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_htmx",
    "rest_framework",
    "apps.core",
    "apps.accounts",
    "apps.catalog",
    "apps.clients",
    "apps.stock",
    "apps.orders",
    "apps.deliveries",
    "apps.payments",
    "apps.portal",
    "apps.dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "apps.core.middleware.NoIndexMiddleware",
    "apps.core.middleware.MotDePasseProvisoireMiddleware",
    "apps.core.middleware.PolitiqueDeContenuMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.navigation",
            ],
            "builtins": [
                "apps.core.templatetags.typo",
                "apps.core.templatetags.dates",
                "apps.core.templatetags.statuts",
                "apps.core.templatetags.jauges",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ATOMIC_REQUESTS"] = True

AUTH_USER_MODEL = "accounts.Utilisateur"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:connexion"

# Connexion : le modèle de Django avec un verrou après trop d'échecs (NF-01, audit B1, Q65).
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.ConnexionLimitee"]
# Derrière un proxy (nginx…), l'adresse du poste est la dernière de X-Forwarded-For. À n'activer que si
# le proxy remplace cet en-tête : sinon un client pourrait l'inventer.
AYKAN_DERRIERE_PROXY = env.bool("AYKAN_DERRIERE_PROXY", default=False)

LOGIN_REDIRECT_URL = "accounts:accueil"
LOGOUT_REDIRECT_URL = "accounts:connexion"

# Session expirée après 30 minutes d'inactivité (NF-01) : le délai repart à chaque requête.
SESSION_COOKIE_AGE = env("SESSION_INACTIVITE_SECONDES")
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Abidjan"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Saisies du terrain : une confirmation hors ligne porte sa photo en base64 dans le JSON. Le téléphone la
# réduit (~300 Ko) ; le serveur accepte jusqu'à la limite de la photo (8 Mo, base64 compris) avant de
# répondre « trop lourde » par une règle (audit A2). Au-delà, 400 : la file réessaie puis met de côté.
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Horloge métier : fige « maintenant » pour la démonstration (vide en production).
AYKAN_INSTANT_DEMO = env("AYKAN_INSTANT_DEMO")

# Version du cache hors ligne : à changer pour forcer les téléphones à recharger l'app shell.
AYKAN_VERSION_HORS_LIGNE = "2026-12-04.3"

# Sauvegardes quotidiennes (NF-08) : dossier et nombre de jours gardés.
AYKAN_DOSSIER_SAUVEGARDES = env.path("AYKAN_DOSSIER_SAUVEGARDES", default=str(BASE_DIR / "sauvegardes"))
AYKAN_SAUVEGARDES_A_GARDER = env.int("AYKAN_SAUVEGARDES_A_GARDER", default=30)

# Mot de passe commun des comptes de démonstration (seed_demo), jamais écrit dans le code.
DEMO_PASSWORD = env("DEMO_PASSWORD", default="")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}
