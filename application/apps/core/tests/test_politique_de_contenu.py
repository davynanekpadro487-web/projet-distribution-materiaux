"""Politique de contenu stricte (NF-01, audit B6).

Avant : ni ``Content-Security-Policy`` ni ``Permissions-Policy`` ; 358 attributs ``style`` dans 61 gabarits et
des scripts écrits dans 4 pages empêchaient une politique stricte. Maintenant, styles et scripts sont dans
des fichiers, et la politique refuse tout script ou style écrit dans une page : une injection de HTML ne
peut plus exécuter de script.
"""

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

GABARITS = Path(settings.BASE_DIR) / "templates"
SCRIPTS = Path(settings.BASE_DIR) / "static" / "aykan" / "js"


def gabarits_web():
    """Gabarits servis au navigateur. Ceux de documents/ deviennent des PDF (WeasyPrint), sans politique."""
    return [c for c in sorted(GABARITS.rglob("*.html")) if "documents" not in c.relative_to(GABARITS).parts]


@pytest.mark.django_db
def test_b6_politique_stricte_sur_les_ecrans(client):
    reponse = client.get(reverse("accounts:connexion"))
    politique = reponse["Content-Security-Policy"]
    assert "script-src 'self'" in politique and "style-src 'self'" in politique
    assert "unsafe-inline" not in politique and "unsafe-eval" not in politique
    assert "frame-ancestors 'none'" in politique and "object-src 'none'" in politique
    assert "microphone=()" in reponse["Permissions-Policy"] and "camera=(self)" in reponse["Permissions-Policy"]


@pytest.mark.django_db
def test_b6_politique_aussi_sur_l_api_et_les_erreurs(client):
    assert "script-src 'self'" in client.get("/adresse-qui-n-existe-pas/")["Content-Security-Policy"]
    assert "script-src 'self'" in client.get(reverse("api:etat"))["Content-Security-Policy"]


@pytest.mark.django_db
def test_b6_administration_django_styles_en_ligne_seulement(client):
    politique = client.get("/admin/login/")["Content-Security-Policy"]
    assert "style-src 'self' 'unsafe-inline'" in politique and "script-src 'self';" in politique


STYLE_ECRIT = re.compile(r"(?<![-\w])style=|<style")


def test_b6_aucun_style_ecrit_dans_un_gabarit():
    fautifs = [str(c.relative_to(GABARITS)) for c in gabarits_web() if STYLE_ECRIT.search(c.read_text())]
    assert not fautifs, fautifs


def test_b6_aucun_script_ecrit_dans_un_gabarit():
    fautifs = []
    for c in gabarits_web():
        texte = c.read_text()
        for balise in re.findall(r"<script\b[^>]*>", texte):
            if "src=" not in balise and 'type="application/json"' not in balise:
                fautifs.append(f"{c.relative_to(GABARITS)} : {balise}")
        if re.search(r"\son[a-z]+=\"", texte) or "javascript:" in texte:
            fautifs.append(f"{c.relative_to(GABARITS)} : gestionnaire d'événement dans la page")
    assert not fautifs, fautifs


def test_b6_les_scripts_n_ecrivent_pas_de_style_dans_la_page():
    for fichier in SCRIPTS.glob("*.js"):
        texte = fichier.read_text()
        assert not re.search(r"setAttribute\(\s*[\"']style", texte), fichier.name
        assert "style=" not in texte, fichier.name
        assert not re.search(r"\beval\(|new Function\(", texte), fichier.name


@pytest.mark.parametrize(
    "valeur, attendu",
    [(42.6, 43), ("42.4", 42), ("42,5", 43), (0, 0), (130, 100), (-5, 0), (None, 0), ("", 0), ("nan", 0)],
)
def test_b6_largeur_de_jauge_en_pourcentage_entier(valeur, attendu):
    from apps.core.templatetags.jauges import pct

    assert pct(valeur) == attendu


def test_b6_chaque_largeur_de_jauge_a_sa_classe():
    css = (Path(settings.BASE_DIR) / "static" / "aykan" / "utilitaires.css").read_text()
    assert all(f".u-larg-{i} {{" in css and f".u-gauche-{i} {{" in css for i in range(101))


def test_b6_les_classes_utilisees_existent():
    """Chaque classe u-… d'un gabarit est définie dans utilitaires.css (sinon le réglage serait perdu)."""
    css = (Path(settings.BASE_DIR) / "static" / "aykan" / "utilitaires.css").read_text()
    definies = set(re.findall(r"^\.(u-[a-z0-9_-]+) \{", css, re.M))
    manquantes = set()
    for c in gabarits_web():
        for nom in re.findall(r"(?<![\w-])(u-[a-z][a-z0-9_-]*)", c.read_text()):
            if not nom.endswith("-") and nom not in definies:
                manquantes.add(f"{c.relative_to(GABARITS)} : {nom}")
    assert not manquantes, sorted(manquantes)
