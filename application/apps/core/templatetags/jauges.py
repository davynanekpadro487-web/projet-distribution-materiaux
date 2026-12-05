"""Jauges sans style écrit dans la page (audit B6).

La largeur d'une jauge (stock, crédit, chargement) était écrite en ``style="width: 42.5%"``. La politique de
contenu interdit ces attributs : la largeur devient une classe ``u-larg-42`` (et ``u-gauche-42`` pour un
repère), définie dans ``static/aykan/utilitaires.css`` pour chaque pourcentage entier de 0 à 100.
"""

from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def pct(valeur):
    """Pourcentage entier, borné de 0 à 100 : ``{{ 42.6|pct }}`` → 43, ``{{ 130|pct }}`` → 100."""
    try:
        nombre = Decimal(str(valeur).replace(",", "."))
    except (InvalidOperation, ValueError):
        return 0
    if not nombre.is_finite():
        return 0
    return max(0, min(100, int(nombre.quantize(Decimal(1), rounding="ROUND_HALF_UP"))))
