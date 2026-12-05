"""Stock : mouvements signés, casse, inventaire (F-14 à F-19).

Le stock physique est la somme des mouvements ; le disponible est calculé (RG-01), jamais stocké.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import ModeleInalterable


class TypeMouvement(models.TextChoices):
    PRODUCTION = "PRODUCTION", "Production"
    SORTIE = "SORTIE", "Sortie"
    RETOUR = "RETOUR", "Retour"
    AJUSTEMENT = "AJUSTEMENT", "Ajustement"


class MouvementStock(ModeleInalterable):
    """Entrée (+) ou sortie (−) de stock. Ne se supprime ni ne se modifie (RG-07)."""

    type = models.CharField("type", max_length=12, choices=TypeMouvement.choices)
    quantite = models.IntegerField("quantité (signée)")
    date = models.DateTimeField("date")
    motif = models.CharField("motif", max_length=200, blank=True)
    produit = models.ForeignKey(
        "catalog.Produit", on_delete=models.PROTECT, related_name="mouvements", verbose_name="produit"
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mouvements_stock", verbose_name="auteur"
    )
    commande = models.ForeignKey(
        "orders.Commande",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mouvements_stock",
        verbose_name="commande",
    )

    class Meta:
        verbose_name = "mouvement de stock"
        verbose_name_plural = "mouvements de stock"
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["produit", "date"])]
        constraints = [
            models.CheckConstraint(condition=~Q(quantite=0), name="mouvement_quantite_non_nulle"),
            models.CheckConstraint(
                condition=~Q(type="PRODUCTION") | Q(quantite__gt=0), name="mouvement_production_positive"
            ),
            models.CheckConstraint(condition=~Q(type="RETOUR") | Q(quantite__gt=0), name="mouvement_retour_positif"),
            models.CheckConstraint(condition=~Q(type="SORTIE") | Q(quantite__lt=0), name="mouvement_sortie_negative"),
            models.CheckConstraint(
                condition=~Q(type="AJUSTEMENT") | ~Q(motif=""), name="mouvement_ajustement_justifie"
            ),
        ]

    def __str__(self):
        return f"{self.get_type_display()} {self.quantite:+d} {self.produit.code} le {self.date:%d/%m/%Y}"


class TypeCasse(models.TextChoices):
    PRODUCTION = "PRODUCTION", "Production"
    STOCKAGE = "STOCKAGE", "Stockage"
    CHARGEMENT = "CHARGEMENT", "Chargement"
    TRANSPORT = "TRANSPORT", "Transport"


class Casse(ModeleInalterable):
    """Casse déclarée avec quantité, motif et auteur (F-15, RG-05, RG-06).

    Production : unités jamais entrées en stock, aucun mouvement. Stockage et chargement :
    une sortie de stock (``mouvement``). Transport : écart de livraison, aucun mouvement.
    Ni supprimée ni modifiée : elle explique un mouvement de stock (RG-07, audit B3).
    """

    type = models.CharField("type", max_length=12, choices=TypeCasse.choices)
    quantite = models.PositiveIntegerField("quantité")
    motif = models.CharField("motif", max_length=200)
    date = models.DateTimeField("date")
    produit = models.ForeignKey(
        "catalog.Produit", on_delete=models.PROTECT, related_name="casses", verbose_name="produit"
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="casses_declarees", verbose_name="auteur"
    )
    livraison = models.ForeignKey(
        "deliveries.Livraison",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="casses",
        verbose_name="livraison",
    )
    mouvement = models.OneToOneField(
        MouvementStock,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="casse",
        verbose_name="sortie de stock associée",
    )

    class Meta:
        verbose_name = "casse"
        verbose_name_plural = "casses"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(quantite__gt=0), name="casse_quantite_positive"),
            models.CheckConstraint(condition=~Q(motif=""), name="casse_motif_obligatoire"),
        ]

    def __str__(self):
        return f"Casse {self.get_type_display().lower()} {self.quantite} {self.produit.code}"


class Inventaire(ModeleInalterable):
    """Comptage d'un produit : écart calculé, justification obligatoire s'il y a un écart (F-18, RG-08).

    Le comptage en cours se complète jusqu'à sa validation ; validé, il est figé, car il a créé l'ajustement
    du stock. Il ne se supprime jamais (RG-07, audit B3).
    """

    date = models.DateTimeField("date")
    qte_comptee = models.PositiveIntegerField("quantité comptée")
    qte_theorique = models.PositiveIntegerField("quantité théorique")
    ecart = models.IntegerField("écart")
    justification = models.CharField("justification", max_length=200, blank=True)
    commentaire = models.CharField("commentaire", max_length=200, blank=True)
    produit = models.ForeignKey(
        "catalog.Produit", on_delete=models.PROTECT, related_name="inventaires", verbose_name="produit"
    )
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="inventaires", verbose_name="compté par"
    )
    valide = models.BooleanField("validé", default=False)
    valide_le = models.DateTimeField("validé le", null=True, blank=True)

    class Meta:
        verbose_name = "inventaire"
        verbose_name_plural = "inventaires"
        ordering = ["-date", "produit"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ecart=models.F("qte_comptee") - models.F("qte_theorique")), name="inventaire_ecart_calcule"
            ),
            models.CheckConstraint(condition=Q(ecart=0) | ~Q(justification=""), name="inventaire_ecart_justifie"),
        ]

    def _verifier_champs_figes(self):
        if type(self).objects.filter(pk=self.pk, valide=True).exists():
            super()._verifier_champs_figes()

    def __str__(self):
        return f"Inventaire {self.produit.code} du {self.date:%d/%m/%Y}"

    @property
    def ecart_pourcent(self):
        if not self.qte_theorique:
            return None
        return round(self.ecart * 100 / self.qte_theorique, 1)
