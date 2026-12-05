"""Connexion (F-01), comptes et rôles (F-02, F-03), mot de passe provisoire (F-06)."""

from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.core.exceptions import ErreurMetier
from apps.core.navigation import accueil_du_role
from apps.core.permissions import role_requis
from apps.core.roles import ADMINISTRATEUR, CLIENT, ROLES_INTERNES

from . import services
from .forms import FormulaireChangementMdp, FormulaireCompte, FormulaireConnexion


class Connexion(auth_views.LoginView):
    template_name = "accounts/connexion.html"
    authentication_form = FormulaireConnexion
    redirect_authenticated_user = True


class Deconnexion(auth_views.LogoutView):
    http_method_names = ["post", "options"]


@require_GET
@login_required
def accueil(request):
    """Envoie chaque rôle sur sa page : gérant → tableau de bord, chauffeur → tournée…"""
    url = accueil_du_role(request.user.role)
    if not url:
        return render(request, "accounts/sans_role.html", status=403)
    return redirect(url)


@require_GET
def mot_de_passe_oublie(request):
    """F-06 : le mot de passe provisoire est donné par l'administrateur ou le commercial."""
    return render(request, "accounts/mot_de_passe_oublie.html")


@login_required
def changer_mdp(request):
    """Changement de mot de passe, obligatoire après un mot de passe provisoire (F-06)."""
    form = FormulaireChangementMdp(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        services.changer_mot_de_passe(request.user, form.cleaned_data["new_password1"])
        update_session_auth_hash(request, request.user)
        messages.success(request, "Mot de passe changé.")
        return redirect("accounts:accueil")
    return render(request, "accounts/changer_mdp.html", {"form": form, "oblige": request.user.doit_changer_mdp})


ORDRE_ROLES = {role: i for i, role in enumerate(ROLES_INTERNES)}


def _equipe(role=""):
    utilisateurs = get_user_model().objects.filter(groups__name__in=ROLES_INTERNES).prefetch_related("groups")
    if role in ROLES_INTERNES:
        utilisateurs = utilisateurs.filter(groups__name=role)
    utilisateurs = utilisateurs.select_related("chauffeur__camion").annotate(
        rang=Case(*[When(groups__name=r, then=Value(i)) for r, i in ORDRE_ROLES.items()], output_field=IntegerField())
    )
    return utilisateurs.order_by("-is_active", "rang", "first_name").distinct()


def _clients_du_portail():
    return (
        get_user_model()
        .objects.filter(groups__name=CLIENT)
        .select_related("client")
        .order_by("-is_active", "client__nom_raison")
    )


def _contexte_comptes(request, form=None):
    from apps.clients.models import Client

    vue = request.GET.get("vue", "equipe")
    role = request.GET.get("role", "")
    equipe = _equipe()
    return {
        "vue": "clients" if vue == "clients" else "equipe",
        "role_filtre": role if role in ROLES_INTERNES else "",
        "roles": ROLES_INTERNES,
        "membres": _equipe(role),
        "nb_equipe": equipe.count(),
        "nb_actifs": equipe.filter(is_active=True).count(),
        "nb_desactives": equipe.filter(is_active=False).count(),
        "clients_portail": _clients_du_portail(),
        "en_attente": Client.objects.filter(compte_valide=False, utilisateur__isnull=False)
        .select_related("invitation__cree_par")
        .order_by("cree_le")
        .first(),
        "form": form or FormulaireCompte(),
        "formulaire_ouvert": form is not None,
    }


@require_GET
@role_requis(ADMINISTRATEUR)
def comptes(request):
    """Comptes de l'équipe et du portail, avec le formulaire « Nouveau compte » (F-02, F-03)."""
    return render(request, "accounts/comptes.html", _contexte_comptes(request))


@require_POST
@role_requis(ADMINISTRATEUR)
def compte_nouveau(request):
    form = FormulaireCompte(request.POST)
    if form.is_valid():
        d = form.cleaned_data
        try:
            utilisateur, mot_de_passe = services.creer_compte_interne(
                request.user, d["nom_complet"], d["identifiant"], d["role"], d["telephone"], d["intitule"]
            )
        except ErreurMetier as erreur:
            form.add_error("identifiant" if "identifiant" in str(erreur) else None, str(erreur))
        else:
            return render(
                request,
                "accounts/mot_de_passe_provisoire.html",
                {
                    "compte": utilisateur,
                    "mot_de_passe": mot_de_passe,
                    "nouveau": True,
                },
            )
    return render(request, "accounts/comptes.html", _contexte_comptes(request, form), status=400)


@role_requis(ADMINISTRATEUR)
def compte_modifier(request, pk):
    utilisateur = get_object_or_404(get_user_model(), pk=pk, groups__name__in=ROLES_INTERNES)
    if request.method == "POST":
        form = FormulaireCompte(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            try:
                services.modifier_compte(
                    request.user,
                    utilisateur,
                    d["nom_complet"],
                    d["identifiant"],
                    d["role"],
                    d["telephone"],
                    d["intitule"],
                )
            except ErreurMetier as erreur:
                form.add_error("identifiant" if "identifiant" in str(erreur) else None, str(erreur))
            else:
                messages.success(request, f"Compte de {utilisateur.nom_affiche} enregistré.")
                return redirect("accounts:comptes")
    else:
        form = FormulaireCompte(
            initial={
                "nom_complet": utilisateur.nom_affiche,
                "identifiant": utilisateur.username,
                "role": utilisateur.role,
                "telephone": utilisateur.telephone,
                "intitule": utilisateur.intitule,
            }
        )
    return render(
        request, "accounts/compte.html", {"compte": utilisateur, "form": form}, status=400 if form.errors else 200
    )


def _retour_comptes(utilisateur):
    vue = "clients" if utilisateur.groups.filter(name=CLIENT).exists() else "equipe"
    return redirect(f"{reverse('accounts:comptes')}?vue={vue}")


@require_POST
@role_requis(ADMINISTRATEUR)
def compte_desactiver(request, pk):
    utilisateur = get_object_or_404(get_user_model(), pk=pk)
    try:
        services.desactiver_compte(request.user, utilisateur)
        messages.success(request, f"Compte de {utilisateur.nom_affiche} désactivé. Son historique est conservé.")
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
    return _retour_comptes(utilisateur)


@require_POST
@role_requis(ADMINISTRATEUR)
def compte_reactiver(request, pk):
    utilisateur = get_object_or_404(get_user_model(), pk=pk)
    try:
        services.reactiver_compte(request.user, utilisateur)
        messages.success(request, f"Compte de {utilisateur.nom_affiche} réactivé.")
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
    return _retour_comptes(utilisateur)


@require_POST
@role_requis(ADMINISTRATEUR)
def compte_mot_de_passe(request, pk):
    utilisateur = get_object_or_404(get_user_model(), pk=pk)
    try:
        mot_de_passe = services.reinitialiser_mot_de_passe(request.user, utilisateur)
    except ErreurMetier as erreur:
        messages.error(request, str(erreur))
        return _retour_comptes(utilisateur)
    return render(
        request, "accounts/mot_de_passe_provisoire.html", {"compte": utilisateur, "mot_de_passe": mot_de_passe}
    )
