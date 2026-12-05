"""Sert l'application en HTTPS sur le réseau local, pour l'essayer sur un vrai téléphone (NF-04, NF-06).

Le mode hors ligne (service worker) ne fonctionne qu'en HTTPS ou sur l'ordinateur lui-même : un téléphone
du réseau local a donc besoin d'HTTPS, avec un certificat auquel il fait confiance. Tout reste sur le
réseau local : aucun service extérieur, aucune adresse publique.

    python manage.py servir_https --partager-ca   # une fois : installer le certificat sur le téléphone
    python manage.py servir_https                 # ensuite : https://<adresse du Mac>:8443

Les certificats sont créés avec openssl dans .https/ (ignoré par Git) :
- une autorité locale (ca.crt, à installer sur le téléphone ; ca.key ne quitte jamais ce dossier) ;
- un certificat du serveur pour l'adresse du jour, refait à chaque lancement (l'adresse peut changer).
Réservé au poste de développement (DEBUG) et à un réseau de confiance.
"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

NOM_AUTORITE = "AYKAN Gestion - essais locaux"
DUREE_JOURS = 365  # iOS refuse un certificat de serveur valable plus de 825 jours
CHEMIN_CA = "/aykan-ca.crt"


def adresse_locale():
    """Adresse du Mac sur le réseau local (aucun paquet n'est envoyé : UDP sans échange)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def _openssl(*arguments, dossier):
    programme = shutil.which("openssl")
    if programme is None:
        raise CommandError("openssl est introuvable : installez-le (brew install openssl).")
    resultat = subprocess.run([programme, *arguments], cwd=dossier, capture_output=True, text=True)
    if resultat.returncode != 0:
        raise CommandError(f"openssl a échoué : {resultat.stderr.strip()}")
    return resultat.stdout


def creer_autorite(dossier):
    """Autorité locale, créée une seule fois : le téléphone n'a à l'installer qu'une fois."""
    dossier.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (dossier / "ca.key").exists() and (dossier / "ca.crt").exists():
        return False
    _openssl(
        "req", "-x509", "-new", "-newkey", "rsa:2048", "-nodes", "-sha256",
        "-keyout", "ca.key", "-out", "ca.crt", "-days", str(DUREE_JOURS),
        "-subj", f"/CN={NOM_AUTORITE}/O=AYKAN Gestion (essais)",
        "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign",
        dossier=dossier,
    )  # fmt: skip
    (dossier / "ca.key").chmod(0o600)
    return True


def creer_certificat(dossier, ip):
    """Certificat du serveur pour ``ip`` (et localhost), signé par l'autorité locale."""
    extensions = (
        "basicConstraints=CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
        f"subjectAltName=IP:{ip},IP:127.0.0.1,DNS:localhost\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".ext", dir=dossier, delete=False) as fichier:
        fichier.write(extensions)
    try:
        _openssl(
            "req", "-new", "-newkey", "rsa:2048", "-nodes", "-sha256",
            "-keyout", "serveur.key", "-out", "serveur.csr", "-subj", f"/CN={ip}",
            dossier=dossier,
        )  # fmt: skip
        _openssl(
            "x509", "-req", "-in", "serveur.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial",
            "-out", "serveur.crt", "-days", str(DUREE_JOURS), "-sha256", "-extfile", fichier.name,
            dossier=dossier,
        )  # fmt: skip
    finally:
        os.unlink(fichier.name)
        (dossier / "serveur.csr").unlink(missing_ok=True)
    (dossier / "serveur.key").chmod(0o600)


def port_libre(adresse, port):
    """Vrai si rien n'écoute déjà sur ce port (un serveur d'essai oublié dans un autre onglet)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        # Comme gunicorn : un port qui vient d'être libéré (connexions en fin de vie) compte comme libre.
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((adresse, port))
            return True
        except OSError:
            return False


def serveur_du_certificat(adresse, port, certificat, journal=print):
    """Petit serveur HTTP qui ne sert que le certificat de l'autorité (jamais sa clé).

    Chaque visite est notée : on voit ainsi tout de suite si le téléphone atteint le Mac.
    """
    contenu = Path(certificat).read_bytes()

    class Gestionnaire(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != CHEMIN_CA:
                journal(f"{self.client_address[0]} a demandé {self.path} : refusé (seul {CHEMIN_CA} est servi)")
                self.send_error(404)
                return
            journal(f"Certificat envoyé à {self.client_address[0]}")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-x509-ca-cert")
            self.send_header("Content-Disposition", 'attachment; filename="aykan-ca.crt"')
            self.send_header("Content-Length", str(len(contenu)))
            self.end_headers()
            self.wfile.write(contenu)

        def log_message(self, *args):
            pass

    class Serveur(HTTPServer):
        def handle_error(self, request, client_address):
            # Chrome ouvre plusieurs connexions et en coupe certaines en cours de route : rien d'anormal.
            if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
                return
            super().handle_error(request, client_address)

    return Serveur((adresse, port), Gestionnaire)


class Command(BaseCommand):
    help = "Sert l'application en HTTPS sur le réseau local, pour l'essayer sur un téléphone."

    def add_arguments(self, parser):
        parser.add_argument("--ip", help="Adresse à servir (par défaut : celle du Mac sur le réseau local).")
        parser.add_argument("--port", type=int, default=8443)
        parser.add_argument(
            "--partager-ca",
            action="store_true",
            help="Sert seulement le certificat de l'autorité en HTTP (port 8001), pour l'installer sur le téléphone.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Réservé au poste de développement : en production, le serveur web gère HTTPS.")
        ip = options["ip"] or adresse_locale()
        port = 8001 if options["partager_ca"] else options["port"]
        if not port_libre(ip, port):
            raise CommandError(
                f"Le port {port} est déjà utilisé : un serveur d'essai tourne sans doute encore dans un autre "
                "onglet (arrêtez-le avec Ctrl C), ou choisissez un autre port avec --port."
            )
        dossier = Path(settings.BASE_DIR) / ".https"
        if creer_autorite(dossier):
            self.stdout.write(f"Autorité locale créée : {dossier / 'ca.crt'} (à installer une fois sur le téléphone).")

        if options["partager_ca"]:
            serveur = serveur_du_certificat(ip, port, dossier / "ca.crt", journal=self.stdout.write)
            self.stdout.write(
                f"Sur le téléphone, ouvrez http://{ip}:8001{CHEMIN_CA} puis installez le certificat "
                "(voir le README). Ctrl C pour arrêter."
            )
            try:
                serveur.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                serveur.server_close()
            return

        creer_certificat(dossier, ip)
        self.stdout.write(
            self.style.SUCCESS(f"AYKAN Gestion en HTTPS : https://{ip}:{port}/")
            + "\nOuvrez cette adresse sur le téléphone, connecté au même Wi-Fi. Ctrl C pour arrêter."
        )
        sys.stdout.flush()
        os.environ["AYKAN_HOTE_ESSAI"] = ip
        # Un seul processus : l'horloge de démonstration part de son lancement, comme avec runserver --noreload.
        os.execv(
            sys.executable,
            [
                sys.executable, "-m", "gunicorn", "config.wsgi:application",
                "--bind", f"{ip}:{port}",
                "--certfile", str(dossier / "serveur.crt"), "--keyfile", str(dossier / "serveur.key"),
                "--workers", "1", "--worker-class", "gthread", "--threads", "8",
                "--access-logfile", "-",
            ],
        )  # fmt: skip
