"""Rapprochement des encaissements (F-43), créances et relances (F-44 à F-46), factures (F-33)."""

import csv
from itertools import groupby

from django import forms
from django.contrib import messages
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.clients.models import Client
from apps.clients.services import encours
from apps.core.choix import CanalPaiement
from apps.core.exceptions import ErreurMetier
from apps.core.forms import EntierLisibleField, FormulaireAykan
from apps.core.horloge import aujourd_hui
from apps.core.models import Parametres
from apps.core.navigation import ECRANS
from apps.core.permissions import connexion_requise, refus_document, role_requis
from apps.core.roles import COMMERCIAL
from apps.core.templatetags.typo import fcfa
from apps.deliveries.models import Livraison

from . import services
from .models import CanalRelance, Creance, Encaissement, Facture

# ---------------------------------------------------------------- rapprochement (commercial)


@role_requis(*ECRANS["encaissements"].roles)
def encaissements(request):
    """Rapprochement quotidien : déclaré par le chauffeur, remis au bureau, écart (F-43, RG-16)."""
    if request.method == "POST":
        encaissement = get_object_or_404(Encaissement, pk=request.POST.get("encaissement"), confirme=False)
        brut = (request.POST.get("remis") or "").replace(" ", "").replace(" ", "").replace(" ", "")
        try:
            if not brut.isdigit():
                raise ErreurMetier("Saisissez le montant remis au bureau.")
            services.confirmer_encaissement(request.user, encaissement, int(brut))
        except ErreurMetier as erreur:
            messages.error(request, str(erreur))
        else:
            ecart = encaissement.montant - int(brut)
            if ecart:
                messages.warning(request, f"Écart de {abs(ecart)} FCFA enregistré : le gérant est alerté (RG-16).")
            else:
                messages.success(request, "Encaissement confirmé.")
        return redirect("payments:encaissements")
    jour = aujourd_hui()
    a_confirmer = (
        Encaissement.objects.filter(confirme=False, livraison__isnull=False)
        .select_related("chauffeur", "livraison__commande__client")
        .order_by("chauffeur__nom", "date")
    )
    groupes = [
        {"chauffeur": c, "lignes": list(lignes)} for c, lignes in groupby(a_confirmer, key=lambda e: e.chauffeur)
    ]
    for g in groupes:
        g["total"] = sum(e.montant for e in g["lignes"])
        g["especes"] = sum(e.montant for e in g["lignes"] if e.canal == "ESPECES")
    confirmes = Encaissement.objects.filter(
        confirme=True, confirme_le__date=jour, livraison__isnull=False
    ).select_related("chauffeur", "livraison__commande__client")
    ecarts = [
        e
        for e in Encaissement.objects.filter(
            confirme=True, ecart_resolu=False, montant_remis__isnull=False
        ).select_related("chauffeur", "livraison__commande")
        if e.montant != e.montant_remis
    ]
    return render(
        request,
        "payments/encaissements.html",
        {
            "groupes": groupes,
            "total_a_confirmer": sum(g["total"] for g in groupes),
            "confirmes": confirmes,
            "total_confirme": confirmes.aggregate(t=Sum("montant"))["t"] or 0,
            "ecarts": ecarts,
            "en_retard": [e for e in a_confirmer if e.date.date() < jour],
            "non_encaissees": [
                {"livraison": livraison, "du": services.reste_du(livraison.commande.facture)}
                for livraison in services.livrees_non_encaissees(jour)
            ],
            "commercial": request.user.role == COMMERCIAL,
        },
    )


@require_POST
@role_requis(COMMERCIAL)
def passer_en_creance(request, uuid):
    """Livrée sans être encaissée : le dû passe en créance (F-46, RG-17, audit N1)."""
    livraison = get_object_or_404(Livraison.objects.select_related("commande"), uuid_client=uuid)
    try:
        creance = services.passer_en_creance(request.user, livraison)
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(
            request, f"{livraison.commande.numero} : {fcfa(creance.montant_du)} passés en créance, à relancer (RG-17)."
        )
    return redirect("payments:encaissements")


# ---------------------------------------------------------------- créances (commercial, gérant)


class FormulairePaiement(FormulaireAykan):
    facture = forms.ModelChoiceField(label="Facture", queryset=Facture.objects.none(), empty_label=None)
    montant = EntierLisibleField(label="Montant reçu", min_value=1)
    canal = forms.ChoiceField(
        label="Moyen", required=False, choices=[("", "Virement ou autre")] + list(CanalPaiement.choices)
    )
    reference = forms.CharField(label="Référence", max_length=60, required=False)

    def __init__(self, *args, client=None, **kwargs):
        super().__init__(*args, prefix="paiement", **kwargs)
        self.fields["facture"].queryset = Facture.objects.filter(client=client, creances__montant_du__gt=0).distinct()
        self.fields["facture"].label_from_instance = (
            lambda f: f"{f.numero} · reste {services.reste_du(f):,} FCFA".replace(",", " ")
        )


class FormulairePaiementBureau(FormulaireAykan):
    """Paiement au bureau d'une commande retirée au dépôt (F-44, audit N2, Q70)."""

    montant = EntierLisibleField(label="Montant reçu", min_value=1)
    canal = forms.ChoiceField(
        label="Moyen", required=False, choices=list(CanalPaiement.choices) + [("", "Virement ou autre")]
    )
    reference = forms.CharField(
        label="Référence", max_length=60, required=False, help_text="Obligatoire pour Wave ou Orange Money."
    )


@require_POST
@role_requis(COMMERCIAL)
def paiement_au_bureau(request, numero):
    """Le commercial enregistre le paiement d'une commande retirée au dépôt (F-44, RG-22, audit N2, Q70)."""
    from apps.orders.models import Commande

    commande = get_object_or_404(Commande, numero=numero)
    facture = Facture.objects.filter(commande=commande).first()
    form = FormulairePaiementBureau(request.POST)
    if not services.paiement_au_bureau_possible(commande, facture):
        messages.error(request, f"{numero} n'a pas de paiement à enregistrer au bureau.")
    elif not form.is_valid():
        messages.error(request, "Vérifiez le paiement : montant, moyen et référence.")
    else:
        d = form.cleaned_data
        try:
            services.enregistrer_paiement(request.user, facture, d["montant"], d["canal"], d["reference"])
        except ErreurMetier as erreur:
            messages.error(request, str(erreur))
        else:
            messages.success(request, f"Paiement de {numero} enregistré sur {facture.numero}.")
    return redirect("orders:detail", numero)


class FormulaireRelance(FormulaireAykan):
    creance = forms.ModelChoiceField(label="Facture", queryset=Creance.objects.none(), empty_label=None)
    canal = forms.ChoiceField(label="Canal", choices=CanalRelance.choices, widget=forms.RadioSelect)
    note = forms.CharField(
        label="Résultat",
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Paiement promis samedi, sans réponse…"}),
    )

    def __init__(self, *args, client=None, **kwargs):
        super().__init__(*args, prefix="relance", **kwargs)
        self.fields["creance"].queryset = Creance.objects.filter(client=client, montant_du__gt=0).select_related(
            "facture"
        )
        self.fields["creance"].label_from_instance = lambda c: c.facture.numero


def _lignes_creances():
    seuil = Parametres.courants().seuil_retard_fort_jours
    lignes = []
    for c in services.liste_de_relance():
        derniere = c.relances.first()
        lignes.append(
            {
                "c": c,
                "retard": c.retard,
                "fort": c.retard >= seuil,
                "derniere": derniere,
                "dans": (c.echeance - aujourd_hui()).days,
            }
        )
    lignes.sort(key=lambda x: (-x["retard"], x["c"].echeance))
    return lignes


def _chronologie(client):
    """Livraisons facturées, relances et paiements d'un client, du plus ancien au plus récent."""
    evenements = []
    for f in Facture.objects.filter(client=client).select_related("commande"):
        if f.commande:
            evenements.append(
                (
                    f.date,
                    0,
                    f"Livraison {f.commande.numero}, facture {f.numero}"
                    + (f" à {client.delai_paiement_jours} jours, échéance {f.echeance:%d/%m}" if f.echeance else ""),
                )
            )
        for e in f.encaissements.filter(confirme=True, livraison__isnull=True):
            evenements.append((e.date.date(), 2, f"Paiement de {e.montant:,} FCFA sur {f.numero}".replace(",", " ")))
        for c in f.creances.all():
            for r in c.relances.all():
                evenements.append((r.date.date(), 1, f"{r.get_canal_display()}{' : ' + r.note if r.note else ''}"))
    evenements.sort(key=lambda x: (x[0], x[1]))
    return [{"date": d, "texte": t} for d, _, t in evenements]


@role_requis(*ECRANS["creances"].roles)
def creances(request):
    """Créances par client, liste de relance triée par retard (F-45, F-46)."""
    lignes = _lignes_creances()
    pk = request.GET.get("client") or request.POST.get("client")
    client = get_object_or_404(Client, pk=pk) if pk and pk.isdigit() else (lignes[0]["c"].client if lignes else None)
    commercial = request.user.role == COMMERCIAL
    form_p = form_r = None
    if client is not None and commercial:
        action = request.POST.get("action")
        form_p = FormulairePaiement(request.POST if action == "paiement" else None, client=client)
        form_r = FormulaireRelance(
            request.POST if action == "relance" else None, client=client, initial={"canal": "WHATSAPP"}
        )
        if request.method == "POST":
            try:
                if action == "paiement" and form_p.is_valid():
                    d = form_p.cleaned_data
                    services.enregistrer_paiement(request.user, d["facture"], d["montant"], d["canal"], d["reference"])
                    messages.success(request, f"Paiement enregistré sur {d['facture'].numero}.")
                    return redirect(f"{reverse('payments:creances')}?client={client.pk}")
                if action == "relance" and form_r.is_valid():
                    d = form_r.cleaned_data
                    services.noter_relance(request.user, d["creance"], d["canal"], d["note"])
                    messages.success(request, "Relance notée.")
                    return redirect(f"{reverse('payments:creances')}?client={client.pk}")
            except ErreurMetier as erreur:
                (form_p if action == "paiement" else form_r).add_error(None, str(erreur))
    echues = [ligne for ligne in lignes if ligne["retard"] > 0]
    a_echoir = [ligne for ligne in lignes if ligne["retard"] == 0]
    plus_ancien = echues[0] if echues else None
    return render(
        request,
        "payments/creances.html",
        {
            "lignes": lignes,
            "client": client,
            "commercial": commercial,
            "echu": services.total_echu(),
            "a_echoir": services.total_a_echoir(),
            "nb_societes_echues": len({ligne["c"].client_id for ligne in echues}),
            "nb_societes_a_echoir": len({ligne["c"].client_id for ligne in a_echoir}),
            "prochaine_echeance": min((ligne["c"].echeance for ligne in a_echoir), default=None),
            "plus_ancien": plus_ancien,
            "encours_client": encours(client) if client else 0,
            "chronologie": _chronologie(client) if client else [],
            "creances_client": [ligne for ligne in lignes if client and ligne["c"].client_id == client.pk],
            "form_p": form_p,
            "form_r": form_r,
        },
        status=400 if (form_p and form_p.errors) or (form_r and form_r.errors) else 200,
    )


@require_GET
@role_requis(*ECRANS["creances"].roles)
def creances_export(request):
    """Liste de relance au format CSV (séparateur point-virgule, pour un tableur en français)."""
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="relances-{aujourd_hui():%Y-%m-%d}.csv"'
    reponse.write("﻿")
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(
        ["Client", "Facture", "Statut", "Reste dû (FCFA)", "Échéance", "Retard (jours)", "Dernière relance", "Contact"]
    )
    for ligne in _lignes_creances():
        c = ligne["c"]
        derniere = ligne["derniere"]
        ecrivain.writerow(
            [
                c.client.nom_raison,
                c.facture.numero,
                c.facture.get_statut_display(),
                c.montant_du,
                f"{c.echeance:%d/%m/%Y}",
                ligne["retard"],
                f"{derniere.date:%d/%m} {derniere.get_canal_display()}" if derniere else "",
                c.client.contact,
            ]
        )
    return reponse


# ---------------------------------------------------------------- facture imprimable (F-33)


def _contexte_facture(facture):
    lignes = []
    if facture.commande:
        from apps.deliveries.services import quantites_livrees

        livrees = quantites_livrees(facture.commande)  # tous les tours confirmés (Q41)
        for ligne in facture.commande.lignes.select_related("produit"):
            qte = livrees.get(ligne.pk, ligne.quantite)
            lignes.append({"l": ligne, "quantite": qte, "montant": qte * ligne.prix_applique})
    return {
        "facture": facture,
        "lignes": lignes,
        "regle": services.montant_regle(facture),
        "reste": services.reste_du(facture),
    }


def _facture_autorisee(request, numero):
    """La facture, ou la réponse de refus (403 journalisé) si elle appartient à un autre client (audit B8)."""
    facture = get_object_or_404(Facture.objects.select_related("client", "commande"), numero=numero)
    return facture, refus_document(request, facture.client)


@require_GET
@connexion_requise
def facture(request, numero):
    """Facture imprimable : l'équipe du bureau, ou le client à qui elle appartient (F-33)."""
    facture, refus = _facture_autorisee(request, numero)
    if refus:
        return refus
    return render(request, "payments/facture.html", _contexte_facture(facture))


@require_GET
@connexion_requise
def facture_pdf(request, numero):
    """Facture au format PDF (F-28)."""
    from apps.core.pdf import rendre_pdf

    facture, refus = _facture_autorisee(request, numero)
    if refus:
        return refus
    return rendre_pdf(request, "documents/facture.html", _contexte_facture(facture), f"{facture.numero}.pdf")
