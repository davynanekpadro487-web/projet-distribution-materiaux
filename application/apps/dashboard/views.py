"""Tableau de bord du gérant (F-47, F-48), repris de maquettes/html/Tableau-de-bord.html."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.core.navigation import ECRANS
from apps.core.permissions import role_requis
from apps.orders.models import Commande
from apps.payments.models import Encaissement
from apps.payments.services import liste_de_relance
from apps.stock.services import etat_du_stock

from . import services


@require_GET
@role_requis(*ECRANS["tableau-de-bord"].roles)
def accueil(request):
    periode = request.GET.get("periode", "jour")
    periode = periode if periode in services.PERIODES else "jour"
    alertes = services.alertes()
    relances = [c for c in liste_de_relance() if c.retard > 0]
    relances.sort(key=lambda c: -c.retard)
    return render(
        request,
        "dashboard/accueil.html",
        {
            "indicateurs": services.indicateurs(periode),
            "periodes": services.PERIODES.items(),
            "periode": periode,
            "alertes": alertes,
            "dernieres": Commande.objects.select_related("client").order_by("-date")[:5],
            "relances": relances[:3],
            "stock": [
                {"produit": p, "etat": etat_du_stock(p)} for p in Produit.objects.filter(actif=True).order_by("code")
            ],
        },
    )


@role_requis(*ECRANS["tableau-de-bord"].roles)
def ecart(request, pk):
    """Examen d'un écart d'encaissement par le gérant, puis résolution motivée (RG-16)."""
    encaissement = get_object_or_404(
        Encaissement.objects.select_related("chauffeur", "livraison__commande__client", "confirme_par", "facture"),
        pk=pk,
    )
    if request.method == "POST":
        try:
            services.resoudre_ecart(request.user, encaissement, request.POST.get("explication", ""))
        except ErreurMetier as erreur:
            messages.error(request, str(erreur))
        else:
            messages.success(request, "Écart résolu. L'explication est au journal des actions.")
            return redirect("dashboard:accueil")
    from apps.core.models import JournalAction

    historique = (
        JournalAction.objects.filter(objet=encaissement.livraison.commande.numero).order_by("-date")
        if encaissement.livraison_id
        else []
    )
    return render(request, "dashboard/ecart.html", {"e": encaissement, "historique": historique})


def _mois_demande(request):
    from apps.core.horloge import aujourd_hui

    jour = aujourd_hui()
    brut = request.GET.get("mois", "")
    try:
        annee, mois = (int(x) for x in brut.split("-"))
        if not 1 <= mois <= 12:
            raise ValueError
    except ValueError:
        annee, mois = jour.year, jour.month
    return annee, mois


@require_GET
@role_requis(*ECRANS["rapports"].roles)
def rapports(request):
    """Rapport mensuel : ventes par produit et par client, encaissements, casse, évolution (F-49, F-50)."""
    from .rapports import mois_precedent, rapport_mensuel

    annee, mois = _mois_demande(request)
    rapport = rapport_mensuel(annee, mois)
    precedent = mois_precedent(annee, mois)
    rapport["precedent"] = f"{precedent[0]}-{precedent[1]:02d}"
    rapport["cle"] = f"{annee}-{mois:02d}"
    if request.GET.get("format") == "pdf":
        from apps.core.pdf import rendre_pdf

        return rendre_pdf(
            request, "documents/rapport.html", {"r": rapport}, f"rapport-{rapport['cle']}.pdf", telechargement=True
        )
    if request.GET.get("format") == "csv":
        import csv

        from django.http import HttpResponse

        reponse = HttpResponse(content_type="text/csv; charset=utf-8")
        reponse["Content-Disposition"] = f'attachment; filename="ventes-{rapport["cle"]}.csv"'
        reponse.write("\ufeff")
        ecrivain = csv.writer(reponse, delimiter=";")
        ecrivain.writerow(["Produit", "Désignation", "Quantité livrée", "Unité", "Montant facturé (FCFA)"])
        for p in rapport["produits"]:
            ecrivain.writerow([p["code"], p["designation"], p["quantite"], p["unite"], p["montant"]])
        ecrivain.writerow([])
        ecrivain.writerow(["Client", "Factures", "Montant facturé (FCFA)"])
        for c in rapport["clients"]:
            ecrivain.writerow([c["nom"], c["factures"], c["montant"]])
        return reponse
    return render(request, "dashboard/rapports.html", {"r": rapport})
