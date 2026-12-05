"""Catalogue : produits, prix par palier, matières premières, fournisseurs (F-07, F-09, F-10, F-12)."""

from decimal import Decimal

from django.db import models


class Categorie(models.TextChoices):
    BRIQUE = "BRIQUE", "Brique"
    PAVE = "PAVE", "Pavé"


class Unite(models.TextChoices):
    PIECE = "PIECE", "pièce"
    M2 = "M2", "m²"


class Produit(models.Model):
    """Un produit vendu. Le stock se compte en pièces ou en m², jamais en palettes (RG-02)."""

    code = models.CharField("code", max_length=16, unique=True)
    designation = models.CharField("désignation", max_length=120)
    categorie = models.CharField("catégorie", max_length=8, choices=Categorie.choices)
    dimensions = models.CharField("dimensions", max_length=60, blank=True)
    unite = models.CharField("unité de vente", max_length=8, choices=Unite.choices)
    qte_par_palette = models.PositiveIntegerField("quantité par palette")
    prix = models.PositiveBigIntegerField("prix catalogue (FCFA)")
    seuil_min = models.PositiveIntegerField("seuil de stock minimal")
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "produit"
        verbose_name_plural = "produits"
        ordering = ["code"]
        constraints = [
            models.CheckConstraint(condition=models.Q(qte_par_palette__gt=0), name="produit_palette_positive"),
            models.CheckConstraint(condition=models.Q(prix__gt=0), name="produit_prix_positif"),
        ]

    def __str__(self):
        return f"{self.code} · {self.designation}"


class PrixPalier(models.Model):
    """Prix dégressif à partir d'une quantité (F-09, RG-21)."""

    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name="paliers", verbose_name="produit")
    qte_min = models.PositiveIntegerField("à partir de (quantité)")
    prix = models.PositiveBigIntegerField("prix (FCFA)")

    class Meta:
        verbose_name = "prix par palier"
        verbose_name_plural = "prix par palier"
        ordering = ["produit", "qte_min"]
        constraints = [
            models.UniqueConstraint(fields=["produit", "qte_min"], name="palier_unique_par_quantite"),
            models.CheckConstraint(condition=models.Q(qte_min__gt=0), name="palier_quantite_positive"),
            models.CheckConstraint(condition=models.Q(prix__gt=0), name="palier_prix_positif"),
        ]

    def __str__(self):
        return f"{self.produit.code} : {self.prix} FCFA dès {self.qte_min}"


class Fournisseur(models.Model):
    nom = models.CharField("nom", max_length=120)
    contact = models.CharField("contact", max_length=120, blank=True)
    adresse = models.CharField("adresse", max_length=200, blank=True)

    class Meta:
        verbose_name = "fournisseur"
        verbose_name_plural = "fournisseurs"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class MatierePremiere(models.Model):
    """Ciment, sable, gravier… (F-10, F-20, RG-19)."""

    designation = models.CharField("désignation", max_length=120)
    unite = models.CharField("unité", max_length=20)
    seuil_min = models.DecimalField("seuil minimal", max_digits=12, decimal_places=2, default=Decimal("0"))
    stock = models.DecimalField("stock", max_digits=12, decimal_places=2, default=Decimal("0"))
    fournisseurs = models.ManyToManyField(Fournisseur, related_name="matieres", blank=True, verbose_name="fournisseurs")

    class Meta:
        verbose_name = "matière première"
        verbose_name_plural = "matières premières"
        ordering = ["designation"]
        constraints = [
            models.CheckConstraint(condition=models.Q(stock__gte=0), name="matiere_stock_positif"),
        ]

    def __str__(self):
        return self.designation
