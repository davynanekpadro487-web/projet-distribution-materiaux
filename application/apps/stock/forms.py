from django import forms

from apps.catalog.models import MatierePremiere, Produit
from apps.core.forms import EntierLisibleField, FormulaireAykan

from .models import TypeCasse

MOTIFS_CASSE_PRODUCTION = ["Démoulage", "Séchage trop rapide", "Mauvais dosage", "Moule abîmé"]
JUSTIFICATIONS_INVENTAIRE = [
    "Casse non déclarée",
    "Sortie non enregistrée",
    "Production non enregistrée",
    "Erreur du comptage précédent",
    "Autre (préciser en commentaire)",
]


class ChoixProduit(forms.ModelChoiceField):
    def label_from_instance(self, produit):
        return f"{produit.code} · {produit.designation}"


class FormulaireProduction(FormulaireAykan):
    """Production du jour (F-14) : quantité produite et, parmi elle, les unités cassées (RG-05)."""

    produit = ChoixProduit(
        label="Produit", queryset=Produit.objects.filter(actif=True), empty_label="Choisir un produit"
    )
    produite = EntierLisibleField(label="Quantité produite", min_value=1)
    cassee = EntierLisibleField(label="Dont cassées", required=False, min_value=0)
    motif_casse = forms.CharField(
        label="Motif de la casse", max_length=200, required=False, help_text="Obligatoire s'il y a de la casse."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, prefix="production", **kwargs)
        self.fields["motif_casse"].widget.attrs["list"] = "motifs-production"

    def clean(self):
        d = super().clean()
        cassee = d.get("cassee") or 0
        if d.get("produite") is not None and cassee > d["produite"]:
            self.add_error("cassee", "Les unités cassées ne peuvent pas dépasser la quantité produite.")
        if cassee and not (d.get("motif_casse") or "").strip():
            self.add_error("motif_casse", "Indiquez le motif de la casse (RG-06).")
        return d


class FormulaireCasse(FormulaireAykan):
    """Casse hors production (F-15) : stockage ou chargement, sortie de stock (RG-06)."""

    type = forms.ChoiceField(
        label="Où la casse a-t-elle eu lieu ?",
        widget=forms.RadioSelect,
        choices=[(TypeCasse.STOCKAGE, "Stockage"), (TypeCasse.CHARGEMENT, "Chargement")],
    )
    produit = ChoixProduit(label="Produit", queryset=Produit.objects.all(), empty_label="Choisir un produit")
    quantite = EntierLisibleField(label="Quantité", min_value=1)
    motif = forms.CharField(
        label="Motif", max_length=150, widget=forms.TextInput(attrs={"placeholder": "Ex. palette renversée"})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, prefix="casse", **kwargs)


class FormulaireInventaire(FormulaireAykan):
    """Comptage d'un produit (F-18) : justification obligatoire en cas d'écart (RG-08)."""

    qte_comptee = EntierLisibleField(label="Quantité comptée", min_value=0)
    justification = forms.ChoiceField(
        label="Justification",
        required=False,
        choices=[("", "Choisir, s'il y a un écart")] + [(j, j) for j in JUSTIFICATIONS_INVENTAIRE],
    )
    commentaire = forms.CharField(label="Commentaire", max_length=200, required=False)

    def __init__(self, *args, theorique=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.theorique = theorique
        self.fields["qte_comptee"].widget.attrs["class"] += " ak-num"

    def clean(self):
        d = super().clean()
        if d.get("qte_comptee") is not None and self.theorique is not None:
            if d["qte_comptee"] != self.theorique and not d.get("justification"):
                self.add_error("justification", "Un écart doit être justifié avant validation (RG-08).")
            if d.get("justification", "").startswith("Autre") and not d.get("commentaire", "").strip():
                self.add_error("commentaire", "Précisez la justification.")
        return d


class FormulaireMouvementMatiere(FormulaireAykan):
    """Entrée ou consommation d'une matière première (F-20)."""

    matiere = forms.ModelChoiceField(
        label="Matière", queryset=MatierePremiere.objects.order_by("designation"), empty_label="Choisir une matière"
    )
    sens = forms.ChoiceField(
        label="Mouvement",
        widget=forms.RadioSelect,
        choices=[("ENTREE", "Entrée (livraison fournisseur)"), ("SORTIE", "Consommation")],
    )
    quantite = forms.DecimalField(label="Quantité", min_value=0, max_digits=12, decimal_places=2)
    motif = forms.CharField(
        label="Motif",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ex. bon de livraison n° 214, production BR-20"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, prefix="matiere", **kwargs)
