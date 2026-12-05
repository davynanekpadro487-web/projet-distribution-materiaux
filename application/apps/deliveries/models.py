"""Camions, chauffeurs, livraisons par ligne (F-11, F-36 à F-41). Idempotence par ``uuid_client`` (NF-06)."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Camion(models.Model):
    immatriculation = models.CharField("immatriculation", max_length=16, unique=True)
    capacite = models.PositiveSmallIntegerField("capacité (palettes)", default=12)
    disponible = models.BooleanField("disponible", default=True)
    indisponible_jusqu_au = models.DateTimeField("indisponible jusqu'au", null=True, blank=True)
    motif_indisponibilite = models.CharField("motif d'indisponibilité", max_length=120, blank=True)

    class Meta:
        verbose_name = "camion"
        verbose_name_plural = "camions"
        ordering = ["immatriculation"]
        constraints = [models.CheckConstraint(condition=Q(capacite__gt=0), name="camion_capacite_positive")]

    def __str__(self):
        return self.immatriculation


class Chauffeur(models.Model):
    nom = models.CharField("nom", max_length=120)
    contact = models.CharField("contact", max_length=60, blank=True)
    utilisateur = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="chauffeur",
        verbose_name="compte",
    )
    camion = models.ForeignKey(
        Camion, on_delete=models.SET_NULL, null=True, blank=True, related_name="chauffeurs", verbose_name="camion"
    )

    class Meta:
        verbose_name = "chauffeur"
        verbose_name_plural = "chauffeurs"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class StatutLivraison(models.TextChoices):
    PLANIFIEE = "PLANIFIEE", "Planifiée"
    EN_COURS = "EN_COURS", "En cours"
    LIVREE = "LIVREE", "Livrée"
    LIVREE_PARTIELLEMENT = "LIVREE_PARTIELLEMENT", "Livrée partiellement"
    REFUSEE = "REFUSEE", "Refusée"


# Livraison confirmée par le chauffeur (ou remise au dépôt) : livrée, en partie ou refusée.
TERMINEES = (StatutLivraison.LIVREE, StatutLivraison.LIVREE_PARTIELLEMENT, StatutLivraison.REFUSEE)


class Livraison(models.Model):
    uuid_client = models.UUIDField("identifiant de saisie", default=uuid.uuid4, unique=True, editable=False)
    date = models.DateField("date prévue")
    heure_prevue = models.TimeField("heure prévue", null=True, blank=True)
    statut = models.CharField(
        "statut", max_length=24, choices=StatutLivraison.choices, default=StatutLivraison.PLANIFIEE, db_index=True
    )
    commande = models.ForeignKey(
        "orders.Commande", on_delete=models.PROTECT, related_name="livraisons", verbose_name="commande"
    )
    # Sans camion ni chauffeur : retrait au dépôt, remis au client par le magasinier (audit N2, Q70).
    camion = models.ForeignKey(
        Camion, on_delete=models.PROTECT, related_name="livraisons", verbose_name="camion", null=True, blank=True
    )
    chauffeur = models.ForeignKey(
        Chauffeur, on_delete=models.PROTECT, related_name="livraisons", verbose_name="chauffeur", null=True, blank=True
    )
    chargee_le = models.DateTimeField("chargée le", null=True, blank=True)
    confirmee_le = models.DateTimeField("livrée le", null=True, blank=True)
    nom_receptionnaire = models.CharField("nom du réceptionnaire", max_length=120, blank=True)
    incident = models.CharField("dernier incident signalé", max_length=200, blank=True)
    incident_le = models.DateTimeField("incident signalé le", null=True, blank=True)
    signature = models.ImageField("signature", upload_to="livraisons/signatures/", blank=True)
    preuve = models.ImageField("photo de preuve", upload_to="livraisons/preuves/", blank=True)
    # Commande livrée en plusieurs tours (Q41) : vrai pour un tour confirmé qui ne solde pas la commande.
    # La facture et le paiement à la livraison suivent le dernier tour (RG-23).
    tour_intermediaire = models.BooleanField("tour intermédiaire", default=False)

    class Meta:
        verbose_name = "livraison"
        verbose_name_plural = "livraisons"
        ordering = ["date", "heure_prevue", "id"]

    def __str__(self):
        return f"Livraison {self.commande.numero} du {self.date:%d/%m/%Y}"

    @property
    def remise_au_depot(self):
        """Retrait au dépôt : la commande est remise au client sans camion (audit N2, Q70)."""
        return self.camion_id is None


class LigneLivraison(models.Model):
    livraison = models.ForeignKey(Livraison, on_delete=models.CASCADE, related_name="lignes", verbose_name="livraison")
    ligne_commande = models.ForeignKey(
        "orders.LigneCommande",
        on_delete=models.PROTECT,
        related_name="lignes_livraison",
        verbose_name="ligne de commande",
    )
    qte_chargee = models.PositiveIntegerField("quantité chargée")
    qte_livree = models.PositiveIntegerField("quantité livrée", null=True, blank=True)
    motif_ecart = models.CharField("motif de l'écart", max_length=200, blank=True)

    class Meta:
        verbose_name = "ligne de livraison"
        verbose_name_plural = "lignes de livraison"
        constraints = [
            models.CheckConstraint(
                condition=Q(qte_livree__isnull=True) | Q(qte_livree__lte=F("qte_chargee")),
                name="livraison_pas_plus_que_charge",
            ),
        ]

    def __str__(self):
        return f"{self.livraison} · {self.ligne_commande.produit.code}"

    @property
    def ecart(self):
        """Quantité chargée non livrée (casse transport, refus, retour)."""
        if self.qte_livree is None:
            return None
        return self.qte_chargee - self.qte_livree
