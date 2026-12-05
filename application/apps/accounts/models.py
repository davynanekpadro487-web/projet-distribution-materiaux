"""Utilisateur d'AYKAN Gestion : identifiant, mot de passe haché, actif, téléphone (F-01, F-02).

Le rôle est porté par un groupe Django (Gérant, Administrateur, Commercial, Magasinier,
Chauffeur, Client). Un compte n'est jamais supprimé : il est désactivé (``is_active``).
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Utilisateur(AbstractUser):
    telephone = models.CharField("téléphone", max_length=32, blank=True)
    intitule = models.CharField(
        "intitulé affiché",
        max_length=60,
        blank=True,
        help_text="Par exemple « Administratrice ». Vide : le nom du rôle est affiché.",
    )
    doit_changer_mdp = models.BooleanField("doit changer son mot de passe", default=False)
    desactive_le = models.DateTimeField("désactivé le", null=True, blank=True)

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["username"]

    def __str__(self):
        return self.nom_affiche

    @property
    def nom_affiche(self):
        return self.get_full_name() or self.username

    @property
    def role(self):
        """Nom du rôle (groupe) de l'utilisateur, ou chaîne vide."""
        if not hasattr(self, "_role_cache"):
            groupe = self.groups.order_by("name").first() if self.pk else None
            self._role_cache = groupe.name if groupe else ""
        return self._role_cache

    @property
    def intitule_affiche(self):
        """Intitulé du poste (« Commerciale »), ou à défaut le nom du rôle."""
        return self.intitule or self.role

    @property
    def initiales(self):
        parties = [p for p in (self.first_name, self.last_name) if p]
        if not parties:
            return self.username[:2].upper()
        return "".join(p[0] for p in parties).upper()[:2]
