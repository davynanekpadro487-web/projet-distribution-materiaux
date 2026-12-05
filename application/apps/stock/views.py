"""Écrans du stock (F-14 à F-19), repris des maquettes Stock, Production-casse et Inventaire."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.core.horloge import aujourd_hui
from apps.core.models import Parametres
from apps.core.navigation import ECRANS
from apps.core.permissions import role_requis
from apps.core.roles import MAGASINIER
from apps.core.terrain import MESSAGE_DEJA_RECUE, DejaRecue, reussite, une_seule_fois
from apps.orders.models import STATUTS_RESERVANT, Commande

from . import services
from .forms import (
    JUSTIFICATIONS_INVENTAIRE,
    MOTIFS_CASSE_PRODUCTION,
    FormulaireCasse,
    FormulaireInventaire,
    FormulaireMouvementMatiere,
    FormulaireProduction,
)
from .models import MouvementStock, TypeMouvement


def _lignes_stock():
    lignes = []
    for produit in Produit.objects.filter(actif=True).order_by("code"):
        dernier = produit.mouvements.select_related("commande", "casse").order_by("-date", "-id").first()
        resa = (
            Commande.objects.filter(lignes__produit=produit, statut__in=STATUTS_RESERVANT, validee_le__isnull=False)
            .order_by("-validee_le")
            .first()
        )
        lignes.append(
            {
                "produit": produit,
                "etat": services.etat_du_stock(produit),
                "dernier": dernier,
                "reservation": resa if resa and (dernier is None or resa.validee_le > dernier.date) else None,
            }
        )
    return lignes


def _reference_mouvement(m):
    """« CMD-0012 · camion AB-1234-CI » pour une sortie, le motif sinon.

    En plusieurs tours, le camion du tour chargé à ce moment-là : le premier parti après la sortie (Q41).
    """
    if m.commande_id:
        livraisons = m.commande.livraisons.select_related("camion").filter(camion__isnull=False)
        livraison = (
            livraisons.filter(chargee_le__gte=m.date).order_by("chargee_le", "pk").first()
            or livraisons.order_by("pk").first()
        )
        return m.commande.numero + (f" · camion {livraison.camion.immatriculation}" if livraison else "")
    return m.motif


@require_GET
@role_requis(*ECRANS["stock"].roles)
def etat(request):
    """État du stock : disponible, réservé, seuil, jauge ; mouvements du jour (F-17, RG-01)."""
    lignes = _lignes_stock()
    jour = aujourd_hui()
    mouvements = (
        MouvementStock.objects.filter(date__date=jour)
        .select_related("produit", "auteur", "commande")
        .order_by("-date", "-id")
    )
    reserve_total = sum(ligne["etat"]["reserve"] for ligne in lignes if ligne["produit"].unite == "PIECE")
    commandes_reservantes = sorted({n for ligne in lignes for n, _ in ligne["etat"]["reservations"]})
    casse = services.casse_de_la_semaine()
    return render(
        request,
        "stock/etat.html",
        {
            "lignes": lignes,
            "sous_seuil": [ligne for ligne in lignes if ligne["etat"]["critique"]],
            "reserve_total": reserve_total,
            "commandes_reservantes": commandes_reservantes,
            "casse": casse,
            "mouvements": [{"m": m, "reference": _reference_mouvement(m)} for m in mouvements],
            "nb_productions": mouvements.filter(type=TypeMouvement.PRODUCTION).count(),
            "nb_sorties": mouvements.filter(type=TypeMouvement.SORTIE).count(),
            "magasinier": request.user.role == MAGASINIER,
        },
    )


@require_GET
@role_requis(*ECRANS["stock"].roles)
def historique(request, code):
    """Historique complet des mouvements d'un produit, avec le solde après chaque mouvement (F-19)."""
    produit = get_object_or_404(Produit, code=code)
    mouvements = list(produit.mouvements.select_related("auteur", "commande").order_by("date", "id"))
    solde, lignes = 0, []
    for m in mouvements:
        solde += m.quantite
        lignes.append({"m": m, "solde": solde, "reference": _reference_mouvement(m)})
    lignes.reverse()
    return render(
        request,
        "stock/historique.html",
        {
            "produit": produit,
            "etat": services.etat_du_stock(produit),
            "lignes": lignes,
            "casses": produit.casses.select_related("auteur").order_by("-date")[:20],
            "inventaires": produit.inventaires.select_related("utilisateur").order_by("-date")[:10],
        },
    )


@role_requis(*ECRANS["production-casse"].roles)
def production(request):
    """Production du jour et casse hors production (F-14, F-15, RG-05, RG-06)."""
    form_p = FormulaireProduction(request.POST if request.POST.get("action") == "production" else None)
    form_c = FormulaireCasse(
        request.POST if request.POST.get("action") == "casse" else None, initial={"type": "STOCKAGE"}
    )
    form_m = FormulaireMouvementMatiere(
        request.POST if request.POST.get("action") == "matiere" else None, initial={"sens": "ENTREE"}
    )
    if request.method == "POST":
        try:
            if request.POST.get("action") == "matiere" and form_m.is_valid():
                from apps.catalog.services import mouvement_matiere

                d = form_m.cleaned_data
                m = mouvement_matiere(request.user, d["matiere"], d["quantite"], d["sens"], d["motif"])
                messages.success(request, f"{m.designation} : stock {m.stock.normalize():f} {m.unite}.")
                return redirect("stock:production")
            if request.POST.get("action") == "production" and form_p.is_valid():
                d = form_p.cleaned_data
                services.enregistrer_production(
                    request.user, d["produit"], d["produite"], d["cassee"] or 0, d["motif_casse"]
                )
                conformes = d["produite"] - (d["cassee"] or 0)
                messages.success(
                    request, f"Production de {d['produit'].code} enregistrée : {conformes} entrent en stock."
                )
                return redirect("stock:production")
            if request.POST.get("action") == "casse" and form_c.is_valid():
                d = form_c.cleaned_data
                une_seule_fois(
                    request,
                    "casse",
                    lambda: services.declarer_casse(request.user, d["produit"], d["type"], d["quantite"], d["motif"]),
                )
                messages.success(request, f"Casse de {d['produit'].code} déclarée et sortie du stock.")
                return reussite(request, reverse("stock:production"))
        except DejaRecue:
            messages.info(request, MESSAGE_DEJA_RECUE)
            return reussite(request, reverse("stock:production"))
        except ErreurMetier as erreur:
            {"production": form_p, "casse": form_c, "matiere": form_m}.get(
                request.POST.get("action"), form_c
            ).add_error(None, str(erreur))
    from apps.catalog.models import MatierePremiere

    return render(
        request,
        "stock/production.html",
        {
            "form_p": form_p,
            "form_c": form_c,
            "form_m": form_m,
            "casse": services.casse_de_la_semaine(),
            "motifs_production": MOTIFS_CASSE_PRODUCTION,
            "matieres": MatierePremiere.objects.order_by("designation"),
        },
        status=400 if (form_p.errors or form_c.errors or form_m.errors) else 200,
    )


@role_requis(*ECRANS["inventaire"].roles)
def inventaire(request):
    """Inventaire tournant, sur mobile : un produit à la fois (F-18, RG-08)."""
    produits = list(Produit.objects.filter(actif=True).order_by("code"))
    jour = aujourd_hui()
    etats = []
    for p in produits:
        inv = services.inventaire_du_jour(p, jour)
        etats.append({"produit": p, "inventaire": inv})
    comptes = [e for e in etats if e["inventaire"] and e["inventaire"].valide]
    code = request.GET.get("produit") or request.POST.get("produit")
    courant = next((e for e in etats if e["produit"].code == code), None)
    if courant is None:
        courant = next((e for e in etats if not (e["inventaire"] and e["inventaire"].valide)), None)
    form = None
    if courant:
        produit = courant["produit"]
        brouillon = courant["inventaire"] if courant["inventaire"] and not courant["inventaire"].valide else None
        theorique = services.stock_physique(produit, jusqu_a=services.instant_du_comptage(produit))
        initial = (
            {
                "qte_comptee": brouillon.qte_comptee,
                "justification": brouillon.justification,
                "commentaire": brouillon.commentaire,
            }
            if brouillon
            else {}
        )
        form = FormulaireInventaire(request.POST or None, initial=initial, theorique=theorique)
        if request.method == "POST" and form.is_valid():
            d = form.cleaned_data
            try:
                inv = services.valider_inventaire(
                    request.user, produit, d["qte_comptee"], d["justification"], d["commentaire"]
                )
            except ErreurMetier as erreur:
                form.add_error(None, str(erreur))
            else:
                messages.success(
                    request,
                    f"{produit.code} compté"
                    + (
                        " sans écart."
                        if not inv.ecart
                        else f" : ajustement de {inv.ecart:+d} enregistré.".replace("-", "−")
                    ),
                )
                return redirect("stock:inventaire")
        courant.update({"theorique": theorique, "etat": services.etat_du_stock(produit), "form": form})
    return render(
        request,
        "stock/inventaire.html",
        {
            "etats": etats,
            "nb_comptes": len(comptes),
            "nb_produits": len(produits),
            "pct": round(len(comptes) * 100 / len(produits)) if produits else 0,
            "courant": courant,
            "seuil": Parametres.courants().seuil_ecart_inventaire,
            "justifications": JUSTIFICATIONS_INVENTAIRE,
        },
        status=400 if form is not None and form.errors else 200,
    )


@role_requis(*ECRANS["sorties"].roles)
def sorties(request):
    """Sorties au chargement, rattachées à une commande validée (F-16, RG-10)."""
    a_charger = (
        Commande.objects.filter(statut__in=STATUTS_RESERVANT)
        .select_related("client")
        .prefetch_related("livraisons__camion")
        .order_by("validee_le", "numero")
    )
    from apps.deliveries.services import prochain_tour, retraits_a_remettre

    numero = request.GET.get("commande") or request.POST.get("commande")
    commande = get_object_or_404(a_charger, numero=numero) if numero else None
    commandes = list(a_charger)
    for c in commandes:
        # Plusieurs tours (Q41) : le prochain tour à charger, sinon la première livraison prévue.
        c.tour_affiche = prochain_tour(c)[0] or next(iter(c.livraisons.all()), None)
    lignes, erreur, tour = [], None, None
    if commande:
        if request.method == "POST":
            quantites = {}
            for ligne, _sorti, _reste in services.a_charger(commande):
                brut = (request.POST.get(f"ligne-{ligne.pk}") or "0").replace(" ", "").replace(" ", "")
                quantites[ligne.pk] = int(brut) if brut.lstrip("-").isdigit() else 0
            try:
                une_seule_fois(
                    request, "sortie", lambda: services.enregistrer_sortie(request.user, commande, quantites)
                )
            except DejaRecue:
                messages.info(request, MESSAGE_DEJA_RECUE)
                return reussite(request, reverse("stock:sorties"))
            except ErreurMetier as e:
                erreur = str(e)
            else:
                commande.refresh_from_db()
                messages.success(
                    request, f"Sortie de {commande.numero} enregistrée : commande « {commande.get_statut_display()} »."
                )
                return reussite(request, reverse("stock:sorties"))
        tour, pour_le_tour = prochain_tour(commande)
        lignes = [
            {
                "ligne": ligne,
                "sorti": s,
                "reste": r,
                "tour": min(r, pour_le_tour.get(ligne.pk, 0)) if tour else None,
                "physique": services.stock_physique(ligne.produit),
                "saisi": request.POST.get(f"ligne-{ligne.pk}", min(r, pour_le_tour.get(ligne.pk, 0)) if tour else r),
            }
            for ligne, s, r in services.a_charger(commande)
        ]
    return render(
        request,
        "stock/sorties.html",
        {
            "a_charger": commandes,
            "retraits": list(retraits_a_remettre()),
            "commande": commande,
            "tour": tour,
            "plusieurs_tours": tour is not None and commande.livraisons.count() > 1,
            "lignes": lignes,
            "erreur": erreur,
        },
        status=400 if erreur else 200,
    )
