"""Énumérations partagées entre plusieurs applications."""

from django.db import models


class CanalPaiement(models.TextChoices):
    ESPECES = "ESPECES", "Espèces"
    WAVE = "WAVE", "Wave"
    ORANGE_MONEY = "ORANGE_MONEY", "Orange Money"
