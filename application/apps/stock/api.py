"""Points d'entrée JSON du magasinier, appelés par la file d'attente hors ligne (NF-06, F-15, F-16)."""

from rest_framework.views import APIView

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.core.roles import MAGASINIER
from apps.core.terrain import RoleTerrain, entier, texte, traiter, trouver
from apps.orders.models import Commande

from . import services


class SortieTerrain(APIView):
    """Sortie au chargement d'une commande validée (F-16, RG-10)."""

    permission_classes = [RoleTerrain]
    roles_requis = (MAGASINIER,)

    def post(self, request):
        d = request.data

        def action(instant):
            commande = trouver(Commande.objects.all(), "Commande", numero=texte(d.get("commande"), "Commande"))
            brut = d.get("quantites") or {}
            if not isinstance(brut, dict):
                raise ErreurMetier("Quantités chargées illisibles.")
            quantites = {entier(k, "Ligne de commande"): entier(v, "Quantité chargée") for k, v in brut.items()}
            services.enregistrer_sortie(request.user, commande, quantites, date=instant)
            return f"Sortie de {commande.numero} enregistrée"

        return traiter(request, "sortie", action)


class CasseTerrain(APIView):
    """Casse de stockage ou de chargement (F-15, RG-06)."""

    permission_classes = [RoleTerrain]
    roles_requis = (MAGASINIER,)

    def post(self, request):
        d = request.data

        def action(instant):
            produit = trouver(Produit.objects.all(), "Produit", pk=entier(d.get("produit"), "Produit"))
            services.declarer_casse(
                request.user,
                produit,
                texte(d.get("type"), "Type de casse"),
                entier(d.get("quantite"), "Quantité cassée"),
                texte(d.get("motif"), "Motif"),
                date=instant,
            )
            return f"Casse de {produit.code} déclarée"

        return traiter(request, "casse", action)
