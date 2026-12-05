"""Briques de formulaire communes : classes ak-*, accessibilité, saisie des montants FCFA."""

import re

from django import forms

from .models import Parametres

_ESPACES = re.compile(r"[\s  ]|FCFA|fcfa")


class EntierLisibleField(forms.IntegerField):
    """Entier saisi comme on l'écrit : « 6 500 », « 1 950 000 FCFA » ou « 6500 »."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}))
        kwargs.setdefault("min_value", 0)
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        if isinstance(value, str):
            value = _ESPACES.sub("", value)
        return super().to_python(value)

    def prepare_value(self, value):
        """Affiche 6500 comme « 6 500 » dans le champ, comme on l'écrit."""
        if isinstance(value, int) and not isinstance(value, bool):
            from .templatetags.typo import milliers

            return milliers(value)
        return value


class FormulaireAykan(forms.Form):
    """Formulaire aux classes du design system, avec aria-invalid et aria-describedby."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        habiller(self)

    def is_valid(self):
        valide = super().is_valid()
        signaler_erreurs(self)
        return valide


class FormulaireModeleAykan(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        habiller(self)

    def is_valid(self):
        valide = super().is_valid()
        signaler_erreurs(self)
        return valide


def habiller(formulaire):
    for nom, champ in formulaire.fields.items():
        widget = champ.widget
        if isinstance(widget, (forms.CheckboxInput, forms.RadioSelect, forms.CheckboxSelectMultiple)):
            continue
        classe = "ak-select" if isinstance(widget, forms.Select) else "ak-input"
        widget.attrs["class"] = (widget.attrs.get("class", "") + " " + classe).strip()
        if champ.help_text:
            widget.attrs["aria-describedby"] = f"{formulaire[nom].auto_id}-aide"


def signaler_erreurs(formulaire):
    for nom in formulaire.errors:
        if nom in formulaire.fields:
            attrs = formulaire.fields[nom].widget.attrs
            attrs["aria-invalid"] = "true"
            ids = [i for i in attrs.get("aria-describedby", "").split() if i]
            ids.append(f"{formulaire[nom].auto_id}-erreur")
            attrs["aria-describedby"] = " ".join(ids)


class FormulaireParametres(FormulaireModeleAykan):
    """Réglages modifiables par l'administrateur (seuils et alertes)."""

    class Meta:
        model = Parametres
        fields = [
            "validite_devis_jours",
            "seuil_ecart_inventaire",
            "capacite_camion_palettes",
            "delai_paiement_jours_defaut",
            "seuil_retard_fort_jours",
            "duree_invitation_jours",
        ]
        help_texts = {
            "validite_devis_jours": "Au-delà, un devis doit être réédité au prix courant (RG-20).",
            "seuil_ecart_inventaire": "Un écart d'inventaire plus grand alerte le gérant (RG-08).",
            "capacite_camion_palettes": "Capacité proposée pour un nouveau camion (F-36).",
            "delai_paiement_jours_defaut": "Délai proposé pour un nouveau client ; modifiable par client (RG-23).",
            "seuil_retard_fort_jours": "Une créance en retard passe du badge orange au badge rouge (RG-17).",
            "duree_invitation_jours": "De 1 à 30 jours. Les liens déjà envoyés gardent leur durée (F-04, NF-02).",
        }
