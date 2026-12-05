from django import forms

from apps.core.forms import EntierLisibleField, FormulaireAykan

from .models import Categorie, MatierePremiere, Unite


class FormulaireProduit(FormulaireAykan):
    """Fiche d'un produit (F-07). Le code se choisit à la création, puis ne change plus."""

    code = forms.RegexField(
        label="Code",
        max_length=16,
        regex=r"^[A-Za-z0-9\-]+$",
        required=False,
        help_text="Court et unique, par exemple BR-15. Il ne changera plus.",
        error_messages={"invalid": "Lettres, chiffres et tiret uniquement."},
    )
    designation = forms.CharField(label="Désignation", max_length=120)
    categorie = forms.ChoiceField(label="Catégorie", choices=Categorie.choices)
    dimensions = forms.CharField(label="Dimensions", max_length=60, required=False)
    unite = forms.ChoiceField(label="Unité de stock et de vente", choices=Unite.choices)
    qte_par_palette = EntierLisibleField(label="Quantité par palette", min_value=1)
    prix = EntierLisibleField(label="Prix catalogue", min_value=1)
    seuil_min = EntierLisibleField(
        label="Seuil minimal", help_text="Alerte quand le disponible passe en dessous (RG-19)."
    )

    def __init__(self, *args, creation=False, unite_verrouillee=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.creation = creation
        if creation:
            self.fields["code"].required = True
            self.fields["code"].widget.attrs["class"] += " ak-code"
        else:
            del self.fields["code"]
        if unite_verrouillee:
            self.fields["unite"].disabled = True
            self.fields["unite"].help_text = "Verrouillée : des mouvements existent déjà (RG-02)."
            self.fields["unite"].widget.attrs["aria-describedby"] = f"{self['unite'].auto_id}-aide"


class FormulairePalier(FormulaireAykan):
    qte_min = EntierLisibleField(label="À partir de", required=False, min_value=2)
    prix = EntierLisibleField(label="Prix", required=False, min_value=1)

    def clean(self):
        donnees = super().clean()
        if self.cleaned_data.get("DELETE"):
            return donnees
        q, p = donnees.get("qte_min"), donnees.get("prix")
        if (q is None) != (p is None):
            raise forms.ValidationError("Renseignez la quantité et le prix du palier, ou laissez la ligne vide.")
        return donnees


PaliersFormSet = forms.formset_factory(FormulairePalier, extra=1, can_delete=True, max_num=6)


def paliers_saisis(formset):
    """Couples (quantité, prix) saisis, hors lignes vides ou retirées."""
    resultat = []
    for form in formset.forms:
        d = form.cleaned_data
        if not d or d.get("DELETE") or d.get("qte_min") is None:
            continue
        resultat.append((d["qte_min"], d["prix"]))
    return resultat


class FormulaireMatiere(FormulaireAykan):
    """Matière première (F-10) : ciment, sable, gravier…"""

    designation = forms.CharField(label="Désignation", max_length=120)
    unite = forms.CharField(label="Unité", max_length=20, help_text="Par exemple sac de 50 kg, tonne, m³.")
    seuil_min = forms.DecimalField(
        label="Seuil minimal",
        min_value=0,
        max_digits=12,
        decimal_places=2,
        help_text="Alerte quand le stock passe en dessous (RG-19).",
    )


class FormulaireFournisseur(FormulaireAykan):
    """Fournisseur de matières premières (F-12)."""

    nom = forms.CharField(label="Nom", max_length=120)
    contact = forms.CharField(
        label="Contact", max_length=120, required=False, help_text="Nom et téléphone de l'interlocuteur."
    )
    adresse = forms.CharField(label="Adresse", max_length=200, required=False)
    matieres = forms.ModelMultipleChoiceField(
        label="Matières livrées",
        required=False,
        widget=forms.CheckboxSelectMultiple,
        queryset=MatierePremiere.objects.order_by("designation"),
    )
