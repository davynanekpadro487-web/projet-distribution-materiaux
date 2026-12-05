from django import forms
from django.contrib.auth.password_validation import validate_password

from apps.core.forms import EntierLisibleField, FormulaireAykan

from .models import TypeClient


class FormulaireFiche(FormulaireAykan):
    """Fiche d'un client tenue par le commercial (F-08)."""

    nom_raison = forms.CharField(label="Nom ou raison sociale", max_length=160)
    type = forms.ChoiceField(label="Type", choices=TypeClient.choices, widget=forms.RadioSelect)
    contact = forms.CharField(
        label="Contact",
        max_length=200,
        required=False,
        help_text="Nom de la personne et téléphone, par exemple « M. Traoré, 07 08 12 34 56 ».",
    )
    adresse_livraison = forms.CharField(label="Adresse de livraison", max_length=200, required=False)


class FormulaireCredit(FormulaireAykan):
    """Crédit d'un client, fixé par l'administrateur (RG-15, RG-21, RG-23)."""

    plafond_credit = EntierLisibleField(
        label="Plafond de crédit", help_text="Encours maximal en paiement différé (RG-15)."
    )
    remise = forms.DecimalField(
        label="Remise accordée",
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
        help_text="Appliquée après le palier de quantité (RG-21).",
    )
    delai_paiement_jours = forms.IntegerField(
        label="Délai de paiement",
        min_value=0,
        max_value=365,
        help_text="Échéance d'une facture en paiement différé (RG-23).",
    )
    paiement_differe_autorise = forms.BooleanField(
        label="Paiement différé autorisé", required=False, help_text="Réservé aux sociétés (RG-15)."
    )


class FormulaireInvitation(FormulaireAykan):
    destinataire = forms.CharField(
        label="Pour qui ?",
        max_length=160,
        required=False,
        help_text="Facultatif, pour vous y retrouver : « SCI Les Palmiers, Mme Sangaré ».",
    )


class FormulaireInscription(FormulaireAykan):
    """Création du compte client depuis le lien du commercial (F-04, NF-11)."""

    nom_raison = forms.CharField(
        label="Nom ou raison sociale",
        max_length=160,
        help_text="Votre nom si vous êtes un particulier, sinon celui de la société.",
    )
    type = forms.ChoiceField(label="Vous êtes", choices=TypeClient.choices, widget=forms.RadioSelect)
    contact = forms.CharField(label="Votre nom", max_length=120)
    telephone = forms.CharField(label="Téléphone", max_length=32)
    adresse_livraison = forms.CharField(
        label="Adresse de livraison",
        max_length=200,
        help_text="Le chantier ou le lieu où livrer, par exemple « Angré 8e tranche ».",
    )
    identifiant = forms.RegexField(
        label="Identifiant",
        max_length=150,
        regex=r"^[a-zA-Z0-9.\-_]+$",
        help_text="Pour vous connecter ensuite. Lettres sans accent, chiffres, point ou tiret.",
        error_messages={"invalid": "Lettres sans accent, chiffres, point, tiret ou soulignement uniquement."},
    )
    mot_de_passe = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Au moins 8 caractères, pas uniquement des chiffres.",
    )
    mot_de_passe_bis = forms.CharField(
        label="Mot de passe, encore une fois", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    consentement = forms.BooleanField(
        label="J'accepte qu'AYKAN utilise ces informations pour mes commandes et mes livraisons.",
        error_messages={"required": "Votre accord est nécessaire pour créer le compte."},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["identifiant"].widget.attrs.update({"autocapitalize": "none", "spellcheck": "false"})
        self.fields["telephone"].widget.attrs.update({"inputmode": "tel", "autocomplete": "tel"})

    def clean(self):
        donnees = super().clean()
        mdp, bis = donnees.get("mot_de_passe"), donnees.get("mot_de_passe_bis")
        if mdp and bis and mdp != bis:
            self.add_error("mot_de_passe_bis", "Les deux mots de passe sont différents.")
        elif mdp:
            try:
                validate_password(mdp)
            except forms.ValidationError as erreur:
                self.add_error("mot_de_passe", erreur)
        return donnees
