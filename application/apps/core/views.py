"""Vues du socle : coques d'écran, journal des actions (F-05), robots.txt (NF-02)."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from .forms import FormulaireParametres
from .models import Action, JournalAction, Parametres
from .navigation import ECRANS
from .permissions import role_requis
from .recherche import rechercher
from .roles import ADMINISTRATEUR, COMMERCIAL, GERANT, MAGASINIER
from .services import modifier_parametres


def vue_coque(cle):
    """Fabrique la vue d'un écran pas encore livré : vrai titre, état vide sobre, rôle vérifié."""
    ecran = ECRANS[cle]

    @role_requis(*ecran.roles)
    def coque(request):
        return render(request, "core/coque.html", {"ecran": ecran, "cle": cle, "gabarit": ecran.gabarit})

    coque.__name__ = f"coque_{cle.replace('-', '_')}"
    coque.roles_requis = ecran.roles
    return coque


@require_GET
@role_requis(GERANT, ADMINISTRATEUR)
def journal(request):
    """Journal des actions en lecture seule, filtrable par utilisateur, action et date (F-05)."""
    actions = JournalAction.objects.select_related("utilisateur")
    filtres = {
        "utilisateur": request.GET.get("utilisateur", ""),
        "action": request.GET.get("action", ""),
        "date": request.GET.get("date", ""),
    }
    if filtres["utilisateur"].isdigit():
        actions = actions.filter(utilisateur_id=int(filtres["utilisateur"]))
    if filtres["action"] in Action.values:
        actions = actions.filter(action=filtres["action"])
    jour = parse_date(filtres["date"]) if filtres["date"] else None
    if jour:
        actions = actions.filter(date__date=jour)

    page = Paginator(actions, 50).get_page(request.GET.get("page"))
    contexte = {
        "page": page,
        "filtres": filtres,
        "filtre_actif": any(filtres.values()),
        "utilisateurs": get_user_model().objects.order_by("username"),
        "choix_actions": Action.choices,
    }
    gabarit = "core/_journal_tableau.html" if request.htmx else "core/journal.html"
    return render(request, gabarit, contexte)


@require_GET
def robots_txt(request):
    """Aucune page indexable : le portail est privé (NF-02)."""
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")


@require_GET
@role_requis(GERANT, ADMINISTRATEUR, COMMERCIAL, MAGASINIER)
def recherche(request):
    """Recherche globale de l'en-tête (F-13), limitée aux catégories du rôle."""
    texte = request.GET.get("q", "").strip()
    groupes = rechercher(request.user, texte)
    return render(
        request,
        "core/recherche.html",
        {
            "texte": texte,
            "groupes": groupes,
            "nb": sum(len(g.resultats) for g in groupes),
        },
    )


@role_requis(*ECRANS["seuils"].roles)
def parametres(request):
    """Seuils et alertes, modifiables par l'administrateur, chaque changement au journal."""
    form = FormulaireParametres(request.POST or None, instance=Parametres.courants())
    if request.method == "POST" and form.is_valid():
        modifier_parametres(request.user, form)
        messages.success(request, "Paramètres enregistrés.")
        return redirect("core:parametres")
    return render(request, "core/parametres.html", {"form": form}, status=400 if form.errors else 200)


@require_GET
def service_worker(request):
    """Service worker servi à la racine pour couvrir la tournée et le dépôt (NF-06)."""
    from django.conf import settings
    from django.template.loader import render_to_string

    version = getattr(settings, "AYKAN_VERSION_HORS_LIGNE", "1")
    reponse = HttpResponse(
        render_to_string("sw.js", {"version": version}, request=request),
        content_type="application/javascript; charset=utf-8",
    )
    reponse["Service-Worker-Allowed"] = "/"
    reponse["Cache-Control"] = "no-cache"
    return reponse


@require_GET
def manifeste(request):
    """Manifeste de l'application web : nom, couleurs, page de départ."""
    from django.http import JsonResponse
    from django.urls import reverse

    return JsonResponse(
        {
            "name": "AYKAN Gestion",
            "short_name": "AYKAN",
            "lang": "fr",
            "start_url": reverse("accounts:accueil"),
            "display": "standalone",
            "background_color": "#f7fafd",
            "theme_color": "#1a5c8c",
        },
        content_type="application/manifest+json",
        json_dumps_params={"ensure_ascii": False},
    )


@require_GET
def hors_ligne(request):
    """Page affichée hors ligne quand l'écran demandé n'a pas été gardé en cache."""
    return render(request, "hors_ligne.html")
