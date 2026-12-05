"""Commandes et devis (F-21 à F-28). Prix tracé ligne par ligne : catalogue → palier → remise (RG-21)."""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.choix import CanalPaiement


class StatutCommande(models.TextChoices):
    EN_ATTENTE = "EN_ATTENTE", "En attente"
    VALIDEE = "VALIDEE", "Validée"
    EN_PREPARATION = "EN_PREPARATION", "En préparation"
    EN_LIVRAISON = "EN_LIVRAISON", "En livraison"
    LIVREE = "LIVREE", "Livrée"
    LIVREE_PARTIELLEMENT = "LIVREE_PARTIELLEMENT", "Livrée partiellement"
    CLOTUREE = "CLOTUREE", "Clôturée"
    ANNULEE = "ANNULEE", "Annulée"


# Statuts dont les lignes réservent du stock (RG-01, RG-03) : validée, pas encore sortie.
STATUTS_RESERVANT = (StatutCommande.VALIDEE, StatutCommande.EN_PREPARATION)
STATUTS_EN_COURS = (
    StatutCommande.EN_ATTENTE,
    StatutCommande.VALIDEE,
    StatutCommande.EN_PREPARATION,
    StatutCommande.EN_LIVRAISON,
)


class ModeReception(models.TextChoices):
    LIVRAISON = "LIVRAISON", "Livraison"
    RETRAIT = "RETRAIT", "Retrait au dépôt"


class ModeReglement(models.TextChoices):
    A_LA_LIVRAISON = "A_LA_LIVRAISON", "À la livraison"
    DIFFERE = "DIFFERE", "Différé"


class CanalCommande(models.TextChoices):
    BUREAU = "BUREAU", "Bureau"
    PORTAIL = "PORTAIL", "Portail"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    EMAIL = "EMAIL", "Email"


class Commande(models.Model):
    numero = models.CharField("numéro", max_length=16, unique=True)
    date = models.DateTimeField("reçue le")
    statut = models.CharField(
        "statut", max_length=24, choices=StatutCommande.choices, default=StatutCommande.EN_ATTENTE, db_index=True
    )
    canal = models.CharField("canal", max_length=12, choices=CanalCommande.choices)
    mode_reception = models.CharField(
        "mode de réception", max_length=12, choices=ModeReception.choices, default=ModeReception.LIVRAISON
    )
    mode_reglement = models.CharField("mode de règlement", max_length=16, choices=ModeReglement.choices)
    canal_paiement_prevu = models.CharField(
        "moyen de paiement prévu", max_length=16, choices=CanalPaiement.choices, blank=True
    )
    total = models.PositiveBigIntegerField("total (FCFA)", default=0)
    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="commandes", verbose_name="client"
    )
    adresse_livraison = models.CharField("adresse de livraison", max_length=200, blank=True)
    date_souhaitee = models.DateField("date souhaitée", null=True, blank=True)
    precision_souhaitee = models.CharField("précision sur la date", max_length=60, blank=True)
    validee_le = models.DateTimeField("validée le", null=True, blank=True)
    validee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="commandes_validees",
        verbose_name="validée par",
    )
    motif_refus = models.CharField("motif du refus ou de l'annulation", max_length=200, blank=True)
    saisie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="commandes_saisies",
        verbose_name="saisie par",
    )
    accord_demande_le = models.DateTimeField("accord de crédit demandé le", null=True, blank=True)
    accord_credit_accorde = models.BooleanField("accord de crédit donné", null=True, blank=True)
    motif_accord = models.CharField("motif de la décision du gérant", max_length=200, blank=True)
    accord_credit_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="accords_credit",
        verbose_name="décision de crédit par",
    )
    accord_credit_le = models.DateTimeField("décision de crédit le", null=True, blank=True)

    class Meta:
        verbose_name = "commande"
        verbose_name_plural = "commandes"
        ordering = ["-date"]

    def __str__(self):
        return self.numero


class LigneCommande(models.Model):
    """Une ligne et le détail de son prix (RG-21) : catalogue, palier, remise, prix appliqué."""

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="lignes", verbose_name="commande")
    produit = models.ForeignKey(
        "catalog.Produit", on_delete=models.PROTECT, related_name="lignes_commande", verbose_name="produit"
    )
    quantite = models.PositiveIntegerField("quantité")
    prix_unitaire = models.PositiveBigIntegerField("prix catalogue (FCFA)")
    prix_palier = models.PositiveBigIntegerField("prix après palier (FCFA)")
    remise = models.DecimalField("remise (%)", max_digits=5, decimal_places=2, default=Decimal("0"))
    prix_applique = models.PositiveBigIntegerField("prix appliqué (FCFA)")

    class Meta:
        verbose_name = "ligne de commande"
        verbose_name_plural = "lignes de commande"
        constraints = [
            models.CheckConstraint(condition=models.Q(quantite__gt=0), name="ligne_commande_quantite_positive"),
        ]

    def __str__(self):
        return f"{self.commande.numero} · {self.quantite} {self.produit.code}"

    @property
    def montant(self):
        return self.quantite * self.prix_applique


class StatutDevis(models.TextChoices):
    ENVOYE = "ENVOYE", "Envoyé"
    EXPIRE = "EXPIRE", "Expiré"
    TRANSFORME = "TRANSFORME", "Transformé en commande"
    REFUSE = "REFUSE", "Refusé"


class Devis(models.Model):
    numero = models.CharField("numéro", max_length=16, unique=True)
    date = models.DateField("émis le")
    date_validite = models.DateField("valable jusqu'au")
    statut = models.CharField("statut", max_length=12, choices=StatutDevis.choices, default=StatutDevis.ENVOYE)
    total = models.PositiveBigIntegerField("total (FCFA)", default=0)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="devis", verbose_name="client")
    commande = models.OneToOneField(
        Commande,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="devis_origine",
        verbose_name="commande issue du devis",
    )

    class Meta:
        verbose_name = "devis"
        verbose_name_plural = "devis"
        ordering = ["-date", "-numero"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(date_validite__gte=models.F("date")), name="devis_validite_apres_emission"
            ),
        ]

    def __str__(self):
        return self.numero

    @property
    def statut_du_jour(self):
        """Statut à afficher : envoyé mais périmé se lit « Expiré », même avant la tâche de la nuit (RG-20)."""
        from apps.core.horloge import aujourd_hui

        if self.statut == StatutDevis.ENVOYE and self.date_validite < aujourd_hui():
            return StatutDevis.EXPIRE
        return self.statut

    def get_statut_du_jour_display(self):
        return StatutDevis(self.statut_du_jour).label


class LigneDevis(models.Model):
    devis = models.ForeignKey(Devis, on_delete=models.CASCADE, related_name="lignes", verbose_name="devis")
    produit = models.ForeignKey(
        "catalog.Produit", on_delete=models.PROTECT, related_name="lignes_devis", verbose_name="produit"
    )
    quantite = models.PositiveIntegerField("quantité")
    prix_unitaire = models.PositiveBigIntegerField("prix catalogue (FCFA)")
    prix_palier = models.PositiveBigIntegerField("prix après palier (FCFA)")
    remise = models.DecimalField("remise (%)", max_digits=5, decimal_places=2, default=Decimal("0"))
    prix = models.PositiveBigIntegerField("prix appliqué (FCFA)")

    class Meta:
        verbose_name = "ligne de devis"
        verbose_name_plural = "lignes de devis"
        constraints = [
            models.CheckConstraint(condition=models.Q(quantite__gt=0), name="ligne_devis_quantite_positive"),
        ]

    def __str__(self):
        return f"{self.devis.numero} · {self.quantite} {self.produit.code}"

    @property
    def montant(self):
        return self.quantite * self.prix
