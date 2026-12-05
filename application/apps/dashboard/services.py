"""Tableau de bord du gérant et alertes, calculés à partir des données (F-47, F-48, RG-08, RG-15, RG-16, RG-19).

Aucun indicateur ni aucune alerte n'est stocké : tout se recalcule à chaque lecture.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.catalog.models import Produit
from apps.clients.services import encours_engage
from apps.core.exceptions import ErreurMetier
from apps.core.horloge import aujourd_hui
from apps.core.models import Action, Parametres
from apps.core.permissions import a_un_role
from apps.core.roles import GERANT
from apps.core.services import journaliser
from apps.core.templatetags.typo import fcfa
from apps.orders.models import STATUTS_EN_COURS, Commande, ModeReglement, StatutCommande
from apps.payments.models import Creance, Encaissement, Facture
from apps.payments.services import livrees_non_encaissees, reste_du
from apps.stock.models import Inventaire
from apps.stock.services import casse_entre, debut_de_semaine, stock_disponible


@dataclass
class Alerte:
    # ecart_encaissement, encaissement_non_confirme, livraison_non_encaissee, accord_credit, creances_echues,
    # ecart_inventaire, stock_minimal, matiere_minimale, casse_anormale
    type: str
    gravite: str  # danger ou attention
    titre: str
    objet: object
    valeurs: dict


def alertes():
    """Alertes en cours, de la plus grave à la moins grave (F-48)."""
    resultat = []

    for enc in Encaissement.objects.filter(
        confirme=True, ecart_resolu=False, montant_remis__isnull=False
    ).select_related("chauffeur", "livraison__commande"):
        if enc.montant_remis != enc.montant:
            resultat.append(
                Alerte(
                    "ecart_encaissement",
                    "danger",
                    "Écart d'encaissement",
                    enc,
                    {"declare": enc.montant, "remis": enc.montant_remis},
                )
            )

    for enc in Encaissement.objects.filter(confirme=False, livraison__isnull=False, date__date__lt=aujourd_hui()):
        resultat.append(
            Alerte(
                "encaissement_non_confirme",
                "danger",
                "Encaissement non confirmé",
                enc,
                {"declare": enc.montant, "date": enc.date},
            )
        )

    for livraison in livrees_non_encaissees():
        # Livrée, payable à la livraison, rien d'encaissé ni de passé en créance (audit N1).
        resultat.append(
            Alerte(
                "livraison_non_encaissee",
                "danger",
                "Livrée, non encaissée",
                livraison,
                {"du": reste_du(livraison.commande.facture), "date": timezone.localdate(livraison.confirmee_le)},
            )
        )

    for commande in Commande.objects.filter(
        statut=StatutCommande.EN_ATTENTE,
        mode_reglement=ModeReglement.DIFFERE,
        accord_demande_le__isnull=False,
        accord_credit_le__isnull=True,
    ).select_related("client"):
        encours_apres = encours_engage(commande.client, sauf=commande) + commande.total
        resultat.append(
            Alerte(
                "accord_credit",
                "attention",
                "Accord de crédit demandé",
                commande,
                {"encours": encours_apres, "plafond": commande.client.plafond_credit},
            )
        )

    # F-48 range les créances échues parmi les alertes : une ligne les résume, en plus de l'indicateur (Q68).
    echues = list(Creance.objects.filter(montant_du__gt=0, echeance__lt=aujourd_hui()).select_related("client"))
    if echues:
        plus_ancienne = min(echues, key=lambda c: (c.echeance, c.pk))
        resultat.append(
            Alerte(
                "creances_echues",
                "attention",
                "Créances échues",
                plus_ancienne,
                {
                    "montant": sum(c.montant_du for c in echues),
                    "societes": len({c.client_id for c in echues}),
                    "retard": plus_ancienne.retard,
                },
            )
        )

    seuil = Parametres.courants().seuil_ecart_inventaire
    recents = aujourd_hui() - timedelta(days=7)
    for inv in (
        Inventaire.objects.filter(valide=True, date__date__gte=recents).exclude(ecart=0).select_related("produit")
    ):
        if inv.qte_theorique and abs(inv.ecart) * 100 / inv.qte_theorique > seuil:
            resultat.append(
                Alerte(
                    "ecart_inventaire",
                    "attention",
                    "Écart d'inventaire",
                    inv,
                    {"ecart": inv.ecart, "pourcent": inv.ecart_pourcent},
                )
            )

    for produit in Produit.objects.filter(actif=True):
        dispo = stock_disponible(produit)
        if dispo < produit.seuil_min:
            resultat.append(
                Alerte(
                    "stock_minimal",
                    "attention",
                    "Stock minimal atteint",
                    produit,
                    {"disponible": dispo, "seuil": produit.seuil_min},
                )
            )

    from apps.catalog.models import MatierePremiere

    for matiere in MatierePremiere.objects.all():
        if matiere.stock < matiere.seuil_min:
            resultat.append(
                Alerte(
                    "matiere_minimale",
                    "attention",
                    "Matière première sous le seuil",
                    matiere,
                    {"stock": matiere.stock, "seuil": matiere.seuil_min},
                )
            )

    casse = casse_anormale()
    if casse:
        resultat.append(Alerte("casse_anormale", "attention", "Casse anormale", None, casse))
    return resultat


def casse_anormale(jour=None):
    """Casse de la semaine nettement au-dessus de la semaine précédente (F-48).

    Anormale : au moins une fois et demie le taux précédent, et un point de plus. Sans semaine
    précédente connue, pas de comparaison possible, donc pas d'alerte.
    """
    jour = jour or aujourd_hui()
    debut = debut_de_semaine(jour)
    actuelle = casse_entre(debut, jour)
    precedente = casse_entre(debut - timedelta(days=7), debut - timedelta(days=1))
    if actuelle["taux"] is None or precedente["taux"] is None:
        return None
    if actuelle["taux"] >= max(precedente["taux"] * 1.5, precedente["taux"] + 1):
        return {"taux": actuelle["taux"], "precedent": precedente["taux"], "casse": actuelle["casse"]}
    return None


# ---------------------------------------------------------------- indicateurs (F-47)

PERIODES = {"jour": "Aujourd'hui", "semaine": "Semaine", "mois": "Mois"}


def bornes(periode, jour=None):
    """(début, fin) de la période et de la période précédente, fin incluse."""
    jour = jour or aujourd_hui()
    if periode == "semaine":
        debut = debut_de_semaine(jour)
        return (debut, jour), (debut - timedelta(days=7), jour - timedelta(days=7))
    if periode == "mois":
        debut = jour.replace(day=1)
        fin_prec = debut - timedelta(days=1)
        jour_prec = fin_prec.replace(day=min(jour.day, monthrange(fin_prec.year, fin_prec.month)[1]))
        return (debut, jour), (fin_prec.replace(day=1), jour_prec)
    return (jour, jour), (jour - timedelta(days=1), jour - timedelta(days=1))


def ventes(debut, fin):
    """Ventes = montants facturés à la livraison sur la période (RG-23)."""
    return int(
        Facture.objects.filter(date__gte=debut, date__lte=fin, commande__isnull=False).aggregate(
            t=Coalesce(Sum("montant"), 0)
        )["t"]
    )


def tendance(actuel, precedent):
    if not precedent:
        return None
    return round((actuel - precedent) * 100 / precedent)


def indicateurs(periode="jour", jour=None):
    """Indicateurs du tableau de bord pour la période choisie (F-47)."""
    (debut, fin), (debut_p, fin_p) = bornes(periode, jour)
    v, v_prec = ventes(debut, fin), ventes(debut_p, fin_p)
    en_cours = Commande.objects.filter(statut__in=STATUTS_EN_COURS)
    jour = jour or aujourd_hui()
    echues = Creance.objects.filter(montant_du__gt=0, echeance__lt=jour)
    casse, casse_prec = casse_entre(debut, fin), casse_entre(debut_p, fin_p)
    return {
        "periode": periode,
        "libelle": PERIODES[periode],
        "ventes": v,
        "ventes_precedentes": v_prec,
        "tendance_ventes": tendance(v, v_prec),
        "nb_en_cours": en_cours.count(),
        "nb_a_valider": en_cours.filter(statut=StatutCommande.EN_ATTENTE).count(),
        "nb_accords": en_cours.filter(accord_demande_le__isnull=False, accord_credit_le__isnull=True).count(),
        "echu": int(echues.aggregate(t=Coalesce(Sum("montant_du"), 0))["t"]),
        "nb_societes_echues": echues.values("client").distinct().count(),
        "casse": casse,
        "casse_precedente": casse_prec,
        "ecart_casse": (
            round(casse["taux"] - casse_prec["taux"], 1)
            if casse["taux"] is not None and casse_prec["taux"] is not None
            else None
        ),
    }


@transaction.atomic
def resoudre_ecart(par, encaissement, explication):
    """Le gérant clôt l'examen d'un écart d'encaissement, avec son explication (RG-16)."""
    if not a_un_role(par, GERANT):
        raise ErreurMetier("Seul le gérant résout un écart d'encaissement (RG-16).")
    encaissement = Encaissement.objects.select_for_update().get(pk=encaissement.pk)
    if (
        encaissement.ecart_resolu
        or encaissement.montant_remis is None
        or encaissement.montant_remis == encaissement.montant
    ):
        raise ErreurMetier("Il n'y a pas d'écart ouvert sur cet encaissement.")
    if not explication.strip():
        raise ErreurMetier("Expliquez comment l'écart est réglé : elle reste au journal.")
    encaissement.ecart_resolu = True
    encaissement.save(update_fields=["ecart_resolu"])
    numero = encaissement.livraison.commande.numero if encaissement.livraison_id else ""
    journaliser(
        par,
        Action.CORRECTION,
        objet=numero,
        detail=f"Écart de {fcfa(encaissement.montant - encaissement.montant_remis)} résolu : {explication.strip()}",
    )
    return encaissement
