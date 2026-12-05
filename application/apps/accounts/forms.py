from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm

from apps.core.forms import FormulaireAykan, habiller
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, COMMERCIAL, GERANT, MAGASINIER

# Rôle et ce qu'il permet, comme dans la maquette « Comptes et rôles » (F-03).
ROLES_EQUIPE = [
    (GERANT, "Tableau de bord, accords de crédit"),
    (ADMINISTRATEUR, "Comptes, catalogue, prix, plafonds"),
    (COMMERCIAL, "Commandes, devis, encaissements"),
    (MAGASINIER, "Stock, production, casse, inventaires"),
    (CHAUFFEUR, "Tournée, livraisons, encaissements"),
]


class FormulaireConnexion(AuthenticationForm):
    """Connexion par identifiant et mot de passe (F-01), messages en français clair."""

    error_messages = {
        "invalid_login": (
            "Identifiant ou mot de passe incorrect. Vérifiez la saisie, "
            "ou demandez un mot de passe provisoire à l'administrateur."
        ),
        "inactive": "Ce compte est désactivé. Adressez-vous à l'administrateur.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Identifiant"
        self.fields["password"].label = "Mot de passe"

    def clean(self):
        """Identifiant ou adresse bloqués : refus clair, sans essayer le mot de passe (NF-01, audit B1)."""
        from apps.core.models import Action
        from apps.core.services import journaliser

        from .signals import DETAIL_BLOQUEE
        from .verrou import MESSAGE, bloquee

        identifiant = self.cleaned_data.get("username")
        if identifiant and bloquee(identifiant, self.request):
            journaliser(None, Action.CONNEXION_ECHOUEE, objet=identifiant, detail=DETAIL_BLOQUEE)
            raise forms.ValidationError(MESSAGE, code="bloquee")
        return super().clean()


class FormulaireCompte(FormulaireAykan):
    """Membre de l'équipe (F-02, F-03)."""

    nom_complet = forms.CharField(label="Prénom et nom", max_length=150)
    identifiant = forms.RegexField(
        label="Identifiant",
        max_length=150,
        regex=r"^[a-zA-Z0-9.\-_]+$",
        help_text="Proposé à partir du nom ; sert à se connecter.",
        error_messages={"invalid": "Lettres sans accent, chiffres, point, tiret ou soulignement uniquement."},
    )
    role = forms.ChoiceField(label="Rôle", choices=[(r, r) for r, _ in ROLES_EQUIPE], widget=forms.RadioSelect)
    telephone = forms.CharField(label="Téléphone", max_length=32, required=False)
    intitule = forms.CharField(
        label="Intitulé affiché",
        max_length=60,
        required=False,
        help_text="Facultatif, par exemple « Commerciale ». Vide : le nom du rôle s'affiche.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["identifiant"].widget.attrs.update(
            {"autocapitalize": "none", "spellcheck": "false", "class": "ak-input ak-code"}
        )

    def roles_detailles(self):
        """Choix du rôle avec leur description, pour le gabarit."""
        valeur = self["role"].value()
        return [{"nom": r, "aide": aide, "coche": valeur == r} for r, aide in ROLES_EQUIPE]


class FormulaireChangementMdp(PasswordChangeForm):
    """Changement de mot de passe : l'ancien (ou le provisoire) puis le nouveau, deux fois (F-06)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Mot de passe actuel ou provisoire"
        self.fields["new_password1"].label = "Nouveau mot de passe"
        self.fields["new_password1"].help_text = (
            "Au moins 8 caractères, pas uniquement des chiffres, pas un mot courant."
        )
        self.fields["new_password2"].label = "Nouveau mot de passe, encore une fois"
        self.fields["old_password"].widget.attrs.pop("autofocus", None)
        habiller(self)
