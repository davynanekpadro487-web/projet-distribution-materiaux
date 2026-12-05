"""Rapport mensuel exportable et statistiques (F-49, F-50)."""

from calendar import monthrange
from collections import defaultdict
from datetime import date

from django.db.models import Sum
from django.db.models.functions import Coalesce

from apps.payments.models import Encaissement, Facture
from apps.stock.services import casse_entre

MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]


def bornes_mois(annee, mois):
    return date(annee, mois, 1), date(annee, mois, monthrange(annee, mois)[1])


def mois_precedent(annee, mois, n=1):
    total = annee * 12 + (mois - 1) - n
    return total // 12, total % 12 + 1


def _quantites_facturees(facture):
    """Quantités livrées par ligne de commande, tous tours confirmés (sinon la quantité commandée) (Q41)."""
    from apps.deliveries.services import quantites_livrees

    livrees = quantites_livrees(facture.commande)
    for ligne in facture.commande.lignes.select_related("produit"):
        yield ligne, livrees.get(ligne.pk, ligne.quantite)


def rapport_mensuel(annee, mois):
    """Ventes facturées par produit et par client, encaissements par canal, casse, évolution sur 6 mois."""
    debut, fin = bornes_mois(annee, mois)
    factures = Facture.objects.filter(date__gte=debut, date__lte=fin, commande__isnull=False).select_related(
        "client", "commande"
    )
    par_produit = defaultdict(lambda: {"quantite": 0, "montant": 0})
    par_client = defaultdict(lambda: {"montant": 0, "factures": 0})
    for f in factures:
        par_client[f.client.nom_raison]["montant"] += f.montant
        par_client[f.client.nom_raison]["factures"] += 1
        for ligne, quantite in _quantites_facturees(f):
            cle = (ligne.produit.code, ligne.produit.designation, ligne.produit.get_unite_display())
            par_produit[cle]["quantite"] += quantite
            par_produit[cle]["montant"] += quantite * ligne.prix_applique
    total = sum(f.montant for f in factures)
    encaissements = (
        Encaissement.objects.filter(confirme=True, date__date__gte=debut, date__date__lte=fin)
        .values("canal")
        .annotate(t=Sum("montant"))
        .order_by("-t")
    )
    libelles = dict(Encaissement._meta.get_field("canal").choices)
    evolution = []
    for i in range(5, -1, -1):
        a, m = mois_precedent(annee, mois, i)
        d, f = bornes_mois(a, m)
        evolution.append(
            {
                "mois": f"{MOIS_COURTS[m - 1]} {a}",
                "montant": int(
                    Facture.objects.filter(date__gte=d, date__lte=f, commande__isnull=False).aggregate(
                        t=Coalesce(Sum("montant"), 0)
                    )["t"]
                ),
            }
        )
    plus_haut = max((e["montant"] for e in evolution), default=0) or 1
    for e in evolution:
        e["pct"] = round(e["montant"] * 100 / plus_haut)
    return {
        "annee": annee,
        "mois": mois,
        "libelle": f"{MOIS[mois - 1]} {annee}",
        "debut": debut,
        "fin": fin,
        "total": total,
        "nb_factures": factures.count(),
        "produits": sorted(
            ({"code": k[0], "designation": k[1], "unite": k[2], **v} for k, v in par_produit.items()),
            key=lambda x: -x["montant"],
        ),
        "clients": sorted(({"nom": k, **v} for k, v in par_client.items()), key=lambda x: -x["montant"]),
        "encaissements": [
            {"canal": libelles.get(e["canal"]) or "Non précisé", "montant": e["t"]} for e in encaissements
        ],
        "total_encaisse": sum(e["t"] for e in encaissements),
        "casse": casse_entre(debut, fin),
        "evolution": evolution,
    }
