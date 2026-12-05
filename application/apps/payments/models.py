"""Encaissements, factures et créances (F-42 à F-46, RG-16, RG-17, RG-23)."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.choix import CanalPaiement
from apps.core.horloge import aujourd_hui
from apps.core.models import ModeleInalterable


class StatutFacture(models.TextChoices):
    PAYEE = "PAYEE", "Payée"
    PARTIELLE = "PARTIELLE", "Partiellement payée"
    IMPAYEE = "IMPAYEE", "Impayée"


class Facture(ModeleInalterable):
    """Facture numérotée sans trou (RG-23). Seul son statut évolue ; elle ne se supprime pas."""

    champs_modifiables = ("statut",)

    numero = models.CharField("numéro", max_length=16, unique=True)
    montant = models.PositiveBigIntegerField("montant (FCFA)")
    statut = models.CharField("statut", max_length=12, choices=StatutFacture.choices, default=StatutFacture.IMPAYEE)
    date = models.DateField("émise le")
    echeance = models.DateField("échéance", null=True, blank=True)
    commande = models.OneToOneField(
        "orders.Commande",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="facture",
        verbose_name="commande",
    )
    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="factures", verbose_name="client"
    )

    class Meta:
        verbose_name = "facture"
        verbose_name_plural = "factures"
        ordering = ["-numero"]
        constraints = [models.CheckConstraint(condition=Q(montant__gt=0), name="facture_montant_positif")]

    def __str__(self):
        return self.numero


class Creance(models.Model):
    """Solde impayé d'une facture, suivi jusqu'à son échéance (RG-17)."""

    facture = models.ForeignKey(Facture, on_delete=models.PROTECT, related_name="creances", verbose_name="facture")
    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="creances", verbose_name="client"
    )
    montant_du = models.PositiveBigIntegerField("reste dû (FCFA)")
    echeance = models.DateField("échéance", db_index=True)
    note_suivi = models.CharField("suivi des relances", max_length=200, blank=True)

    class Meta:
        verbose_name = "créance"
        verbose_name_plural = "créances"
        ordering = ["echeance"]
        indexes = [models.Index(fields=["client"])]

    def __str__(self):
        return f"Créance {self.facture.numero}"

    @property
    def retard(self):
        """Jours de retard à la date métier du jour (0 si l'échéance n'est pas passée)."""
        return max(0, (aujourd_hui() - self.echeance).days)


class Encaissement(ModeleInalterable):
    """Argent reçu : à la livraison par un chauffeur, ou paiement différé d'une société.

    Le montant déclaré est figé ; seule la confirmation par le commercial évolue (RG-07, RG-16).
    """

    champs_modifiables = ("confirme", "confirme_par", "confirme_le", "montant_remis", "ecart_resolu")

    uuid_client = models.UUIDField("identifiant de saisie", default=uuid.uuid4, unique=True, editable=False)
    montant = models.PositiveBigIntegerField("montant déclaré (FCFA)")
    canal = models.CharField("canal", max_length=16, choices=CanalPaiement.choices, blank=True)
    reference = models.CharField("référence de transaction", max_length=60, blank=True)
    date = models.DateTimeField("date")
    livraison = models.ForeignKey(
        "deliveries.Livraison",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaissements",
        verbose_name="livraison",
    )
    facture = models.ForeignKey(
        Facture, on_delete=models.PROTECT, null=True, blank=True, related_name="encaissements", verbose_name="facture"
    )
    chauffeur = models.ForeignKey(
        "deliveries.Chauffeur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaissements",
        verbose_name="chauffeur",
    )
    confirme = models.BooleanField("confirmé", default=False)
    confirme_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaissements_confirmes",
        verbose_name="confirmé par",
    )
    confirme_le = models.DateTimeField("confirmé le", null=True, blank=True)
    montant_remis = models.PositiveBigIntegerField("montant remis au bureau (FCFA)", null=True, blank=True)
    ecart_resolu = models.BooleanField("écart résolu", default=False)

    class Meta:
        verbose_name = "encaissement"
        verbose_name_plural = "encaissements"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(montant__gt=0), name="encaissement_montant_positif"),
            models.CheckConstraint(
                condition=Q(livraison__isnull=False) | Q(facture__isnull=False),
                name="encaissement_rattache_livraison_ou_facture",
            ),
        ]

    def __str__(self):
        return f"Encaissement {self.montant} FCFA du {self.date:%d/%m/%Y}"

    @property
    def ecart(self):
        """Écart entre le montant déclaré et le montant remis (RG-16), ou ``None`` avant confirmation."""
        if self.montant_remis is None:
            return None
        return self.montant - self.montant_remis


class CanalRelance(models.TextChoices):
    WHATSAPP = "WHATSAPP", "WhatsApp"
    APPEL = "APPEL", "Appel"
    SMS = "SMS", "SMS"
    VISITE = "VISITE", "Visite"


class Relance(models.Model):
    """Relance d'une créance échue, avec son résultat (F-46)."""

    creance = models.ForeignKey(Creance, on_delete=models.PROTECT, related_name="relances", verbose_name="créance")
    date = models.DateTimeField("date")
    canal = models.CharField("canal", max_length=12, choices=CanalRelance.choices)
    note = models.CharField("résultat", max_length=200, blank=True)
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="relances", verbose_name="auteur"
    )

    class Meta:
        verbose_name = "relance"
        verbose_name_plural = "relances"
        ordering = ["-date"]

    def __str__(self):
        return f"Relance {self.get_canal_display()} du {self.date:%d/%m/%Y}"
