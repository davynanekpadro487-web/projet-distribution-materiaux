"""Intergiciels du socle : portail privé (NF-02), mot de passe provisoire (F-06), politique de contenu (NF-01, B6)."""

from django.shortcuts import redirect
from django.urls import reverse


class NoIndexMiddleware:
    """Aucune page ne doit être indexée par un moteur de recherche (NF-02)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        return response


class MotDePasseProvisoireMiddleware:
    """Un compte au mot de passe provisoire doit le changer avant toute autre page (F-06)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utilisateur = getattr(request, "user", None)
        if utilisateur is not None and utilisateur.is_authenticated and utilisateur.doit_changer_mdp:
            autorises = {reverse("accounts:changer_mdp"), reverse("accounts:deconnexion")}
            if request.path not in autorises and not request.path.startswith(("/static/", "/media/")):
                return redirect("accounts:changer_mdp")
        return self.get_response(request)


# Politique de contenu (NF-01, audit B6) : rien d'extérieur, aucun script ni style écrit dans une page.
# Les styles sont des classes (static/aykan/utilitaires.css), les scripts des fichiers de static/aykan/js/.
# img-src accepte data: (icône vide de l'onglet, signature) et blob: (photo choisie sur le téléphone).
POLITIQUE_DE_CONTENU = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data: blob:",
        "font-src 'self'",
        "connect-src 'self'",
        "manifest-src 'self'",
        "worker-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)
# L'administration de Django (consultation seulement, audit B2) écrit encore quelques styles dans ses pages.
POLITIQUE_ADMINISTRATION = POLITIQUE_DE_CONTENU.replace("style-src 'self'", "style-src 'self' 'unsafe-inline'")
# Ni micro, ni position, ni paiement ; l'appareil photo reste permis à l'application (photo du bon signé).
POLITIQUE_DES_PERMISSIONS = "camera=(self), microphone=(), geolocation=(), payment=(), usb=(), serial=(), bluetooth=()"


class PolitiqueDeContenuMiddleware:
    """En-têtes Content-Security-Policy et Permissions-Policy sur chaque réponse (NF-01, audit B6)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        admin = request.path.startswith("/admin/")
        response.setdefault("Content-Security-Policy", POLITIQUE_ADMINISTRATION if admin else POLITIQUE_DE_CONTENU)
        response.setdefault("Permissions-Policy", POLITIQUE_DES_PERMISSIONS)
        return response
