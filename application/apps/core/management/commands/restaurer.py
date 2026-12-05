"""Restauration d'une sauvegarde (NF-08) dans une base de vérification ou, sur confirmation, dans la base active."""

import subprocess
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from .sauvegarder import dossier_sauvegardes, environnement_postgres, outil_postgres


class Command(BaseCommand):
    help = (
        "Restaure une sauvegarde. Par défaut dans une base séparée « aykan_restauration » pour vérifier "
        "la sauvegarde sans toucher à la base active."
    )

    def add_arguments(self, parser):
        parser.add_argument("fichier", nargs="?", help="Fichier .dump ; par défaut la dernière sauvegarde.")
        parser.add_argument("--base", default="aykan_restauration", help="Base cible (créée si besoin).")
        parser.add_argument(
            "--confirmer",
            action="store_true",
            help="Obligatoire pour restaurer dans la base active : elle sera remplacée.",
        )

    def handle(self, *args, fichier=None, base=None, confirmer=False, **options):
        env, arguments, base_active = environnement_postgres()
        if fichier:
            chemin = Path(fichier)
        else:
            sauvegardes = sorted(dossier_sauvegardes().glob("aykan-*.dump"))
            if not sauvegardes:
                raise CommandError("Aucune sauvegarde trouvée : lancez d'abord « python manage.py sauvegarder ».")
            chemin = sauvegardes[-1]
        if not chemin.exists():
            raise CommandError(f"Fichier introuvable : {chemin}")
        if base == base_active and not confirmer:
            raise CommandError(f"Restaurer dans la base active « {base} » la remplace : ajoutez --confirmer.")
        createdb = outil_postgres("pg_restore").replace("pg_restore", "createdb")
        subprocess.run([createdb, *arguments, base], env=env, capture_output=True, text=True)  # déjà là : sans effet
        resultat = subprocess.run(
            [outil_postgres("pg_restore"), *arguments, "--clean", "--if-exists", "--no-owner", "-d", base, str(chemin)],
            env=env,
            capture_output=True,
            text=True,
        )
        if resultat.returncode != 0:
            raise CommandError(f"pg_restore a échoué : {resultat.stderr.strip()[:500]}")
        self.stdout.write(self.style.SUCCESS(f"{chemin.name} restaurée dans la base « {base} »."))
