"""Journal des erreurs en production (NF-07, NF-10, audit B7).

Avant : ni ``LOGGING`` ni fichier ; une erreur 500 n'apparaissait que dans la sortie de gunicorn, perdue au
redémarrage. Maintenant, les réglages de production écrivent deux fichiers tournants, et l'erreur 500 a sa
page en français.
"""

import os
import subprocess
import sys

from django.conf import settings
from django.template.loader import render_to_string


def test_b7_les_erreurs_de_production_sont_ecrites_dans_un_fichier(tmp_path):
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "ALLOWED_HOSTS": "aykan.test",
        "DEBUG": "False",
        "AYKAN_DOSSIER_JOURNAUX": str(tmp_path),
        "AYKAN_DOSSIER_CACHE": str(tmp_path / "cache"),
    }
    code = (
        "import django, logging; django.setup(); "
        "logging.getLogger('django.request').error('Erreur d essai B7'); "
        "logging.getLogger('apps.orders').info('Information d essai B7')"
    )
    subprocess.run([sys.executable, "-c", code], env=env, check=True, cwd=settings.BASE_DIR, capture_output=True)
    erreurs = (tmp_path / "erreurs.log").read_text(encoding="utf-8")
    tout = (tmp_path / "aykan.log").read_text(encoding="utf-8")
    assert "Erreur d essai B7" in erreurs and "Information d essai B7" not in erreurs
    assert "Erreur d essai B7" in tout and "Information d essai B7" in tout


def test_b7_page_500_en_francais_sans_contexte():
    page = render_to_string("500.html")
    assert "Erreur du serveur" in page and "rien n'a été enregistré" in page
