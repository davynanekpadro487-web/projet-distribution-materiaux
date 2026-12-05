"""Filtres de typographie française : on compare les caractères exacts (U+202F, U+00A0)."""

import pytest
from django.template import Context, Template
from django.utils.safestring import mark_safe

from apps.core.templatetags.typo import fcfa, milliers, typo_fr

FINE, INSECABLE = " ", " "


@pytest.mark.parametrize(
    "valeur, attendu",
    [
        (0, "0"),
        (820, "820"),
        (5380, f"5{FINE}380"),
        (1950000, f"1{FINE}950{FINE}000"),
        (-60, "−60"),
        ("2450000", f"2{FINE}450{FINE}000"),
    ],
)
def test_milliers_espace_fine_insecable(valeur, attendu):
    assert milliers(valeur) == attendu


def test_fcfa_milliers_et_unite():
    assert fcfa(750000) == f"750{FINE}000{INSECABLE}FCFA"
    assert fcfa(268800) == f"268{FINE}800{INSECABLE}FCFA"
    assert fcfa(None) == ""


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ("Mot de passe oublié ?", f"Mot de passe oublié{FINE}?"),
        ("Attention !", f"Attention{FINE}!"),
        (
            "Stock insuffisant pour BR-15 : 1 200 disponibles",
            f"Stock insuffisant pour BR-15{INSECABLE}: 1{FINE}200 disponibles",
        ),
        ("« Casse non déclarée »", f"«{FINE}Casse non déclarée{FINE}»"),
        ("remise 4 %", f"remise 4{FINE}%"),
        ("remise 4%", f"remise 4{FINE}%"),
        ("750 000 FCFA", f"750{FINE}000{INSECABLE}FCFA"),
        ("120 m² de pavés", f"120{INSECABLE}m² de pavés"),
        ("délai de 30 jours", f"délai de 30{INSECABLE}jours"),
    ],
)
def test_typo_fr_espaces(texte, attendu):
    assert typo_fr(texte) == attendu


def test_typo_fr_ne_touche_pas_heures_ni_adresses():
    assert typo_fr("mis à jour à 10:42") == "mis à jour à 10:42"
    assert typo_fr("https://exemple.ci/page?x=1") == "https://exemple.ci/page?x=1"
    assert typo_fr("07 58 44 21 09") == "07 58 44 21 09"


def test_typo_fr_est_idempotent():
    une_fois = typo_fr("Total : 1 950 000 FCFA ?")
    assert typo_fr(une_fois) == une_fois


def test_typo_fr_echappe_le_texte_et_respecte_les_balises():
    assert typo_fr("<b> Alerte !") == f"&lt;b&gt; Alerte{FINE}!"
    assert typo_fr(mark_safe("&quot;Casse&quot; ; N&#x27;Guessan")) == f"&quot;Casse&quot;{FINE}; N&#x27;Guessan"
    html = mark_safe('<a href="/x?y=1" title="a : b">Voir ?</a>')
    assert typo_fr(html) == f'<a href="/x?y=1" title="a : b">Voir{FINE}?</a>'


def test_filtres_disponibles_dans_les_gabarits_sans_load():
    rendu = Template("{{ m|fcfa }} · {{ n|milliers }}").render(Context({"m": 1568800, "n": 5600}))
    assert rendu == f"1{FINE}568{FINE}800{INSECABLE}FCFA · 5{FINE}600"


def test_typo_fr_references_insecables():
    assert typo_fr("Verrouillée (RG-02).") == 'Verrouillée (<span class="ak-nw">RG-02</span>).'
    assert 'class="ak-nw">AB-1234-CI<' in typo_fr("camion AB-1234-CI")
    assert 'ak-nw">CMD-0014<' in typo_fr("commande CMD-0014 validée")
    assert typo_fr("BR-15 et 2013-450") == "BR-15 et 2013-450"


def test_typo_fr_sans_balise_dans_option_ni_textarea():
    html = mark_safe("<select><option>RG-15</option></select><textarea>CMD-0014</textarea><p>RG-15</p>")
    assert (
        typo_fr(html)
        == '<select><option>RG-15</option></select><textarea>CMD-0014</textarea><p><span class="ak-nw">RG-15</span></p>'
    )


def test_typo_fr_unite_apres_un_nombre_en_balise():
    """« <b>5 380</b> pièces » : l'espace avant l'unité devient insécable malgré la balise (audit § 5)."""
    html = mark_safe("<b>5 380</b> pièces · <b>820</b> m² · <b>12</b> % · <b>3</b> palettes")
    assert typo_fr(html) == (
        f"<b>5{FINE}380</b>{INSECABLE}pièces · <b>820</b>{INSECABLE}m² · <b>12</b>{FINE}% · "
        f"<b>3</b>{INSECABLE}palettes"
    )


def test_typo_fr_unite_apres_balise_sans_nombre_inchangee():
    html = mark_safe("<b>Brique</b> pièces <i>3</i> tout")
    assert typo_fr(html) == "<b>Brique</b> pièces <i>3</i> tout"


def test_typo_fr_deux_passages_ne_doublent_pas_les_references():
    """Un gabarit partiel filtré, inclus dans une page filtrée, passe deux fois par typo_fr."""
    une_fois = typo_fr(mark_safe("<p>remise 5 % (RG-21), CMD-0014 : 820 m²</p>"))
    assert typo_fr(une_fois) == une_fois
    assert une_fois.count("ak-nw") == 2
