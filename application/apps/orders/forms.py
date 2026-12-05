from django import forms

from apps.catalog.models import Produit
from apps.clients.models import Client
from apps.core.choix import CanalPaiement
from apps.core.forms import EntierLisibleField, FormulaireAykan

from .models import CanalCommande, ModeReception, ModeReglement


class ChoixClient(forms.ModelChoiceField):
    def label_from_instance(self, client):
        return client.nom_raison + ("" if client.compte_valide else " (compte à valider)")


class ChoixProduit(forms.ModelChoiceField):
    def label_from_instance(self, produit):
        return f"{produit.code} · {produit.designation}"


class FormulaireCommande(FormulaireAykan):
    """Saisie d'une commande reçue au bureau, par WhatsApp ou par email (F-22)."""

    client = ChoixClient(
        label="Client", queryset=Client.objects.order_by("nom_raison"), empty_label="Choisir un client"
    )
    canal = forms.ChoiceField(label="Reçue par", choices=[c for c in CanalCommande.choices if c[0] != "PORTAIL"])
    mode_reception = forms.ChoiceField(label="Réception", choices=ModeReception.choices, widget=forms.RadioSelect)
    adresse_livraison = forms.CharField(
        label="Adresse de livraison", max_length=200, required=False, help_text="Vide : l'adresse de la fiche client."
    )
    date_souhaitee = forms.DateField(
        label="Date souhaitée", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    precision_souhaitee = forms.CharField(
        label="Précision",
        max_length=60,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "matin, après 14 h…"}),
    )
    mode_reglement = forms.ChoiceField(
        label="Paiement",
        choices=ModeReglement.choices,
        widget=forms.RadioSelect,
        help_text="Le différé est réservé aux sociétés autorisées (RG-15).",
    )
    canal_paiement_prevu = forms.ChoiceField(
        label="Moyen prévu à la livraison", required=False, choices=[("", "Non précisé")] + list(CanalPaiement.choices)
    )

    def __init__(self, *args, modification=False, **kwargs):
        super().__init__(*args, **kwargs)
        if modification:
            self.fields["client"].disabled = True
            self.fields["canal"].choices = CanalCommande.choices
            self.fields["canal"].disabled = True


class FormulaireLigne(FormulaireAykan):
    produit = ChoixProduit(
        label="Produit",
        queryset=Produit.objects.filter(actif=True).order_by("code"),
        required=False,
        empty_label="Choisir un produit",
    )
    quantite = EntierLisibleField(label="Quantité", required=False, min_value=1)

    def clean(self):
        d = super().clean()
        if (d.get("produit") is None) != (d.get("quantite") is None):
            raise forms.ValidationError("Choisissez le produit et la quantité, ou laissez la ligne vide.")
        return d


LignesFormSet = forms.formset_factory(FormulaireLigne, extra=0, min_num=1, max_num=12)


def lignes_saisies(formset):
    return [
        (f.cleaned_data["produit"], f.cleaned_data["quantite"])
        for f in formset.forms
        if f.cleaned_data and f.cleaned_data.get("produit") is not None
    ]


class FormulaireMotif(FormulaireAykan):
    motif = forms.CharField(label="Motif", max_length=200)
