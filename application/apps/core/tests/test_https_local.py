"""HTTPS sur le réseau local pour les essais sur téléphone (NF-04, NF-06) : certificats et garde-fous."""

import shutil
import subprocess
import threading
import urllib.error
import urllib.request

import pytest
from django.core.management import CommandError, call_command

from apps.core.management.commands.servir_https import (
    CHEMIN_CA,
    adresse_locale,
    creer_autorite,
    creer_certificat,
    serveur_du_certificat,
)

openssl = pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl absent du poste")


def lire(dossier, *arguments):
    return subprocess.run(["openssl", *arguments], cwd=dossier, capture_output=True, text=True, check=True).stdout


@openssl
def test_nf06_certificat_du_serveur_signe_par_l_autorite_locale(tmp_path):
    assert creer_autorite(tmp_path) is True
    creer_certificat(tmp_path, "192.168.1.50")
    assert lire(tmp_path, "verify", "-CAfile", "ca.crt", "serveur.crt").strip() == "serveur.crt: OK"
    extensions = lire(tmp_path, "x509", "-in", "serveur.crt", "-noout", "-ext", "subjectAltName,extendedKeyUsage")
    assert "IP Address:192.168.1.50" in extensions and "TLS Web Server Authentication" in extensions
    autorite = lire(tmp_path, "x509", "-in", "ca.crt", "-noout", "-ext", "basicConstraints")
    assert "CA:TRUE" in autorite
    # Les clés ne sont lisibles que par leur propriétaire ; il ne reste aucun fichier de travail.
    assert (tmp_path / "ca.key").stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "serveur.key").stat().st_mode & 0o777 == 0o600
    assert sorted(p.name for p in tmp_path.iterdir() if p.suffix in (".csr", ".ext")) == []


@openssl
def test_nf06_autorite_gardee_quand_l_adresse_change(tmp_path):
    """Le téléphone installe l'autorité une fois : seule le certificat du serveur est refait."""
    creer_autorite(tmp_path)
    autorite = (tmp_path / "ca.crt").read_bytes()
    creer_certificat(tmp_path, "192.168.1.50")
    assert creer_autorite(tmp_path) is False
    creer_certificat(tmp_path, "10.0.0.12")
    assert (tmp_path / "ca.crt").read_bytes() == autorite
    assert "IP Address:10.0.0.12" in lire(tmp_path, "x509", "-in", "serveur.crt", "-noout", "-ext", "subjectAltName")
    assert lire(tmp_path, "verify", "-CAfile", "ca.crt", "serveur.crt").strip() == "serveur.crt: OK"


@openssl
def test_nf06_partage_du_certificat_jamais_de_la_cle(tmp_path):
    creer_autorite(tmp_path)
    visites = []
    serveur = serveur_du_certificat("127.0.0.1", 0, tmp_path / "ca.crt", journal=visites.append)
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    base = f"http://127.0.0.1:{serveur.server_address[1]}"
    try:
        with urllib.request.urlopen(base + CHEMIN_CA) as reponse:
            assert reponse.read() == (tmp_path / "ca.crt").read_bytes()
            assert reponse.headers["Content-Type"] == "application/x-x509-ca-cert"
        for chemin in ("/ca.key", "/serveur.key", "/"):
            with pytest.raises(urllib.error.HTTPError) as refus:
                urllib.request.urlopen(base + chemin)
            assert refus.value.code == 404
        # Chaque visite est notée, pour savoir si le téléphone atteint bien le Mac.
        assert visites[0] == "Certificat envoyé à 127.0.0.1" and "/ca.key : refusé" in visites[1]
    finally:
        serveur.shutdown()
        serveur.server_close()


def test_nf01_refuse_hors_du_poste_de_developpement(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="poste de développement"):
        call_command("servir_https")


def test_adresse_locale_est_une_adresse_ipv4():
    morceaux = adresse_locale().split(".")
    assert len(morceaux) == 4 and all(m.isdigit() for m in morceaux)


def test_port_deja_utilise_signale_clairement(settings):
    import socket

    settings.DEBUG = True
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupe:
        occupe.bind(("127.0.0.1", 0))
        occupe.listen()
        port = occupe.getsockname()[1]
        with pytest.raises(CommandError, match=f"Le port {port} est déjà utilisé"):
            call_command("servir_https", "--ip", "127.0.0.1", "--port", str(port))
