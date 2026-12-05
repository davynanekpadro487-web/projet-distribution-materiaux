"""Clients (F-04, F-08) côté commercial, crédit (RG-15) côté administrateur."""

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts.services import reinitialiser_mot_de_passe
from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Parametres
from apps.core.navigation import ECRANS
from apps.core.permissions import role_requis

from . import services
from .forms import FormulaireCredit, FormulaireFiche, FormulaireInvitation
from .models import Client, Invitation, TypeClient

ROLES_CLIENTS = ECRANS["clients"].roles
ROLES_CREDIT = ECRANS["clients-credit"].roles

FILTRES_COMPTE = {
    "attente": ("Comptes en attente", Q(compte_valide=False, utilisateur__isnull=False)),
    "portail": ("Sur le portail", Q(utilisateur__isnull=False)),
    "sans": ("Sans compte portail", Q(utilisateur__isnull=True)),
}


def _clients_filtres(request):
    texte = request.GET.get("q", "").strip()
    type_ = request.GET.get("type", "")
    compte = request.GET.get("compte", "")
    clients = Client.objects.select_related("utilisateur").annotate(nb_commandes=Count("commandes"))
    if texte:
        clients = clients.filter(
            Q(nom_raison__icontains=texte) | Q(contact__icontains=texte) | Q(adresse_livraison__icontains=texte)
        )
    if type_ in TypeClient.values:
        clients = clients.filter(type=type_)
    if compte in FILTRES_COMPTE:
        clients = clients.filter(FILTRES_COMPTE[compte][1])
    lignes = [{"client": c, "encours": services.encours(c)} for c in clients.order_by("nom_raison")]
    return lignes, {"q": texte, "type": type_, "compte": compte}


@role_requis(*ROLES_CLIENTS)
def liste(request):
    """Clients : recherche, filtres, encours et état du compte portail (F-08, F-13)."""
    lignes, filtres = _clients_filtres(request)
    return render(
        request,
        "clients/liste.html",
        {
            "lignes": lignes,
            "filtres": filtres,
            "types": TypeClient.choices,
            "filtres_compte": [(k, v[0]) for k, v in FILTRES_COMPTE.items()],
            "nb_attente": Client.objects.filter(compte_valide=False, utilisateur__isnull=False).count(),
        },
    )


@role_requis(*ROLES_CLIENTS)
def nouveau(request):
    form = FormulaireFiche(request.POST or None, initial={"type": TypeClient.SOCIETE})
    if request.method == "POST" and form.is_valid():
        client = services.enregistrer_fiche(request.user, Client(), form.cleaned_data)
        messages.success(request, f"Client {client.nom_raison} créé. L'administrateur fixera son crédit.")
        return redirect("clients:fiche", client.pk)
    return render(request, "clients/nouveau.html", {"form": form}, status=400 if form.errors else 200)


@role_requis(*ROLES_CLIENTS)
def fiche(request, pk):
    """Fiche client : coordonnées, crédit (lecture), compte portail, historique des commandes (F-08)."""
    client = get_object_or_404(Client.objects.select_related("utilisateur"), pk=pk)
    initial = {c: getattr(client, c) for c in services.CHAMPS_FICHE}
    form = FormulaireFiche(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        services.enregistrer_fiche(request.user, client, form.cleaned_data)
        messages.success(request, "Fiche enregistrée.")
        return redirect("clients:fiche", client.pk)
    encours = services.encours(client)
    commandes = client.commandes.order_by("-date")
    return render(
        request,
        "clients/fiche.html",
        {
            "client": client,
            "form": form,
            "encours": encours,
            "pct_encours": min(100, round(encours * 100 / client.plafond_credit, 1)) if client.plafond_credit else 0,
            "depasse": client.plafond_credit and encours > client.plafond_credit,
            "commandes": commandes,
            "invitation": getattr(client, "invitation", None),
        },
        status=400 if form.errors else 200,
    )


@require_POST
@role_requis(*ROLES_CLIENTS)
def valider(request, pk):
    client = get_object_or_404(Client, pk=pk)
    try:
        services.valider_compte(request.user, client)
        messages.success(request, f"Compte de {client.nom_raison} validé : le client peut commander.")
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
    return redirect("clients:fiche", client.pk)


@require_POST
@role_requis(*ROLES_CLIENTS)
def mot_de_passe(request, pk):
    client = get_object_or_404(Client.objects.select_related("utilisateur"), pk=pk, utilisateur__isnull=False)
    try:
        secret = reinitialiser_mot_de_passe(request.user, client.utilisateur)
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
        return redirect("clients:fiche", client.pk)
    return render(
        request,
        "accounts/mot_de_passe_provisoire.html",
        {
            "compte": client.utilisateur,
            "mot_de_passe": secret,
            "retour_url": reverse("clients:fiche", args=[client.pk]),
            "retour_libelle": client.nom_raison,
        },
    )


@role_requis(*ROLES_CLIENTS)
def invitations(request):
    """Liens d'inscription au portail : signés, à durée limitée (Paramètres, Q23), à usage unique (F-04, NF-02)."""
    form = FormulaireInvitation(request.POST or None)
    lien = None
    if request.method == "POST" and form.is_valid():
        invitation = services.creer_invitation(request.user, form.cleaned_data["destinataire"])
        lien = request.build_absolute_uri(reverse("portal:inscription", args=[services.jeton_signe(invitation)]))
        form = FormulaireInvitation()
    instant = maintenant()
    recentes = Invitation.objects.select_related("cree_par", "client").order_by("-cree_le")[:20]
    return render(
        request,
        "clients/invitations.html",
        {
            "form": form,
            "lien": lien,
            "invitations": recentes,
            "maintenant": instant,
            "duree": Parametres.courants().duree_invitation_jours,
        },
    )


@role_requis(*ROLES_CREDIT)
def credit(request):
    """Plafonds, remises, délais et paiement différé de tous les clients (RG-15)."""
    lignes, filtres = _clients_filtres(request)
    return render(request, "clients/credit.html", {"lignes": lignes, "filtres": filtres, "types": TypeClient.choices})


@role_requis(*ROLES_CREDIT)
def credit_modifier(request, pk):
    client = get_object_or_404(Client, pk=pk)
    societe = client.type == TypeClient.SOCIETE
    form = FormulaireCredit(
        request.POST or None,
        initial={
            "plafond_credit": client.plafond_credit,
            "remise": client.remise,
            "delai_paiement_jours": client.delai_paiement_jours,
            # Un particulier n'a jamais le différé (RG-15) : la case grisée vaut « non », même si une
            # donnée reprise dit le contraire, et l'enregistrement la remet d'aplomb.
            "paiement_differe_autorise": client.paiement_differe_autorise and societe,
        },
    )
    if not societe:
        form.fields["paiement_differe_autorise"].disabled = True
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            services.modifier_credit(
                request.user,
                client,
                d["plafond_credit"],
                d["remise"],
                d["delai_paiement_jours"],
                d["paiement_differe_autorise"],
            )
        except ErreurMetier as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(request, f"Crédit de {client.nom_raison} enregistré.")
            return redirect("clients:credit")
    return render(
        request,
        "clients/credit_modifier.html",
        {
            "client": client,
            "form": form,
            "encours": services.encours(client),
        },
        status=400 if form.errors else 200,
    )
