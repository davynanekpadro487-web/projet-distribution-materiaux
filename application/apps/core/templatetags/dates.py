"""Dates relatives à la date métier : « Aujourd'hui 10:40 », « Hier 17:30 », « 29/09 »."""

from datetime import timedelta

from django import template
from django.utils import timezone

from apps.core.horloge import aujourd_hui

register = template.Library()


@register.filter
def connexion_relative(instant):
    if not instant:
        return "Jamais"
    local = timezone.localtime(instant)
    jour = aujourd_hui()
    if local.date() == jour:
        return f"Aujourd'hui {local:%H:%M}"
    if local.date() == jour - timedelta(days=1):
        return f"Hier {local:%H:%M}"
    if local.year == jour.year:
        return f"{local:%d/%m}"
    return f"{local:%d/%m/%Y}"


@register.filter
def date_courte(instant):
    """05/11 cette année, 05/11/2025 sinon."""
    if not instant:
        return ""
    jour = timezone.localtime(instant).date() if hasattr(instant, "hour") else instant
    return f"{jour:%d/%m}" if jour.year == aujourd_hui().year else f"{jour:%d/%m/%Y}"
