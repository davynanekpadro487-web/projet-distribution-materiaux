"""Points d'entrée JSON du chauffeur, appelés par la file d'attente hors ligne (NF-06, F-38, F-42)."""

import base64
import binascii

from django.core.files.base import ContentFile
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.roles import CHAUFFEUR, MAGASINIER
from apps.core.terrain import RoleTerrain, cle, entier, texte, traiter, trouver
from apps.payments.services import enregistrer_encaissement

from . import services
from .models import Livraison


class Etat(APIView):
    """Session ouverte ? Renvoie un jeton CSRF à jour et l'heure du serveur.

    Le téléphone s'en sert pour recaler son horloge : une saisie hors ligne est datée à l'heure
    du serveur au moment où elle a été faite, même si l'heure du téléphone est fausse.
    """

    permission_classes = [RoleTerrain]
    roles_requis = (CHAUFFEUR, MAGASINIER)

    def get(self, request):
        return Response(
            {
                "connecte": True,
                "csrf": get_token(request),
                "utilisateur": request.user.username,
                "maintenant": maintenant().isoformat(),
            }
        )


def _photo(donnees_url):
    """Photo du bon signé reçue en data URL (RG-12)."""
    if not donnees_url:
        return None
    entete, _, brut = donnees_url.partition(",")
    if not entete.startswith("data:image/"):
        raise ErreurMetier("Photo illisible.")
    try:
        contenu = base64.b64decode(brut, validate=True)
    except (binascii.Error, ValueError):
        raise ErreurMetier("Photo illisible.") from None
    extension = "png" if "png" in entete else "jpg"
    return ContentFile(contenu, name=f"preuve.{extension}")


def _quantites(lignes):
    """{id de ligne : (quantité livrée, motif d'écart)} lu dans la saisie (audit A3)."""
    if not isinstance(lignes, list) or not all(isinstance(ligne, dict) for ligne in lignes):
        raise ErreurMetier("Quantités livrées illisibles.")
    return {
        entier(ligne.get("id"), "Ligne de livraison"): (
            entier(ligne.get("qte_livree"), "Quantité livrée"),
            texte(ligne.get("motif"), "Motif d'écart"),
        )
        for ligne in lignes
    }


def _encaissement(brut):
    """Encaissement joint à la confirmation, lu dans la saisie (audit A3)."""
    if not brut:
        return None
    if not isinstance(brut, dict):
        raise ErreurMetier("Encaissement illisible.")
    return {
        "montant": entier(brut.get("montant"), "Montant de l'encaissement"),
        "canal": texte(brut.get("canal"), "Mode de paiement"),
        "reference": texte(brut.get("reference"), "Référence de la transaction"),
        "uuid_client": cle(brut.get("uuid_client"), "Identifiant de l'encaissement"),
    }


class ConfirmationLivraison(APIView):
    """Confirmation d'une livraison saisie sur place, avec preuve et encaissement (F-38, F-42, RG-12)."""

    permission_classes = [RoleTerrain]
    roles_requis = (CHAUFFEUR,)

    def post(self, request, uuid_livraison):
        livraison = get_object_or_404(Livraison, uuid_client=uuid_livraison)
        d = request.data

        def action(instant):
            services.confirmer_livraison(
                request.user,
                livraison,
                _quantites(d.get("lignes", [])),
                texte(d.get("nom_receptionnaire"), "Nom de la personne qui réceptionne"),
                signature=texte(d.get("signature"), "Signature"),
                photo=_photo(texte(d.get("photo"), "Photo")),
                encaissement=_encaissement(d.get("encaissement")),
                instant=instant,
            )
            return f"Livraison de {livraison.commande.numero} confirmée"

        return traiter(request, "confirmation_livraison", action)


class EncaissementTerrain(APIView):
    """Encaissement enregistré après la livraison (F-42)."""

    permission_classes = [RoleTerrain]
    roles_requis = (CHAUFFEUR,)

    def post(self, request):
        d = request.data

        def action(instant):
            livraison = trouver(
                Livraison.objects.select_related("commande"),
                "Livraison",
                uuid_client=cle(d.get("livraison"), "Livraison"),
            )
            enregistrer_encaissement(
                request.user,
                livraison,
                entier(d.get("montant"), "Montant"),
                texte(d.get("canal"), "Mode de paiement"),
                texte(d.get("reference"), "Référence de la transaction"),
                cle(d.get("uuid_client"), "Identifiant de l'encaissement"),
                date=instant,
            )
            return f"Encaissement de {livraison.commande.numero} enregistré"

        return traiter(request, "encaissement", action)


class IncidentTerrain(APIView):
    """Incident de livraison signalé sur place (F-40), éventuellement hors ligne."""

    permission_classes = [RoleTerrain]
    roles_requis = (CHAUFFEUR,)

    def post(self, request, uuid_livraison):
        livraison = get_object_or_404(Livraison, uuid_client=uuid_livraison)
        d = request.data

        def action(instant):
            services.signaler_incident(
                request.user,
                livraison,
                texte(d.get("nature"), "Type d'incident"),
                texte(d.get("note"), "Précision", 150),
                instant=instant,
            )
            return f"Incident signalé sur {livraison.commande.numero}"

        return traiter(request, "incident", action)
