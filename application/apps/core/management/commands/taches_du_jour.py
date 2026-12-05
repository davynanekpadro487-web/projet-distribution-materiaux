"""Tâches de la nuit (RG-20) : à planifier une fois par jour, avec la sauvegarde (voir le README).

- passe « Expiré » les devis envoyés dont la validité est dépassée.

Ces écritures se faisaient à l'affichage de la liste des devis : une consultation ne doit rien écrire.
"""

from django.core.management.base import BaseCommand

from apps.orders.services import expirer_devis


class Command(BaseCommand):
    help = "Tâches de la nuit : devis périmés passés « Expiré » (RG-20)."

    def handle(self, *args, **options):
        n = expirer_devis()
        self.stdout.write(f"Devis passés « Expiré » : {n}.")
