"""Horloge métier d'AYKAN Gestion.

Tout le code métier lit l'heure ici, jamais avec ``timezone.now()`` directement.

En démonstration, ``AYKAN_INSTANT_DEMO`` (par exemple ``2026-11-05T10:42``) fixe l'instant
de départ : au lancement du serveur, « maintenant » vaut cet instant, puis l'horloge avance
normalement, ce qui permet de jouer la journée en direct (11:05, 13:40…). Vide en production.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

_DEPART = timezone.now()


def instant_demo():
    """Instant de démonstration configuré (datetime conscient), ou ``None``."""
    brut = getattr(settings, "AYKAN_INSTANT_DEMO", "") or ""
    if not brut.strip():
        return None
    instant = datetime.fromisoformat(brut.strip())
    if timezone.is_naive(instant):
        instant = timezone.make_aware(instant, ZoneInfo(settings.TIME_ZONE))
    return instant


def maintenant():
    """Date et heure métier courantes (datetime conscient)."""
    instant = instant_demo()
    if instant is None:
        return timezone.now()
    return instant + (timezone.now() - _DEPART)


def aujourd_hui():
    """Date métier du jour, dans le fuseau Africa/Abidjan."""
    return timezone.localdate(maintenant())
