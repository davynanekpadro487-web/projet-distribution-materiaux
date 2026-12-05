"""Filtres de typographie française pour les gabarits et les PDF.

- ``milliers`` : 1950000 → « 1 950 000 » avec une espace fine insécable (U+202F).
- ``fcfa`` : 750000 → « 750 000 FCFA » (U+202F pour les milliers, U+00A0 avant l'unité).
- ``typo_fr`` : espaces insécables d'un texte libre (U+202F avant ? ! ; » % et après «,
  U+00A0 avant : et entre un nombre et son unité).
"""

import re

from django import template
from django.utils.html import conditional_escape
from django.utils.safestring import SafeData, mark_safe

register = template.Library()

FINE = " "  # espace fine insécable
INSECABLE = " "  # espace insécable
MOINS = "−"  # signe moins typographique

UNITES = r"FCFA|m²|m2|jours?|ans?|mois|pièces?|palettes?|minutes?|heures?|kg|km|t"

_ESPACES = rf"[ {INSECABLE}{FINE}]*"
_REGLES = [
    # Espace fine avant ? ! ; (en fin de mot ou suivie d'une espace), jamais dans une URL.
    (re.compile(rf"(?<=[^\s{FINE}{INSECABLE}]){_ESPACES}([?!;])(?=\s|$|[»)\]])"), FINE + r"\1"),
    # Espace insécable avant les deux-points suivis d'une espace (jamais dans 10:42 ni https://).
    (re.compile(rf"(?<=\S){_ESPACES}:(?=\s|$)"), INSECABLE + ":"),
    # Guillemets français.
    (re.compile(rf"«{_ESPACES}"), "«" + FINE),
    (re.compile(rf"{_ESPACES}»"), FINE + "»"),
    # Pourcentage.
    (re.compile(rf"(\d){_ESPACES}%"), r"\1" + FINE + "%"),
    # Milliers écrits avec des espaces ordinaires : 1 950 000.
    (re.compile(r"(?<=\d) (?=\d{3}(?!\d))"), FINE),
    # Nombre et unité.
    (re.compile(rf"(\d)[ ]+({UNITES})\b"), r"\1" + INSECABLE + r"\2"),
]


def _entier(valeur):
    if valeur is None or valeur == "":
        return None
    try:
        return int(valeur)
    except (TypeError, ValueError):
        try:
            return int(float(valeur))
        except (TypeError, ValueError):
            return None


@register.filter
def milliers(valeur):
    """Entier avec espace fine insécable entre les milliers : 5 380, −60."""
    nombre = _entier(valeur)
    if nombre is None:
        return valeur
    texte = f"{abs(nombre):,}".replace(",", FINE)
    return (MOINS if nombre < 0 else "") + texte


@register.filter
def fcfa(valeur):
    """Montant en francs CFA : 750 000 FCFA (U+202F entre milliers, U+00A0 avant FCFA)."""
    nombre = _entier(valeur)
    if nombre is None:
        return ""
    return f"{milliers(nombre)}{INSECABLE}FCFA"


_ENTITE = re.compile(r"(&#?[0-9A-Za-z]+;)")
# Texte qui commence par une espace puis une unité, après un nombre fermé par une balise : « <b>30</b> jours ».
_UNITE_APRES_BALISE = re.compile(rf"^[ ]+(?=(?:{UNITES})\b)")
_POURCENT_APRES_BALISE = re.compile(rf"^{_ESPACES}(?=%)")


def _corriger(texte):
    """Applique les règles sans toucher aux entités HTML (&#x27;, &quot;…), qui contiennent un « ; ».

    Chaque entité est remplacée le temps du traitement par un caractère à usage privé.
    """
    entites = []

    def garder(trouve):
        entites.append(trouve.group(0))
        return chr(0xE000 + len(entites) - 1)

    texte = _ENTITE.sub(garder, texte)
    for motif, remplacement in _REGLES:
        texte = motif.sub(remplacement, texte)
    for i, entite in enumerate(entites):
        texte = texte.replace(chr(0xE000 + i), entite)
    return texte


# Références qui ne se coupent jamais en fin de ligne : RG-15, F-04, NF-11, CMD-0014, AB-1234-CI.
_REFERENCE = re.compile(r"(?<![\w-])((?:RG|NF|F)-\d{2}|(?:CMD|DEV|FAC)-\d{4}|[A-Z]{2}-\d{4}-[A-Z]{2})(?![\w-])")
# Contenus où une balise ajoutée serait affichée telle quelle, ou interdite.
_SANS_BALISE = ("textarea", "script", "style", "option", "title")


_BALISE_REFERENCE = '<span class="ak-nw">'


def _proteger_references(texte):
    return _REFERENCE.sub(_BALISE_REFERENCE + r"\1</span>", texte)


@register.filter(is_safe=True)
def typo_fr(valeur):
    """Applique les espaces insécables françaises à un texte, sans toucher aux balises HTML.

    Les références (RG-15, CMD-0014, AB-1234-CI) sont en plus gardées d'un seul tenant.
    """
    if valeur is None:
        return ""
    if isinstance(valeur, SafeData):
        morceaux = re.split(r"(<[^>]*>)", str(valeur))
        resultat, interdit, chiffre_avant, deja_protege = [], None, False, False
        for m in morceaux:
            if m.startswith("<"):
                # Référence déjà gardée par un passage précédent (gabarit partiel inclus dans une page filtrée).
                deja_protege = m == _BALISE_REFERENCE
                balise = re.match(r"<(/?)([a-zA-Z0-9]+)", m)
                if balise:
                    nom = balise.group(2).lower()
                    if interdit is None and not balise.group(1) and nom in _SANS_BALISE:
                        interdit = nom
                    elif balise.group(1) and nom == interdit:
                        interdit = None
                resultat.append(m)
            elif m:
                texte = _corriger(m)
                if chiffre_avant and not interdit:
                    # Le nombre est dans la balise précédente (« <b>5 380</b> pièces ») : même règle (audit § 5).
                    texte = _UNITE_APRES_BALISE.sub(INSECABLE, texte)
                    texte = _POURCENT_APRES_BALISE.sub(FINE, texte)
                chiffre_avant = texte[-1:].isdigit()
                resultat.append(texte if interdit or deja_protege else _proteger_references(texte))
        return mark_safe("".join(resultat))
    return mark_safe(_proteger_references(conditional_escape(_corriger(str(valeur)))))
