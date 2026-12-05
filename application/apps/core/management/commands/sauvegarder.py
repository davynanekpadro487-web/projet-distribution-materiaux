"""Sauvegarde de la base PostgreSQL et des preuves de livraison (NF-08).

À planifier une fois par jour (launchd sur le poste, cron sur le serveur : voir le README).
Garde les N dernières sauvegardes (``AYKAN_SAUVEGARDES_A_GARDER``, 30 par défaut).
"""

import os
import shutil
import subprocess
import tarfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.models import Action
from apps.core.services import journaliser


def dossier_sauvegardes():
    return Path(getattr(settings, "AYKAN_DOSSIER_SAUVEGARDES", settings.BASE_DIR / "sauvegardes"))


def outil_postgres(nom):
    """pg_dump ou pg_restore : sur le PATH, sinon celui de PostgreSQL 16 installé par Homebrew."""
    chemin = shutil.which(nom) or f"/opt/homebrew/opt/postgresql@16/bin/{nom}"
    if not Path(chemin).exists():
        raise CommandError(f"{nom} est introuvable : installez PostgreSQL 16 (brew install postgresql@16).")
    return chemin


def environnement_postgres():
    base = settings.DATABASES["default"]
    env = dict(os.environ, PGPASSWORD=str(base.get("PASSWORD") or ""))
    arguments = ["-h", base.get("HOST") or "127.0.0.1", "-p", str(base.get("PORT") or 5432), "-U", base["USER"]]
    return env, arguments, base["NAME"]


def faire_tourner(dossier, a_garder):
    """Supprime les sauvegardes les plus anciennes au-delà de ``a_garder`` (par horodatage du nom)."""
    supprimees = []
    for motif in ("aykan-*.dump", "aykan-media-*.tar.gz"):
        fichiers = sorted(dossier.glob(motif))
        for fichier in fichiers[:-a_garder] if len(fichiers) > a_garder else []:
            fichier.unlink()
            supprimees.append(fichier.name)
    return supprimees


class Command(BaseCommand):
    help = "Sauvegarde la base (pg_dump, format personnalisé) et les preuves de livraison (media/)."

    def handle(self, *args, **options):
        dossier = dossier_sauvegardes()
        dossier.mkdir(parents=True, exist_ok=True)
        horodatage = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        env, arguments, base = environnement_postgres()
        fichier = dossier / f"aykan-{horodatage}.dump"
        resultat = subprocess.run(
            [outil_postgres("pg_dump"), *arguments, "-Fc", "--no-owner", "-f", str(fichier), base],
            env=env,
            capture_output=True,
            text=True,
        )
        if resultat.returncode != 0:
            raise CommandError(f"pg_dump a échoué : {resultat.stderr.strip()}")
        media = Path(settings.MEDIA_ROOT)
        archive = None
        if media.exists() and any(media.iterdir()):
            archive = dossier / f"aykan-media-{horodatage}.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                tar.add(media, arcname="media")
        a_garder = int(getattr(settings, "AYKAN_SAUVEGARDES_A_GARDER", 30))
        supprimees = faire_tourner(dossier, a_garder)
        taille = fichier.stat().st_size // 1024
        journaliser(
            None,
            Action.SAUVEGARDE,
            objet=fichier.name,
            detail=f"{taille} Ko"
            + (f", preuves : {archive.name}" if archive else "")
            + (f", {len(supprimees)} ancienne(s) supprimée(s)" if supprimees else ""),
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Sauvegarde écrite : {fichier} ({taille} Ko)" + (f" et {archive.name}" if archive else "")
            )
        )
