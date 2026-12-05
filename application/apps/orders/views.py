"""Commandes (F-21 à F-25) et accords de crédit (RG-15), repris des maquettes Commandes et CMD-0014."""

from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.clients.models import Client
from apps.clients.services import encours, encours_engage
from apps.core.exceptions import ErreurMetier
from apps.core.models import JournalAction
from apps.core.navigation import ECRANS
from apps.core.permissions import connexion_requise, refus_document, role_requis
from apps.core.roles import COMMERCIAL, GERANT

from . import services
from .forms import FormulaireCommande, FormulaireMotif, LignesFormSet, lignes_saisies
from .models import STATUTS_EN_COURS, CanalCommande, Commande, ModeReglement, StatutCommande

S = StatutCommande
ROLES_LISTE = ECRANS["commandes"].roles

VUES = {
    "en_cours": ("En cours", Q(statut__in=STATUTS_EN_COURS)),
    "a_valider": ("À valider", Q(statut=S.EN_ATTENTE)),
    "livrees": ("Livrées", Q(statut__in=[S.LIVREE, S.LIVREE_PARTIELLEMENT, S.CLOTUREE])),
    "toutes": ("Toutes", Q()),
}


@require_GET
@role_requis(*ROLES_LISTE)
def liste(request):
    """Liste des commandes : filtres rapides par état, canal et paiement (F-24, F-13)."""
    vue = request.GET.get("vue", "en_cours")
    vue = vue if vue in VUES else "en_cours"
    canal, paiement, texte = (
        request.GET.get("canal", ""),
        request.GET.get("paiement", ""),
        request.GET.get("q", "").strip(),
    )
    commandes = Commande.objects.select_related("client").filter(VUES[vue][1]).order_by("-date")
    if canal in CanalCommande.values:
        commandes = commandes.filter(canal=canal)
    if paiement in ModeReglement.values:
        commandes = commandes.filter(mode_reglement=paiement)
    if texte:
        commandes = commandes.filter(Q(numero__icontains=texte) | Q(client__nom_raison__icontains=texte))
    compteurs = {cle: Commande.objects.filter(q).count() for cle, (_, q) in VUES.items()}
    en_cours = Commande.objects.filter(statut__in=STATUTS_EN_COURS)
    lignes = [{"c": c, "accord_requis": c.statut == S.EN_ATTENTE and services.accord_requis(c)} for c in commandes]
    return render(
        request,
        "orders/liste.html",
        {
            "lignes": lignes,
            "vue": vue,
            "vues": [(k, v[0], compteurs[k]) for k, v in VUES.items()],
            "canal": canal,
            "paiement": paiement,
            "texte": texte,
            "canaux": CanalCommande.choices,
            "paiements": ModeReglement.choices,
            "nb_en_cours": compteurs["en_cours"],
            "nb_a_valider": compteurs["a_valider"],
            "nb_accord": Commande.objects.filter(
                statut=S.EN_ATTENTE, accord_demande_le__isnull=False, accord_credit_le__isnull=True
            ).count(),
            "total_en_cours": en_cours.aggregate(t=Sum("total"))["t"] or 0,
            "commercial": request.user.role == COMMERCIAL,
        },
    )


def _formulaires(request, commande=None):
    modification = commande is not None
    if commande is not None:
        initial = {
            "client": commande.client_id,
            "canal": commande.canal,
            "mode_reception": commande.mode_reception,
            "adresse_livraison": commande.adresse_livraison,
            "date_souhaitee": commande.date_souhaitee,
            "precision_souhaitee": commande.precision_souhaitee,
            "mode_reglement": commande.mode_reglement,
            "canal_paiement_prevu": commande.canal_paiement_prevu,
        }
        initial_lignes = [{"produit": ligne.produit_id, "quantite": ligne.quantite} for ligne in commande.lignes.all()]
    else:
        initial = {"canal": "BUREAU", "mode_reception": "LIVRAISON", "mode_reglement": "A_LA_LIVRAISON"}
        if request.GET.get("client", "").isdigit():
            initial["client"] = int(request.GET["client"])
        initial_lignes = []
    donnees = request.POST if request.method == "POST" else None
    form = FormulaireCommande(donnees, initial=initial, modification=modification)
    formset = LignesFormSet(donnees, prefix="ligne", initial=initial_lignes)
    return form, formset


def _apercu(client, lignes, mode_reglement):
    """Prix ligne par ligne (RG-21), total et, en différé, l'effet sur l'encours (RG-15)."""
    details, total = [], 0
    remise = client.remise if client else 0
    for produit, quantite in lignes:
        prix = services.detail_prix(produit, quantite, remise)
        details.append({"produit": produit, "quantite": quantite, "prix": prix, "montant": prix.montant(quantite)})
        total += prix.montant(quantite)
    credit = None
    if client and mode_reglement == ModeReglement.DIFFERE:
        actuel = encours_engage(client)  # RG-15, Q59
        credit = {
            "encours": actuel,
            "apres": actuel + total,
            "plafond": client.plafond_credit,
            "depasse": actuel + total > client.plafond_credit,
            "autorise": client.paiement_differe_autorise,
        }
    return {"details": details, "total": total, "client": client, "credit": credit}


def _apercu_depuis_post(form, formset):
    client = None
    if form.is_bound:
        valeur = form["client"].value()
        client = Client.objects.filter(pk=valeur).first() if str(valeur).isdigit() else None
    lignes = []
    for f in formset.forms:
        if f.is_valid() and f.cleaned_data.get("produit") is not None:
            lignes.append((f.cleaned_data["produit"], f.cleaned_data["quantite"]))
    # Un devis n'a pas de mode de paiement : pas d'effet sur l'encours à montrer.
    mode_reglement = form["mode_reglement"].value() if "mode_reglement" in form.fields else None
    return _apercu(client, lignes, mode_reglement)


def _enregistrer(request, commande=None):
    form, formset = _formulaires(request, commande)
    if request.method == "POST":
        if form.is_valid() and formset.is_valid():
            d = dict(form.cleaned_data)
            client = commande.client if commande else d.pop("client")
            d.pop("client", None)
            if commande:
                d["canal"] = commande.canal
            try:
                if commande:
                    commande = services.modifier_commande(request.user, commande, lignes_saisies(formset), **d)
                    messages.success(request, f"{commande.numero} modifiée.")
                else:
                    commande = services.creer_commande(request.user, client, lignes_saisies(formset), **d)
                    messages.success(request, f"{commande.numero} enregistrée : elle attend votre validation.")
            except ErreurMetier as erreur:
                form.add_error(None, str(erreur))
            else:
                return redirect("orders:detail", commande.numero)
        apercu = _apercu_depuis_post(form, formset)
    else:
        apercu = (
            _apercu(
                commande.client,
                [(ligne.produit, ligne.quantite) for ligne in commande.lignes.select_related("produit")],
                commande.mode_reglement,
            )
            if commande
            else _apercu(None, [], None)
        )
    return render(
        request,
        "orders/saisie.html",
        {
            "form": form,
            "formset": formset,
            "commande": commande,
            "apercu": apercu,
        },
        status=400 if form.errors or formset.total_error_count() else 200,
    )


@role_requis(COMMERCIAL)
def nouvelle(request):
    """Nouvelle commande saisie par le commercial (F-22), prix calculés en direct (RG-21)."""
    return _enregistrer(request)


@role_requis(COMMERCIAL)
def modifier(request, numero):
    commande = get_object_or_404(Commande, numero=numero)
    if commande.statut != S.EN_ATTENTE:
        messages.error(request, "Seule une commande en attente se modifie (RG-11).")
        return redirect("orders:detail", numero)
    return _enregistrer(request, commande)


@require_POST
@role_requis(COMMERCIAL)
def apercu(request):
    """Fragment HTMX : prix et total recalculés pendant la saisie."""
    form, formset = _formulaires(request)
    return render(request, "orders/_apercu.html", {"apercu": _apercu_depuis_post(form, formset)})


def _etapes(commande):
    """Étapes de l'avancement (ak-etapes) avec leur date et leur état."""
    from apps.stock.models import MouvementStock

    premiere_sortie = MouvementStock.objects.filter(commande=commande, type="SORTIE").order_by("date").first()
    # Livrée : la livraison qui solde la commande, pas un tour intermédiaire (Q41).
    livraison = (
        commande.livraisons.filter(confirmee_le__isnull=False, tour_intermediaire=False)
        .order_by("-confirmee_le")
        .first()
    )
    dates = {
        S.EN_ATTENTE: commande.date,
        S.VALIDEE: commande.validee_le,
        S.EN_LIVRAISON: premiere_sortie.date if premiere_sortie else None,
        S.LIVREE: livraison.confirmee_le if livraison else None,
    }
    rang_actuel = (
        services.ETAPES.index(commande.statut)
        if commande.statut in services.ETAPES
        else (len(services.ETAPES) - 1 if commande.statut in (S.LIVREE_PARTIELLEMENT, S.CLOTUREE) else -1)
    )
    bloque = commande.statut == S.EN_ATTENTE and services.accord_requis(commande)
    etapes = []
    for i, statut in enumerate(services.ETAPES):
        etat = "fait" if i < rang_actuel else ("actuel" if i == rang_actuel else "")
        if statut == S.VALIDEE and bloque:
            etat = "bloque"
        etapes.append(
            {
                "libelle": S(statut).label,
                "etat": etat,
                "date": dates.get(statut),
                "note": "accord requis" if statut == S.VALIDEE and bloque else "",
            }
        )
    return etapes


@require_GET
@role_requis(*ROLES_LISTE)
def detail(request, numero):
    """Commande : lignes et détail du prix, contrôles avant validation, actions selon le rôle (F-23, F-24)."""
    commande = get_object_or_404(
        Commande.objects.select_related("client", "saisie_par", "validee_par", "accord_credit_par"), numero=numero
    )
    lignes = []
    for ligne in commande.lignes.select_related("produit"):
        lignes.append(
            {
                "l": ligne,
                "palettes": round(ligne.quantite / ligne.produit.qte_par_palette, 1),
                "palier": ligne.prix_palier < ligne.prix_unitaire,
                "remise": ligne.prix_applique < ligne.prix_palier,
            }
        )
    credit = services.controle_credit(commande) if commande.mode_reglement == ModeReglement.DIFFERE else None
    client = commande.client
    from apps.payments.models import Facture
    from apps.payments.services import paiement_au_bureau_possible, reste_du
    from apps.payments.views import FormulairePaiementBureau

    facture = Facture.objects.filter(commande=commande).first()
    # La facture et ses paiements sont journalisés sous FAC-xxxx : l'historique de la commande les reprend (F-05).
    objets = [commande.numero] + ([facture.numero] if facture else [])
    historique = list(
        JournalAction.objects.filter(objet__in=objets).select_related("utilisateur").order_by("-date", "-id")
    )
    paiement_bureau = request.user.role == COMMERCIAL and paiement_au_bureau_possible(commande, facture)
    return render(
        request,
        "orders/detail.html",
        {
            "commande": commande,
            "lignes": lignes,
            "etapes": _etapes(commande),
            "livraisons": commande.livraisons.select_related("camion", "chauffeur").order_by("-date"),
            "facture": facture,
            "paiement_bureau": paiement_bureau,
            "form_paiement": (
                FormulairePaiementBureau(initial={"montant": reste_du(facture), "canal": "ESPECES"})
                if paiement_bureau
                else None
            ),
            "controle_stock": services.controle_stock(commande) if commande.statut == S.EN_ATTENTE else None,
            "credit": credit,
            "accord_requis": services.accord_requis(commande),
            "historique": historique,
            "client": client,
            "encours_client": encours(client),
            "nb_commandes_client": client.commandes.aggregate(n=Count("id"))["n"],
            "commercial": request.user.role == COMMERCIAL,
            "gerant": request.user.role == GERANT,
            "form_motif": FormulaireMotif(),
        },
    )


def _action(request, numero, fonction, succes, *args):
    commande = get_object_or_404(Commande, numero=numero)
    try:
        fonction(request.user, commande, *args)
        messages.success(request, succes.format(numero=numero))
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
    return redirect("orders:detail", numero)


@require_POST
@role_requis(COMMERCIAL)
def valider(request, numero):
    return _action(request, numero, services.valider_commande, "{numero} validée : le stock est réservé.")


@require_POST
@role_requis(COMMERCIAL)
def livraison_et_valider(request, numero):
    return _action(
        request,
        numero,
        services.passer_a_la_livraison_et_valider,
        "{numero} passe en paiement à la livraison et est validée.",
    )


@require_POST
@role_requis(COMMERCIAL)
def demander_accord(request, numero):
    return _action(request, numero, services.demander_accord, "Accord demandé au gérant pour {numero}.")


@require_POST
@role_requis(COMMERCIAL)
def refuser(request, numero):
    return _action(request, numero, services.refuser_commande, "{numero} refusée.", request.POST.get("motif", ""))


@require_POST
@role_requis(COMMERCIAL)
def annuler(request, numero):
    return _action(
        request,
        numero,
        services.annuler_commande,
        "{numero} annulée : le stock réservé est libéré.",
        request.POST.get("motif", ""),
    )


@require_POST
@role_requis(COMMERCIAL)
def cloturer(request, numero):
    return _action(request, numero, services.cloturer_commande, "{numero} clôturée.")


@require_POST
@role_requis(GERANT)
def decision(request, numero):
    accorde = request.POST.get("accorde") == "1"
    reponse = _action(
        request,
        numero,
        services.decider_accord,
        "Dépassement accordé pour {numero}." if accorde else "Dépassement refusé pour {numero}.",
        accorde,
        request.POST.get("motif", ""),
    )
    if request.POST.get("retour") == "accords":
        return redirect("orders:accords_credit")
    return reponse


@require_GET
@role_requis(*ECRANS["accords-credit"].roles)
def accords_credit(request):
    """Demandes d'accord de crédit en attente et décisions récentes du gérant (RG-15)."""
    demandes = Commande.objects.filter(
        statut=S.EN_ATTENTE, accord_demande_le__isnull=False, accord_credit_le__isnull=True
    ).select_related("client", "saisie_par")
    decisions = (
        Commande.objects.filter(accord_credit_le__isnull=False)
        .select_related("client")
        .order_by("-accord_credit_le")[:10]
    )
    return render(
        request,
        "orders/accords.html",
        {
            "demandes": [{"c": c, "credit": services.controle_credit(c)} for c in demandes],
            "decisions": decisions,
        },
    )


@require_GET
@connexion_requise
def bon_de_commande(request, numero):
    """Bon de commande au format PDF (F-28) : équipe du bureau ou client concerné (audit B8)."""
    from apps.core.pdf import rendre_pdf

    commande = get_object_or_404(Commande.objects.select_related("client", "validee_par"), numero=numero)
    refus = refus_document(request, commande.client)
    if refus:
        return refus
    lignes = [
        {"l": ligne, "palettes": -(-ligne.quantite // ligne.produit.qte_par_palette)}
        for ligne in commande.lignes.select_related("produit")
    ]
    return rendre_pdf(
        request,
        "documents/bon_commande.html",
        {"commande": commande, "lignes": lignes},
        f"bon-de-commande-{commande.numero}.pdf",
    )
