"""Devis (F-26, RG-20), repris de maquettes/html/Devis-DEV-0008.html."""

from django import forms
from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.clients.models import Client
from apps.clients.services import encours, encours_engage
from apps.core.exceptions import ErreurMetier
from apps.core.forms import FormulaireAykan
from apps.core.horloge import aujourd_hui
from apps.core.models import JournalAction
from apps.core.navigation import ECRANS
from apps.core.permissions import role_requis
from apps.core.roles import COMMERCIAL
from apps.payments.models import Creance
from apps.stock.services import stock_disponible

from . import services
from .forms import ChoixClient, LignesFormSet, lignes_saisies
from .models import Devis, LigneCommande, ModeReception, ModeReglement, StatutCommande

ROLES = ECRANS["devis"].roles


class FormulaireDevis(FormulaireAykan):
    client = ChoixClient(
        label="Client", queryset=Client.objects.order_by("nom_raison"), empty_label="Choisir un client"
    )


class FormulaireTransformation(FormulaireAykan):
    mode_reception = forms.ChoiceField(label="Réception", choices=ModeReception.choices, widget=forms.RadioSelect)
    mode_reglement = forms.ChoiceField(label="Paiement", choices=ModeReglement.choices, widget=forms.RadioSelect)
    date_souhaitee = forms.DateField(
        label="Date souhaitée", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )


@require_GET
@role_requis(*ROLES)
def liste(request):
    """Liste des devis (F-26). Lecture seule : l'expiration se fait la nuit (RG-20, ``taches_du_jour``)."""
    tous = Devis.objects.select_related("client", "commande").order_by("-date", "-numero")
    return render(request, "orders/devis_liste.html", {"devis": tous, "jour": aujourd_hui()})


@role_requis(*ROLES)
def nouveau(request):
    """Nouveau devis : prix calculés en direct, valable le nombre de jours paramétré (F-26, RG-21)."""
    form = FormulaireDevis(request.POST or None)
    formset = LignesFormSet(request.POST or None, prefix="ligne")
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        try:
            devis = services.creer_devis(request.user, form.cleaned_data["client"], lignes_saisies(formset))
        except ErreurMetier as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(request, f"{devis.numero} établi, valable jusqu'au {devis.date_validite:%d/%m}.")
            return redirect("orders:devis_detail", devis.numero)
    from .views import _apercu_depuis_post

    apercu = _apercu_depuis_post(form, formset) if request.method == "POST" else {"details": [], "total": 0}
    return render(
        request,
        "orders/devis_saisie.html",
        {"form": form, "formset": formset, "apercu": apercu},
        status=400 if form.errors or formset.total_error_count() else 200,
    )


def _indications(devis):
    """« Avant de transformer » : validité, stock indicatif, crédit en différé (maquette DEV-0008)."""
    stock = []
    for ligne in devis.lignes.select_related("produit"):
        en_attente = LigneCommande.objects.filter(
            produit=ligne.produit, commande__statut=StatutCommande.EN_ATTENTE
        ).select_related("commande")
        stock.append(
            {
                "l": ligne,
                "disponible": stock_disponible(ligne.produit),
                "attente": en_attente.aggregate(t=Sum("quantite"))["t"] or 0,
                "commandes": sorted({x.commande.numero for x in en_attente}),
            }
        )
    actuel = encours_engage(devis.client)  # RG-15, Q59
    return {
        "jours_restants": (devis.date_validite - aujourd_hui()).days,
        "stock": stock,
        "credit": {
            "encours": actuel,
            "apres": actuel + devis.total,
            "plafond": devis.client.plafond_credit,
            "depasse": actuel + devis.total > devis.client.plafond_credit,
        },
    }


@require_GET
@role_requis(*ROLES)
def detail(request, numero):
    """Fiche d'un devis (F-26, F-27). Lecture seule : le statut affiché est ``statut_du_jour`` (RG-20)."""
    devis = get_object_or_404(Devis.objects.select_related("client", "commande"), numero=numero)
    lignes = [
        {
            "l": ligne,
            "palettes": -(-ligne.quantite // ligne.produit.qte_par_palette),
            "palier": ligne.prix_palier < ligne.prix_unitaire,
            "catalogue": ligne.quantite * ligne.prix_unitaire,
            "baisse_palier": ligne.prix_palier - ligne.prix_unitaire,
            "baisse_remise": ligne.prix - ligne.prix_palier,
        }
        for ligne in devis.lignes.select_related("produit").prefetch_related("produit__paliers")
    ]
    catalogue = sum(x["catalogue"] for x in lignes)
    apres_paliers = sum(x["l"].quantite * x["l"].prix_palier for x in lignes)
    echu = Creance.objects.filter(client=devis.client, montant_du__gt=0, echeance__lt=aujourd_hui())
    return render(
        request,
        "orders/devis_detail.html",
        {
            "devis": devis,
            "lignes": lignes,
            "catalogue": catalogue,
            "paliers": apres_paliers - catalogue,
            "remise": devis.total - apres_paliers,
            "palettes": sum(x["palettes"] for x in lignes),
            "valable": services.devis_valable(devis),
            "reeditions": services.reeditions(devis),
            "indications": _indications(devis),
            "historique": JournalAction.objects.filter(objet=devis.numero)
            .select_related("utilisateur")
            .order_by("-date"),
            "autres": Devis.objects.exclude(pk=devis.pk).select_related("client", "commande").order_by("-date")[:5],
            "client_echu": echu.aggregate(t=Sum("montant_du"))["t"] or 0,
            "client_retard": max((c.retard for c in echu), default=0),
            "client_encours": encours(devis.client),
            "form_transformation": FormulaireTransformation(
                initial={"mode_reception": "LIVRAISON", "mode_reglement": "A_LA_LIVRAISON"}
            ),
            "commercial": request.user.role == COMMERCIAL,
        },
    )


@require_POST
@role_requis(COMMERCIAL)
def transformer(request, numero):
    devis = get_object_or_404(Devis, numero=numero)
    form = FormulaireTransformation(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisissez le mode de réception et le paiement.")
        return redirect("orders:devis_detail", numero)
    try:
        commande = services.transformer_devis(request.user, devis, **form.cleaned_data)
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
        return redirect("orders:devis_detail", numero)
    messages.success(
        request, f"{numero} transformé en {commande.numero}, aux prix du devis. Validez-la quand le client confirme."
    )
    return redirect("orders:detail", commande.numero)


@require_POST
@role_requis(COMMERCIAL)
def reediter(request, numero):
    devis = get_object_or_404(Devis, numero=numero)
    try:
        # Nombre de rééditions que la fiche affichait : un double clic n'en crée pas deux (audit B9, Q66).
        vues = int(request.POST.get("reeditions_vues", ""))
    except ValueError:
        messages.error(request, f"Rechargez la fiche de {numero}, puis rééditez-le.")
        return redirect("orders:devis_detail", numero)
    try:
        nouveau_devis = services.reediter_devis(request.user, devis, reeditions_vues=vues)
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
        return redirect("orders:devis_detail", numero)
    messages.success(request, f"{numero} réédité au prix courant : {nouveau_devis.numero}.")
    return redirect("orders:devis_detail", nouveau_devis.numero)


@require_GET
@role_requis(*ROLES)
def pdf(request, numero):
    from apps.core.pdf import rendre_pdf

    devis = get_object_or_404(Devis.objects.select_related("client"), numero=numero)
    lignes = [
        {"l": ligne, "palettes": -(-ligne.quantite // ligne.produit.qte_par_palette)}
        for ligne in devis.lignes.select_related("produit")
    ]
    catalogue = sum(x["l"].quantite * x["l"].prix_unitaire for x in lignes)
    apres_paliers = sum(x["l"].quantite * x["l"].prix_palier for x in lignes)
    return rendre_pdf(
        request,
        "documents/devis.html",
        {
            "devis": devis,
            "lignes": lignes,
            "catalogue": catalogue,
            "paliers": apres_paliers - catalogue,
            "remise": devis.total - apres_paliers,
        },
        f"{devis.numero}.pdf",
    )
