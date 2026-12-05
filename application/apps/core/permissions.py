"""Contrôle des rôles côté serveur (RG-09, RG-22) : un lien direct ne contourne jamais le rôle.

Un refus renvoie une réponse 403 (sans lever d'exception) : la transaction de la requête
est validée, donc la ligne « Accès refusé » du journal est bien conservée (F-05).
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render

from .models import Action
from .services import journaliser


def a_un_role(utilisateur, *roles):
    """Vrai si l'utilisateur connecté et actif appartient à l'un des rôles (groupes) donnés."""
    if not (utilisateur and utilisateur.is_authenticated and utilisateur.is_active):
        return False
    return utilisateur.groups.filter(name__in=roles).exists()


def controler_acces(request, roles):
    """Renvoie la réponse à donner si l'accès est refusé, ou ``None`` s'il est autorisé (RG-22).

    Anonyme : renvoi vers la connexion. Mauvais rôle : 403, tracé au journal.
    """
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if a_un_role(request.user, *roles):
        return None
    journaliser(
        request.user,
        Action.ACCES_REFUSE,
        objet=request.path,
        detail=f"Rôles autorisés : {', '.join(roles)}",
    )
    return render(request, "403.html", status=403)


def role_requis(*roles):
    """Décorateur de vue : connexion obligatoire puis l'un des rôles donnés (RG-22)."""

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            refus = controler_acces(request, roles)
            if refus is not None:
                return refus
            return vue(request, *args, **kwargs)

        enveloppe.roles_requis = roles
        return enveloppe

    return decorateur


class RoleRequisMixin:
    """Équivalent de ``role_requis`` pour les vues fondées sur des classes."""

    roles_requis: tuple = ()

    def dispatch(self, request, *args, **kwargs):
        refus = controler_acces(request, self.roles_requis)
        if refus is not None:
            return refus
        return super().dispatch(request, *args, **kwargs)


def peut_voir_document(utilisateur, client, chauffeur=None):
    """Documents d'une commande (PDF) : l'équipe du bureau, le client concerné, le chauffeur de la livraison."""
    from .roles import ADMINISTRATEUR, CLIENT, COMMERCIAL, GERANT

    if a_un_role(utilisateur, COMMERCIAL, GERANT, ADMINISTRATEUR):
        return True
    if a_un_role(utilisateur, CLIENT) and getattr(utilisateur, "client", None) == client:
        return True
    return chauffeur is not None and chauffeur.utilisateur_id == utilisateur.pk


def connexion_requise(vue):
    """Décorateur de document : un anonyme va à la connexion avant toute recherche d'objet (audit B8).

    Sans cela, un numéro inexistant répond 404 et un numéro existant renvoie à la connexion : un anonyme
    apprendrait quels numéros existent.
    """

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        return vue(request, *args, **kwargs)

    return enveloppe


def refus_document(request, client, chauffeur=None):
    """Réponse 403 journalisée si l'utilisateur ne peut pas voir ce document, sinon ``None`` (F-05, audit B8)."""
    if peut_voir_document(request.user, client, chauffeur):
        return None
    journaliser(request.user, Action.ACCES_REFUSE, objet=request.path, detail="Document d'un autre client")
    return render(request, "403.html", status=403)
