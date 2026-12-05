"""Portail client, mobile d'abord (F-29 à F-34). Seule l'inscription par lien est sans connexion."""

from datetime import time, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth import login
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.catalog.models import Categorie, Produit
from apps.clients import services as clients
from apps.clients.forms import FormulaireInscription
from apps.core.exceptions import ErreurMetier
from apps.core.forms import FormulaireAykan
from apps.core.horloge import aujourd_hui
from apps.core.navigation import ECRANS
from apps.core.permissions import role_requis
from apps.core.roles import CLIENT
from apps.orders.models import STATUTS_EN_COURS, StatutCommande
from apps.orders.services import ETAPES, creer_commande_portail, detail_prix
from apps.payments.models import Facture
from apps.payments.services import montant_regle, reste_du
from apps.stock.services import stock_disponible

S = StatutCommande
CLE_PANIER = "panier"


def inscription(request, jeton):
    """Création du compte client depuis le lien personnel, avec consentement (F-04, RG-18, NF-11)."""
    try:
        invitation = clients.lire_invitation(jeton)
    except ErreurMetier as erreur:
        return render(request, "portal/lien_invalide.html", {"message": str(erreur)}, status=410)
    if request.user.is_authenticated:
        return redirect("accounts:accueil")
    form = FormulaireInscription(request.POST or None, initial={"type": "SOCIETE"})
    if request.method == "POST" and form.is_valid():
        try:
            client = clients.inscrire_client(invitation, dict(form.cleaned_data))
        except ErreurMetier as erreur:
            form.add_error("identifiant" if "identifiant" in str(erreur) else None, str(erreur))
        else:
            login(request, client.utilisateur, backend="apps.accounts.backends.ConnexionLimitee")
            messages.success(
                request, "Votre compte est créé. Votre commercial le valide avant votre première commande."
            )
            return redirect("portal:catalogue")
    return render(
        request, "portal/inscription.html", {"form": form, "invitation": invitation}, status=400 if form.errors else 200
    )


# ---------------------------------------------------------------- panier (session)


def _panier(request):
    return {int(k): int(v) for k, v in request.session.get(CLE_PANIER, {}).items() if int(v) > 0}


def _enregistrer_panier(request, panier):
    request.session[CLE_PANIER] = {str(k): v for k, v in panier.items() if v > 0}


def _resume_panier(request, client):
    panier = _panier(request)
    produits = Produit.objects.filter(pk__in=panier, actif=True).order_by("code")
    lignes, total = [], 0
    for p in produits:
        prix = detail_prix(p, panier[p.pk], client.remise if client else 0)
        montant = prix.montant(panier[p.pk])
        lignes.append(
            {
                "produit": p,
                "quantite": panier[p.pk],
                "prix": prix,
                "montant": montant,
                "palettes": -(-panier[p.pk] // p.qte_par_palette),
            }
        )
        total += montant
    return {
        "lignes": lignes,
        "total": total,
        "nb": len(lignes),
        "pieces": sum(ligne["quantite"] for ligne in lignes if ligne["produit"].unite == "PIECE"),
        "m2": sum(ligne["quantite"] for ligne in lignes if ligne["produit"].unite == "M2"),
    }


def _disponibilite(produit):
    """Libellé seulement : le portail ne montre pas les chiffres du stock (F-29)."""
    dispo = stock_disponible(produit)
    if dispo <= 0:
        return "epuise", "Épuisé pour l'instant"
    if dispo < produit.seuil_min:
        return "limite", "Quantité limitée"
    return "ok", "Disponible"


def _client(request):
    return getattr(request.user, "client", None)


@require_GET
@role_requis(CLIENT)
def catalogue(request):
    """Catalogue avec prix, paliers et disponibilité ; ajout au panier (F-29)."""
    client = _client(request)
    categorie = request.GET.get("categorie", "")
    texte = request.GET.get("q", "").strip()
    produits = Produit.objects.filter(actif=True).prefetch_related("paliers").order_by("code")
    tous = list(produits)
    if categorie in Categorie.values:
        produits = produits.filter(categorie=categorie)
    if texte:
        produits = produits.filter(designation__icontains=texte) | produits.filter(code__icontains=texte)
    panier = _panier(request)
    cartes = []
    for p in produits:
        etat, libelle = _disponibilite(p)
        prix = detail_prix(p, 1, client.remise if client else 0)
        cartes.append(
            {
                "p": p,
                "dispo": etat,
                "dispo_libelle": libelle,
                "palier": p.paliers.first(),
                "quantite": panier.get(p.pk, 0),
                "pas": 10 if p.unite == "M2" else 100,
                "prix_client": prix,
            }
        )
    return render(
        request,
        "portal/catalogue.html",
        {
            "ecran": ECRANS["portail-catalogue"],
            "client": client,
            "cartes": cartes,
            "categorie": categorie,
            "texte": texte,
            "nb_tous": len(tous),
            "nb_briques": sum(1 for p in tous if p.categorie == Categorie.BRIQUE),
            "nb_paves": sum(1 for p in tous if p.categorie == Categorie.PAVE),
            "resume": _resume_panier(request, client),
            "commercial": _commercial(client),
        },
    )


def _commercial(client):
    """Le commercial qui suit le client : celui de son invitation, sinon le premier commercial actif."""
    from django.contrib.auth import get_user_model

    invitation = getattr(client, "invitation", None) if client else None
    if invitation is not None:
        return invitation.cree_par
    return get_user_model().objects.filter(groups__name="Commercial", is_active=True).order_by("pk").first()


@require_POST
@role_requis(CLIENT)
def panier_modifier(request):
    """Ajoute, change ou retire un produit du panier, puis revient où l'on était."""
    produit = get_object_or_404(Produit, pk=request.POST.get("produit"), actif=True)
    panier = _panier(request)
    brut = (request.POST.get("quantite") or "0").replace(" ", "").replace(" ", "")
    quantite = int(brut) if brut.isdigit() else 0
    if "plus" in request.POST:
        quantite = panier.get(produit.pk, 0) + int(request.POST["plus"])
    elif "moins" in request.POST:
        quantite = max(0, panier.get(produit.pk, 0) - int(request.POST["moins"]))
    panier[produit.pk] = quantite
    _enregistrer_panier(request, panier)
    retour = request.POST.get("retour") or reverse("portal:catalogue")
    if not retour.startswith("/portail/"):
        retour = reverse("portal:catalogue")
    return redirect(f"{retour}#produit-{produit.pk}")


class FormulaireCommandePortail(FormulaireAykan):
    mode_reception = forms.ChoiceField(
        label="Réception",
        choices=[("LIVRAISON", "Livraison"), ("RETRAIT", "Retrait au dépôt")],
        widget=forms.RadioSelect,
    )
    adresse_livraison = forms.CharField(label="Adresse de livraison", max_length=200, required=False)
    date_souhaitee = forms.ChoiceField(label="Date souhaitée", required=False)
    moment = forms.ChoiceField(
        label="Moment de la journée",
        required=False,
        widget=forms.RadioSelect,
        choices=[("matin", "Matin"), ("après-midi", "Après-midi")],
    )
    mode_reglement = forms.ChoiceField(
        label="Paiement",
        widget=forms.RadioSelect,
        choices=[("A_LA_LIVRAISON", "À la livraison"), ("DIFFERE", "Différé")],
    )

    def __init__(self, *args, client=None, **kwargs):
        super().__init__(*args, **kwargs)
        jours = [
            aujourd_hui() + timedelta(days=i)
            for i in range(1, 15)
            if (aujourd_hui() + timedelta(days=i)).weekday() != 6
        ]
        self.fields["date_souhaitee"].choices = [("", "Dès que possible")] + [
            (j.isoformat(), j.strftime("%d/%m")) for j in jours
        ]
        self.jours = jours
        if not (client and client.paiement_differe_autorise):
            self.fields["mode_reglement"].choices = [("A_LA_LIVRAISON", "À la livraison")]


@role_requis(CLIENT)
def commande(request):
    """Ma commande : vérifier puis envoyer ; rien n'est payé en ligne (F-30, F-31, RG-14)."""
    client = _client(request)
    resume = _resume_panier(request, client)
    form = FormulaireCommandePortail(
        request.POST or None,
        client=client,
        initial={
            "mode_reception": "LIVRAISON",
            "adresse_livraison": client.adresse_livraison if client else "",
            "moment": "matin",
            "mode_reglement": "A_LA_LIVRAISON",
        },
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            nouvelle = creer_commande_portail(
                request.user,
                [(ligne["produit"], ligne["quantite"]) for ligne in resume["lignes"]],
                mode_reception=d["mode_reception"],
                mode_reglement=d["mode_reglement"],
                adresse_livraison=d["adresse_livraison"] if d["mode_reception"] == "LIVRAISON" else "",
                date_souhaitee=d["date_souhaitee"] or None,
                precision_souhaitee=d["moment"] if d["date_souhaitee"] else "",
            )
        except ErreurMetier as erreur:
            form.add_error(None, str(erreur))
        else:
            _enregistrer_panier(request, {})
            request.session["commande_envoyee"] = nouvelle.numero
            return redirect("portal:suivi")
    return render(
        request,
        "portal/commande.html",
        {
            "ecran": ECRANS["portail-commande"],
            "client": client,
            "resume": resume,
            "form": form,
            "commercial": _commercial(client),
        },
        status=400 if form.errors else 200,
    )


def _etapes_client(c):
    rang = (
        ETAPES.index(c.statut)
        if c.statut in ETAPES
        else (len(ETAPES) - 1 if c.statut in (S.LIVREE_PARTIELLEMENT, S.CLOTUREE) else -1)
    )
    return [
        {"libelle": S(s).label, "etat": "fait" if i < rang else ("actuel" if i == rang else "")}
        for i, s in enumerate(ETAPES)
    ]


@require_GET
@role_requis(CLIENT)
def suivi(request):
    """Suivi de mes commandes : étapes, livraison prévue, chauffeur (F-32)."""
    client = _client(request)
    commandes = (
        (
            client.commandes.select_related("client")
            .prefetch_related("lignes__produit", "livraisons__chauffeur")
            .order_by("-date")
        )
        if client
        else []
    )
    en_cours = [c for c in commandes if c.statut in STATUTS_EN_COURS]
    cartes = []
    for c in en_cours:
        # Plusieurs tours (Q41) : le tour en route, sinon le prochain prévu ; sinon la dernière livraison.
        toutes = list(c.livraisons.all())
        actives = [x for x in toutes if x.statut in ("EN_COURS", "PLANIFIEE")]
        livraison = (
            min(actives, key=lambda x: (x.statut != "EN_COURS", x.date, x.heure_prevue or time.max))
            if actives
            else max((x for x in toutes if x.statut != "REFUSEE"), key=lambda x: x.date, default=None)
        )
        cartes.append(
            {
                "c": c,
                "etapes": _etapes_client(c),
                "livraison": livraison,
                "partie_livree": bool(actives) and any(x.tour_intermediaire for x in toutes),
                "rang": next((i for i, e in enumerate(_etapes_client(c)) if e["etat"] == "actuel"), 0) + 1,
            }
        )
    livrees = [c for c in commandes if c.statut in (S.LIVREE, S.LIVREE_PARTIELLEMENT, S.CLOTUREE)][:10]
    factures = {f.commande_id: f for f in Facture.objects.filter(client=client)} if client else {}
    return render(
        request,
        "portal/suivi.html",
        {
            "ecran": ECRANS["portail-suivi"],
            "client": client,
            "cartes": cartes,
            "livrees": [{"c": c, "facture": factures.get(c.pk)} for c in livrees],
            "envoyee": request.session.pop("commande_envoyee", None),
            "commercial": _commercial(client),
        },
    )


@require_GET
@role_requis(CLIENT)
def factures(request):
    """Mes factures : reste à régler, échéances, factures à télécharger (F-33)."""
    client = _client(request)
    liste = list(Facture.objects.filter(client=client).select_related("commande").order_by("-date")) if client else []
    lignes = [
        {
            "f": f,
            "regle": montant_regle(f),
            "reste": reste_du(f),
            "retard": (
                (aujourd_hui() - f.echeance).days if f.echeance and reste_du(f) and f.echeance < aujourd_hui() else 0
            ),
        }
        for f in liste
    ]
    a_venir = (
        (
            client.commandes.filter(statut__in=[S.VALIDEE, S.EN_PREPARATION, S.EN_LIVRAISON]).aggregate(t=Sum("total"))[
                "t"
            ]
            or 0
        )
        if client
        else 0
    )
    return render(
        request,
        "portal/factures.html",
        {
            "ecran": ECRANS["portail-factures"],
            "client": client,
            "lignes": lignes,
            "reste_total": sum(ligne["reste"] for ligne in lignes),
            "a_venir": a_venir,
            "en_retard": [ligne for ligne in lignes if ligne["retard"]],
            "commercial": _commercial(client),
        },
    )


class FormulaireProfil(FormulaireAykan):
    """Coordonnées que le client corrige lui-même (F-34)."""

    contact = forms.CharField(
        label="Contact",
        max_length=200,
        help_text="Nom et téléphone : le chauffeur appelle avant chaque livraison.",
    )
    adresse_livraison = forms.CharField(label="Adresse de livraison", max_length=200)


@role_requis(CLIENT)
def compte(request):
    """Mon compte : coordonnées modifiables et données personnelles (F-34, NF-11)."""
    client = _client(request)
    modifier = client is not None and (request.method == "POST" or request.GET.get("modifier"))
    form = None
    if modifier:
        form = FormulaireProfil(
            request.POST or None,
            initial={"contact": client.contact, "adresse_livraison": client.adresse_livraison},
        )
        if request.method == "POST" and form.is_valid():
            try:
                clients.modifier_profil(
                    request.user, client, form.cleaned_data["contact"], form.cleaned_data["adresse_livraison"]
                )
            except ErreurMetier as erreur:
                form.add_error(None, str(erreur))
            else:
                messages.success(request, "Vos coordonnées sont enregistrées.")
                return redirect("portal:compte")
    return render(
        request,
        "portal/compte.html",
        {"ecran": ECRANS["portail-compte"], "client": client, "commercial": _commercial(client), "form": form},
        status=400 if form is not None and form.errors else 200,
    )
