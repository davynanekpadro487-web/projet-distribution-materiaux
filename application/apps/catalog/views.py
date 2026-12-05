"""Catalogue et prix (F-07, F-09, F-10, F-12), repris de maquettes/html/Catalogue-prix.html."""

from django.contrib import messages
from django.db.models import Max
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.clients.models import Client
from apps.core.exceptions import ErreurMetier
from apps.core.models import Action, JournalAction
from apps.core.navigation import ECRANS
from apps.core.permissions import role_requis
from apps.core.templatetags.typo import milliers
from apps.orders.services import detail_prix
from apps.stock.services import stock_disponible, stock_reserve

from . import services
from .forms import FormulaireFournisseur, FormulaireMatiere, FormulaireProduit, PaliersFormSet, paliers_saisis
from .models import Categorie, Fournisseur, MatierePremiere, Produit

ROLES = ECRANS["catalogue-prix"].roles


def _jauge(produit):
    """Largeurs de la jauge : disponible, réservé et repère du seuil, sur une même échelle."""
    dispo, reserve = stock_disponible(produit), stock_reserve(produit)
    echelle = max(2 * produit.seuil_min, (max(dispo, 0) + reserve) / 0.8, 1)
    return {
        "disponible": dispo,
        "reserve": reserve,
        "critique": dispo < produit.seuil_min,
        "pct_dispo": round(max(dispo, 0) * 100 / echelle, 1),
        "pct_reserve": round(reserve * 100 / echelle, 1),
        "pct_seuil": round(produit.seuil_min * 100 / echelle, 1),
    }


def _resume_paliers(produits):
    """« briques −25 FCFA la pièce dès 5 000 pièces, pavés −250 FCFA le m² dès 100 m² »."""
    par_categorie = {}
    for p in produits:
        for palier in p.paliers.all():
            par_categorie.setdefault(p.categorie, set()).add((p.prix - palier.prix, palier.qte_min, p.unite))
    morceaux = []
    noms = {Categorie.BRIQUE: "briques", Categorie.PAVE: "pavés"}
    for categorie, valeurs in par_categorie.items():
        if len(valeurs) == 1:
            ecart, qte, unite = next(iter(valeurs))
            u = "la pièce" if unite == "PIECE" else "le m²"
            q = f"{milliers(qte)} pièces" if unite == "PIECE" else f"{milliers(qte)} m²"
            morceaux.append(f"{noms.get(categorie, categorie)} −{ecart} FCFA {u} dès {q}")
        else:
            morceaux.append(f"{noms.get(categorie, categorie)} : selon le produit")
    return ", ".join(morceaux)


def _apercu(produit):
    """Deux exemples de calcul avec les prix enregistrés : catalogue → palier → remise (RG-21)."""
    premier = produit.paliers.order_by("qte_min").first()
    base = premier.qte_min if premier else produit.qte_par_palette
    remise = Client.objects.aggregate(m=Max("remise"))["m"] or 0
    cas = [(round(base * 1.2), 0), (round(base * 1.5), remise)]
    colonnes = []
    for quantite, r in cas:
        prix = detail_prix(produit, quantite, r)
        colonnes.append({"quantite": quantite, "remise": r, "prix": prix, "montant": prix.montant(quantite)})
    return {"colonnes": colonnes, "palier": premier}


def _contexte(
    request,
    form_produit=None,
    formset=None,
    produit_fiche=None,
    form_matiere=None,
    matiere_fiche=None,
    form_fournisseur=None,
    fournisseur_fiche=None,
):
    vue = request.GET.get("vue") if request.GET.get("vue") in ("matieres", "fournisseurs") else "produits"
    if form_matiere is not None:
        vue = "matieres"
    if form_fournisseur is not None:
        vue = "fournisseurs"
    categorie = request.GET.get("categorie", "")
    tous = Produit.objects.prefetch_related("paliers").order_by("-actif", "code")
    produits = tous.filter(categorie=categorie) if categorie in Categorie.values else tous
    lignes = [{"produit": p, "jauge": _jauge(p), "palier": p.paliers.first()} for p in produits]

    code = request.GET.get("produit")
    if produit_fiche is None and code:
        produit_fiche = get_object_or_404(Produit, code=code)
    if form_produit is None and (produit_fiche is not None or request.GET.get("nouveau")):
        if produit_fiche is not None:
            form_produit = FormulaireProduit(
                initial={c: getattr(produit_fiche, c) for c in services.CHAMPS_PRODUIT},
                unite_verrouillee=services.unite_verrouillee(produit_fiche),
            )
            formset = PaliersFormSet(
                prefix="palier", initial=[{"qte_min": p.qte_min, "prix": p.prix} for p in produit_fiche.paliers.all()]
            )
        else:
            form_produit = FormulaireProduit(creation=True)
            formset = PaliersFormSet(prefix="palier")

    pk_matiere = request.GET.get("matiere")
    if matiere_fiche is None and pk_matiere and pk_matiere.isdigit():
        matiere_fiche = get_object_or_404(MatierePremiere, pk=pk_matiere)
    if form_matiere is None and (matiere_fiche is not None or request.GET.get("nouvelle_matiere")):
        initial = (
            {
                "designation": matiere_fiche.designation,
                "unite": matiere_fiche.unite,
                "seuil_min": matiere_fiche.seuil_min,
            }
            if matiere_fiche
            else {}
        )
        form_matiere = FormulaireMatiere(initial=initial)

    pk_fournisseur = request.GET.get("fournisseur")
    if fournisseur_fiche is None and pk_fournisseur and pk_fournisseur.isdigit():
        fournisseur_fiche = get_object_or_404(Fournisseur, pk=pk_fournisseur)
    if form_fournisseur is None and (fournisseur_fiche is not None or request.GET.get("nouveau_fournisseur")):
        initial = (
            {
                "nom": fournisseur_fiche.nom,
                "contact": fournisseur_fiche.contact,
                "adresse": fournisseur_fiche.adresse,
                "matieres": list(fournisseur_fiche.matieres.values_list("pk", flat=True)),
            }
            if fournisseur_fiche
            else {}
        )
        form_fournisseur = FormulaireFournisseur(initial=initial)

    derniere = JournalAction.objects.filter(action=Action.MODIFICATION_CATALOGUE).select_related("utilisateur").first()
    historique = []
    if produit_fiche is not None:
        historique = JournalAction.objects.filter(
            action=Action.MODIFICATION_CATALOGUE, objet=produit_fiche.code
        ).order_by("-date")[:5]
    return {
        "vue": vue,
        "categorie": categorie,
        "categories": Categorie.choices,
        "lignes": lignes,
        "nb_en_vente": tous.filter(actif=True).count(),
        "nb_produits": tous.count(),
        "matieres": MatierePremiere.objects.prefetch_related("fournisseurs"),
        "resume_paliers": _resume_paliers(tous.filter(actif=True)),
        "derniere_modification": derniere,
        "produit_fiche": produit_fiche,
        "form_produit": form_produit,
        "formset": formset,
        "apercu": _apercu(produit_fiche) if produit_fiche is not None else None,
        "historique": historique,
        "matiere_fiche": matiere_fiche,
        "form_matiere": form_matiere,
        "fournisseurs": Fournisseur.objects.prefetch_related("matieres"),
        "fournisseur_fiche": fournisseur_fiche,
        "form_fournisseur": form_fournisseur,
    }


@require_GET
@role_requis(*ROLES)
def catalogue(request):
    return render(request, "catalog/catalogue.html", _contexte(request))


@require_POST
@role_requis(*ROLES)
def produit_enregistrer(request, code=None):
    produit = get_object_or_404(Produit, code=code) if code else Produit()
    creation = produit.pk is None
    verrou = services.unite_verrouillee(produit)
    form = FormulaireProduit(
        request.POST, creation=creation, unite_verrouillee=verrou, initial={"unite": produit.unite} if verrou else None
    )
    formset = PaliersFormSet(
        request.POST,
        prefix="palier",
        initial=[{"qte_min": p.qte_min, "prix": p.prix} for p in produit.paliers.all()] if produit.pk else None,
    )
    if form.is_valid() and formset.is_valid():
        donnees = dict(form.cleaned_data)
        if verrou:
            donnees["unite"] = produit.unite
        try:
            services.enregistrer_produit(request.user, produit, donnees, paliers_saisis(formset))
        except ErreurMetier as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(
                request,
                f"{produit.code} enregistré. Les nouveaux prix valent pour les commandes et devis "
                "créés à partir de maintenant.",
            )
            return redirect(f"{reverse('catalog:catalogue')}?produit={produit.code}#fiche")
    contexte = _contexte(request, form_produit=form, formset=formset, produit_fiche=None if creation else produit)
    return render(request, "catalog/catalogue.html", contexte, status=400)


@require_POST
@role_requis(*ROLES)
def produit_activite(request, code):
    produit = get_object_or_404(Produit, code=code)
    actif = request.POST.get("actif") == "1"
    services.changer_activite_produit(request.user, produit, actif)
    messages.success(request, f"{produit.code} {'remis en vente' if actif else 'retiré de la vente'}.")
    return redirect(f"{reverse('catalog:catalogue')}?produit={produit.code}#fiche")


@require_POST
@role_requis(*ROLES)
def matiere_enregistrer(request, pk=None):
    matiere = get_object_or_404(MatierePremiere, pk=pk) if pk else MatierePremiere()
    form = FormulaireMatiere(request.POST)
    if form.is_valid():
        d = form.cleaned_data
        try:
            services.enregistrer_matiere(request.user, matiere, d["designation"], d["unite"], d["seuil_min"])
        except ErreurMetier as erreur:
            form.add_error("designation", str(erreur))
        else:
            messages.success(request, f"{matiere.designation} enregistrée.")
            return redirect(f"{reverse('catalog:catalogue')}?vue=matieres")
    contexte = _contexte(request, form_matiere=form, matiere_fiche=matiere if matiere.pk else None)
    return render(request, "catalog/catalogue.html", contexte, status=400)


@require_POST
@role_requis(*ROLES)
def fournisseur_enregistrer(request, pk=None):
    """Crée ou modifie un fournisseur et les matières qu'il livre (F-12)."""
    fournisseur = get_object_or_404(Fournisseur, pk=pk) if pk else Fournisseur()
    form = FormulaireFournisseur(request.POST)
    if form.is_valid():
        d = form.cleaned_data
        try:
            services.enregistrer_fournisseur(
                request.user, fournisseur, d["nom"], d["contact"], d["adresse"], list(d["matieres"])
            )
        except ErreurMetier as erreur:
            form.add_error("nom", str(erreur))
        else:
            messages.success(request, f"{fournisseur.nom} enregistré.")
            return redirect(f"{reverse('catalog:catalogue')}?vue=fournisseurs")
    contexte = _contexte(request, form_fournisseur=form, fournisseur_fiche=fournisseur if fournisseur.pk else None)
    return render(request, "catalog/catalogue.html", contexte, status=400)
