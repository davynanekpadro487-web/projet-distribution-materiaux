"""Menu du rôle connecté, utilisé par les trois gabarits de base."""

from .horloge import aujourd_hui
from .navigation import menu_du_role
from .roles import ADMINISTRATEUR, CLIENT


def navigation(request):
    utilisateur = getattr(request, "user", None)
    contexte = {"aujourdhui": aujourd_hui()}
    if utilisateur and utilisateur.is_authenticated:
        contexte["role"] = utilisateur.role
        contexte["menu"] = menu_du_role(utilisateur.role, request.path)
        if utilisateur.role == CLIENT:
            contexte["nb_panier"] = len([v for v in request.session.get("panier", {}).values() if int(v) > 0])
        contexte["placeholder_recherche"] = (
            "Compte, produit, client, plaque…"
            if utilisateur.role == ADMINISTRATEUR
            else "Commande, client, produit, plaque…"
        )
    return contexte
