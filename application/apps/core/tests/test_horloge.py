"""Horloge métier : AYKAN_INSTANT_DEMO fixe « aujourd'hui » au jeudi 5 novembre 2026."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.core.horloge import aujourd_hui, maintenant


def test_instant_de_demonstration(instant_demo):
    depart = datetime(2026, 11, 5, 10, 42, tzinfo=ZoneInfo("Africa/Abidjan"))
    instant = maintenant()
    assert depart <= instant < depart + timedelta(hours=1)
    assert timezone.is_aware(instant)
    assert aujourd_hui() == date(2026, 11, 5)


def test_sans_instant_de_demonstration_l_horloge_est_reelle(settings):
    settings.AYKAN_INSTANT_DEMO = ""
    assert abs(maintenant() - timezone.now()) < timedelta(seconds=5)
    assert aujourd_hui() == timezone.localdate()
