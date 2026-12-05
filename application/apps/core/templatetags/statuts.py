"""Badge de statut : la classe ak-badge--… d'un statut de commande, toujours avec son libellé."""

from django import template

register = template.Library()

CLASSES = {
    "EN_ATTENTE": "attente",
    "VALIDEE": "validee",
    "EN_PREPARATION": "preparation",
    "EN_LIVRAISON": "livraison",
    "LIVREE": "livree",
    "LIVREE_PARTIELLEMENT": "livree",
    "CLOTUREE": "cloturee",
    "ANNULEE": "annulee",
}


@register.filter
def classe_statut(statut):
    return CLASSES.get(statut, "cloturee")
