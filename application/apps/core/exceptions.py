"""Exceptions métier communes : les services les lèvent, les vues les affichent."""


class ErreurMetier(Exception):
    """Une règle de gestion empêche l'opération demandée."""


class ModificationInterdite(ErreurMetier):
    """Un enregistrement de traçabilité ne se supprime pas et ne se modifie pas (RG-07)."""
