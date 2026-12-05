"""Clients : plafond de crédit, remise, paiement différé, délai de paiement (F-08, RG-15, RG-18, RG-23)."""

import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class TypeClient(models.TextChoices):
    PARTICULIER = "PARTICULIER", "Particulier"
    SOCIETE = "SOCIETE", "Société"


class Client(models.Model):
    nom_raison = models.CharField("nom ou raison sociale", max_length=160)
    type = models.CharField("type", max_length=12, choices=TypeClient.choices)
    contact = models.CharField("contact", max_length=200, blank=True)
    adresse_livraison = models.CharField("adresse de livraison", max_length=200, blank=True)
    plafond_credit = models.PositiveBigIntegerField("plafond de crédit (FCFA)", default=0)
    remise = models.DecimalField("remise accordée (%)", max_digits=5, decimal_places=2, default=Decimal("0"))
    compte_valide = models.BooleanField("compte validé", default=False)
    paiement_differe_autorise = models.BooleanField("paiement différé autorisé", default=False)
    delai_paiement_jours = models.PositiveSmallIntegerField("délai de paiement (jours)", default=30)
    utilisateur = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="client",
        verbose_name="compte du portail",
    )
    cree_le = models.DateTimeField("créé le")
    consentement_le = models.DateTimeField(
        "consentement donné le",
        null=True,
        blank=True,
        help_text="Information et consentement à la création du compte (loi n° 2013-450, NF-11).",
    )

    class Meta:
        verbose_name = "client"
        verbose_name_plural = "clients"
        ordering = ["nom_raison"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(remise__gte=0) & models.Q(remise__lte=100), name="client_remise_entre_0_et_100"
            ),
        ]

    def __str__(self):
        return self.nom_raison

    @property
    def initiales(self):
        civilites = {"M", "Mme", "Mlle"}
        mots = [m for m in self.nom_raison.replace(".", " ").split() if m[:1].isupper() and m not in civilites]
        return "".join(m[0] for m in mots[:2]).upper() or self.nom_raison[:2].upper()


class Invitation(models.Model):
    """Lien personnel envoyé par un commercial pour créer un compte client (F-04, NF-02).

    Le lien est signé, limité dans le temps et utilisable une seule fois.
    """

    jeton = models.UUIDField("jeton", default=uuid.uuid4, unique=True, editable=False)
    destinataire = models.CharField("destinataire", max_length=160, blank=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="invitations", verbose_name="envoyée par"
    )
    cree_le = models.DateTimeField("créée le")
    expire_le = models.DateTimeField("expire le")
    utilisee_le = models.DateTimeField("utilisée le", null=True, blank=True)
    client = models.OneToOneField(
        Client, on_delete=models.PROTECT, null=True, blank=True, related_name="invitation", verbose_name="client créé"
    )

    class Meta:
        verbose_name = "invitation"
        verbose_name_plural = "invitations"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Invitation de {self.cree_par} du {self.cree_le:%d/%m/%Y}"
