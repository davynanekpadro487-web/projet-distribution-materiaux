"""Livraisons : planification (F-36), camions (F-11), tournée et confirmation du chauffeur (F-37, F-38, F-42)."""

import uuid
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.core.choix import CanalPaiement
from apps.core.exceptions import ErreurMetier
from apps.core.forms import EntierLisibleField, FormulaireAykan
from apps.core.horloge import aujourd_hui
from apps.core.navigation import ECRANS
from apps.core.permissions import connexion_requise, refus_document, role_requis
from apps.core.roles import CHAUFFEUR, COMMERCIAL, MAGASINIER
from apps.core.templatetags.typo import milliers
from apps.core.terrain import MESSAGE_DEJA_RECUE, DejaRecue, reussite, une_seule_fois
from apps.orders.models import Commande, StatutCommande
from apps.payments.models import Encaissement
from apps.payments.services import enregistrer_encaissement

from . import services
from .models import TERMINEES, Camion, Chauffeur, Livraison, StatutLivraison

S = StatutCommande
JOURS_POUR_ENCAISSER = 7  # une livraison non encaissée reste proposée au chauffeur une semaine (audit N1)


def _jours(nombre=3):
    debut = aujourd_hui()
    return [debut + timedelta(days=i) for i in range(nombre)]


# ---------------------------------------------------------------- planification (commercial, gérant)


class FormulairePlanification(FormulaireAykan):
    jour = forms.DateField(label="Jour", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    heure = forms.TimeField(label="Heure prévue", required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    camion = forms.ModelChoiceField(label="Camion", queryset=Camion.objects.all(), empty_label="Choisir un camion")
    chauffeur = forms.ModelChoiceField(
        label="Chauffeur",
        queryset=Chauffeur.objects.filter(utilisateur__is_active=True),
        empty_label="Choisir un chauffeur",
    )

    def __init__(self, *args, restes=(), **kwargs):
        """``restes`` : [(ligne, reste à planifier)] pour saisir les quantités de ce tour (Q41) ; vide sinon."""
        super().__init__(*args, **kwargs)
        self.restes = list(restes)
        for ligne, reste in self.restes:
            nom = f"qte_{ligne.pk}"
            m2 = ligne.produit.unite == "M2"
            self.fields[nom] = EntierLisibleField(
                label=f"{ligne.produit.code} pour ce tour",
                required=False,
                max_value=reste,
                help_text=f"Reste à planifier : {milliers(reste)}{' m²' if m2 else ''}.",
            )
            self.fields[nom].unite = "m²" if m2 else "pièces"
            self.fields[nom].widget.attrs.update({"class": "ak-input", "aria-describedby": f"id_{nom}-aide"})

    def champs_quantites(self):
        return [self[f"qte_{ligne.pk}"] for ligne, _ in self.restes]

    def quantites(self):
        """Quantités de ce tour, ou None : tout le reste part dans ce camion."""
        if not self.restes:
            return None
        return {ligne.pk: self.cleaned_data.get(f"qte_{ligne.pk}") or 0 for ligne, _ in self.restes}


@role_requis(*ECRANS["livraisons"].roles)
def planification(request):
    """Camions × jours avec la charge en palettes ; commandes validées à planifier (F-36)."""
    from apps.orders.services import accord_requis

    jours = _jours()
    tous_camions = list(Camion.objects.prefetch_related("chauffeurs"))
    capacite_max = max((camion.capacite for camion in tous_camions), default=0)
    a_planifier = []
    for c in (
        Commande.objects.filter(statut__in=[S.EN_ATTENTE, *services.STATUTS_PLANIFIABLES], mode_reception="LIVRAISON")
        .select_related("client")
        .prefetch_related("lignes__produit")
        .order_by("date")
    ):
        restes = [(ligne, reste) for ligne, reste in services.reste_a_planifier(c) if reste]
        if not restes:
            continue  # tout est confié à un camion
        palettes = sum(services.palettes_ligne(ligne.produit, reste) for ligne, reste in restes)
        a_planifier.append(
            {
                "c": c,
                "restes": restes,
                "palettes": palettes,
                "planifiable": c.statut in services.STATUTS_PLANIFIABLES,
                "accord_requis": c.statut == S.EN_ATTENTE and accord_requis(c),
                "deja_planifie": c.livraisons.exists(),
                "trop_gros": bool(capacite_max) and palettes > capacite_max,
            }
        )
    camions = []
    for camion in tous_camions:
        colonnes = []
        for jour in jours:
            livraisons = (
                Livraison.objects.filter(camion=camion, date=jour)
                .exclude(statut=StatutLivraison.REFUSEE)
                .select_related("commande__client")
                .prefetch_related("lignes__ligne_commande__produit")
            )
            charge = services.charge(camion, jour)
            colonnes.append(
                {
                    "jour": jour,
                    "livraisons": [
                        {
                            "l": livraison,
                            "palettes": sum(
                                services.palettes_ligne(x.ligne_commande.produit, x.qte_chargee)
                                for x in livraison.lignes.all()
                            ),
                            "tour": _rang_du_tour(livraison),
                        }
                        for livraison in livraisons
                    ],
                    "charge": charge,
                    "pct": min(100, round(charge * 100 / camion.capacite)),
                    "disponible": services.camion_disponible(camion, jour),
                }
            )
        camions.append(
            {
                "camion": camion,
                "colonnes": colonnes,
                "chauffeur": camion.chauffeurs.filter(utilisateur__is_active=True).first(),
            }
        )

    numero = request.POST.get("commande") or request.GET.get("commande")
    choisie = next((x for x in a_planifier if x["c"].numero == numero and x["planifiable"]), None)
    form = None
    if choisie:
        initial = {"jour": choisie["c"].date_souhaitee or jours[1]}
        # Camion proposé (Q41) : le premier camion disponible où la commande tient, pour regrouper les petites
        # commandes ; sinon celui qui a le plus de place libre ce jour-là, pour un premier tour bien rempli.
        disponibles = [x for x in camions if services.camion_disponible(x["camion"], initial["jour"])] or camions

        def libre(x):
            return x["camion"].capacite - services.charge(x["camion"], initial["jour"])

        premier = next((x for x in disponibles if libre(x) >= choisie["palettes"]), None) or max(
            disponibles, key=libre, default=None
        )
        places = 0
        if premier:
            initial["camion"] = premier["camion"].pk
            if premier["chauffeur"]:
                initial["chauffeur"] = premier["chauffeur"].pk
            places = premier["camion"].capacite - services.charge(premier["camion"], initial["jour"])
        # Quantités de ce tour (Q41) : commande déjà en partie planifiée, plus grosse que la place libre, ou demandé.
        repartir = bool(
            request.POST.get("repartir")
            or request.GET.get("repartir")
            or choisie["deja_planifie"]
            or choisie["palettes"] > places
        )
        if repartir:
            proposition = services.proposition_de_tour(choisie["restes"], max(places, 0))
            initial.update({f"qte_{pk}": qte for pk, qte in proposition.items()})
        choisie["repartir"] = repartir
        form = FormulairePlanification(
            request.POST or None, initial=initial, restes=choisie["restes"] if repartir else ()
        )
        if request.method == "POST" and request.user.role == COMMERCIAL and form.is_valid():
            d = form.cleaned_data
            try:
                services.planifier_livraison(
                    request.user, choisie["c"], d["camion"], d["chauffeur"], d["jour"], d["heure"], form.quantites()
                )
            except ErreurMetier as erreur:
                form.add_error(None, str(erreur))
            else:
                reste = sum(r for _, r in services.reste_a_planifier(choisie["c"]))
                messages.success(
                    request,
                    f"{numero} planifiée le {d['jour']:%d/%m} sur {d['camion'].immatriculation}"
                    + (" ; le reste est à planifier sur un autre tour." if reste else "."),
                )
                return redirect("deliveries:planification")
    return render(
        request,
        "deliveries/planification.html",
        {
            "jours": jours,
            "a_planifier": a_planifier,
            "camions": camions,
            "choisie": choisie,
            "form": form,
            "commercial": request.user.role == COMMERCIAL,
        },
        status=400 if form is not None and form.errors else 200,
    )


def _rang_du_tour(livraison):
    """« Tour 2 » quand la commande se livre en plusieurs tours (Q41), None sinon."""
    tours = list(livraison.commande.livraisons.order_by("pk").values_list("pk", flat=True))
    if len(tours) == 1 and not any(reste for _, reste in services.reste_a_planifier(livraison.commande)):
        return None
    return tours.index(livraison.pk) + 1


# ---------------------------------------------------------------- camions (administrateur)


class FormulaireCamion(FormulaireAykan):
    immatriculation = forms.CharField(label="Immatriculation", max_length=16, help_text="Par exemple AB-1234-CI.")
    capacite = forms.IntegerField(label="Capacité", min_value=1, max_value=60)
    disponible = forms.BooleanField(label="Disponible", required=False)
    indisponible_jusqu_au = forms.DateTimeField(
        label="Indisponible jusqu'au",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    motif = forms.CharField(label="Motif", max_length=120, required=False, help_text="Vidange, panne, réparation…")
    chauffeurs = forms.ModelMultipleChoiceField(
        label="Chauffeurs",
        required=False,
        widget=forms.CheckboxSelectMultiple,
        queryset=Chauffeur.objects.filter(utilisateur__is_active=True),
    )


@role_requis(*ECRANS["camions"].roles)
def camions(request):
    from apps.core.models import Parametres

    pk = request.GET.get("camion") or request.POST.get("camion")
    camion = get_object_or_404(Camion, pk=pk) if pk and pk.isdigit() else None
    nouveau = request.GET.get("nouveau") or (request.method == "POST" and not camion)
    form = None
    if camion or nouveau:
        initial = (
            {
                "immatriculation": camion.immatriculation,
                "capacite": camion.capacite,
                "disponible": camion.disponible,
                "indisponible_jusqu_au": camion.indisponible_jusqu_au,
                "motif": camion.motif_indisponibilite,
                "chauffeurs": list(camion.chauffeurs.values_list("pk", flat=True)),
            }
            if camion
            else {"capacite": Parametres.courants().capacite_camion_palettes, "disponible": True}
        )
        form = FormulaireCamion(request.POST or None, initial=initial)
        if request.method == "POST" and form.is_valid():
            d = form.cleaned_data
            try:
                services.enregistrer_camion(
                    request.user,
                    camion or Camion(),
                    d["immatriculation"],
                    d["capacite"],
                    d["disponible"],
                    d["indisponible_jusqu_au"],
                    d["motif"],
                    d["chauffeurs"],
                )
            except ErreurMetier as erreur:
                form.add_error("immatriculation", str(erreur))
            else:
                messages.success(request, "Camion enregistré.")
                return redirect("deliveries:camions")
    return render(
        request,
        "deliveries/camions.html",
        {
            "camions": Camion.objects.prefetch_related("chauffeurs__utilisateur"),
            "camion": camion,
            "form": form,
            "aujourdhui_dispo": {c.pk: services.camion_disponible(c, aujourd_hui()) for c in Camion.objects.all()},
        },
        status=400 if form is not None and form.errors else 200,
    )


# ---------------------------------------------------------------- terrain chauffeur


def _chauffeur(request):
    """Fiche chauffeur du compte connecté, créée au besoin (compte créé hors de l'écran des comptes)."""
    chauffeur, _ = Chauffeur.objects.get_or_create(
        utilisateur=request.user, defaults={"nom": request.user.nom_affiche, "contact": request.user.telephone}
    )
    return chauffeur


@require_GET
@role_requis(CHAUFFEUR)
def tournee(request):
    """Tournée du jour : livraisons, adresse, contact, produits, montant à encaisser (F-37)."""
    chauffeur = _chauffeur(request)
    livraisons = list(services.livraisons_du_chauffeur(chauffeur, aujourd_hui()))
    cartes = [
        {
            "l": livraison,
            "a_encaisser": services.montant_a_encaisser(livraison),
            "dernier": services.est_dernier_tour(livraison),
            "palettes": sum(
                services.palettes_ligne(x.ligne_commande.produit, x.qte_chargee) for x in livraison.lignes.all()
            ),
            "faite": livraison.statut
            in (StatutLivraison.LIVREE, StatutLivraison.LIVREE_PARTIELLEMENT, StatutLivraison.REFUSEE),
        }
        for livraison in livraisons
    ]
    # En cours d'abord, puis les livraisons à venir par heure, les livraisons faites en bas (maquette Tournee).
    cartes.sort(
        key=lambda c: (
            c["faite"],
            c["l"].statut != StatutLivraison.EN_COURS,
            c["l"].heure_prevue.isoformat() if c["l"].heure_prevue else "99",
        )
    )
    a_faire = [c for c in cartes if not c["faite"]]
    return render(
        request,
        "deliveries/tournee.html",
        {
            "ecran": ECRANS["tournee"],
            "chauffeur": chauffeur,
            "cartes": cartes,
            "nb_livrees": sum(1 for c in cartes if c["faite"]),
            "total_a_encaisser": sum(c["a_encaisser"] for c in a_faire),
            "courante": next((c for c in a_faire if c["l"].statut == StatutLivraison.EN_COURS), None),
        },
    )


class FormulaireEncaissement(FormulaireAykan):
    montant = EntierLisibleField(label="Montant reçu", min_value=1)
    canal = forms.ChoiceField(label="Mode de paiement", choices=CanalPaiement.choices, widget=forms.RadioSelect)
    reference = forms.CharField(
        label="Référence de la transaction",
        max_length=60,
        required=False,
        help_text="Obligatoire pour Wave ou Orange Money.",
    )
    uuid_client = forms.UUIDField(widget=forms.HiddenInput)

    def clean(self):
        d = super().clean()
        if d.get("canal") in ("WAVE", "ORANGE_MONEY") and not (d.get("reference") or "").strip():
            self.add_error("reference", "Saisissez la référence de la transaction.")
        return d


@role_requis(CHAUFFEUR)
def confirmer(request, uuid_livraison):
    """Confirmer la livraison : quantités, écart, preuve, encaissement (F-38, F-42, RG-06, RG-12)."""
    chauffeur = _chauffeur(request)
    livraison = get_object_or_404(
        Livraison.objects.select_related("commande__client"), uuid_client=uuid_livraison, chauffeur=chauffeur
    )
    lignes = list(livraison.lignes.select_related("ligne_commande__produit"))
    dernier = services.est_dernier_tour(livraison)
    # En plusieurs tours, seul le dernier encaisse, et pour toute la commande (RG-23, Q41).
    a_la_livraison = livraison.commande.mode_reglement == "A_LA_LIVRAISON" and dernier
    form_enc = None
    if a_la_livraison:
        form_enc = FormulaireEncaissement(
            request.POST if request.method == "POST" else None,
            initial={
                "montant": services.montant_a_encaisser(livraison),
                "uuid_client": uuid.uuid4(),
                "canal": livraison.commande.canal_paiement_prevu or "ESPECES",
            },
        )
    erreur = None
    saisies = {}
    for ligne in lignes:
        brut = (request.POST.get(f"livree-{ligne.pk}") or str(ligne.qte_chargee)).replace(" ", "").replace(" ", "")
        saisies[ligne.pk] = (int(brut) if brut.isdigit() else -1, request.POST.get(f"motif-{ligne.pk}", ""))
    if request.method == "POST":
        encaissement = None
        if form_enc is not None:
            if form_enc.is_valid():
                encaissement = dict(form_enc.cleaned_data)
            else:
                erreur = "Vérifiez l'encaissement : montant, mode de paiement et référence."
        if erreur is None:
            try:
                une_seule_fois(
                    request,
                    "confirmation_livraison",
                    lambda: services.confirmer_livraison(
                        request.user,
                        livraison,
                        saisies,
                        request.POST.get("nom_receptionnaire", ""),
                        signature=request.POST.get("signature", ""),
                        photo=request.FILES.get("photo"),
                        encaissement=encaissement,
                    ),
                )
            except DejaRecue:
                messages.info(request, MESSAGE_DEJA_RECUE)
                return reussite(request, reverse("deliveries:tournee"))
            except ErreurMetier as e:
                erreur = str(e)
            else:
                messages.success(request, f"Livraison de {livraison.commande.numero} confirmée.")
                return reussite(request, reverse("deliveries:tournee"))
    return render(
        request,
        "deliveries/confirmer.html",
        {
            "livraison": livraison,
            "commande": livraison.commande,
            "lignes": [
                {
                    "l": ligne,
                    "saisie": saisies[ligne.pk][0] if saisies[ligne.pk][0] >= 0 else ligne.qte_chargee,
                    "motif": saisies[ligne.pk][1],
                }
                for ligne in lignes
            ],
            "motifs": services.MOTIFS_ECART,
            "form_enc": form_enc,
            "erreur": erreur,
            "prevu": services.montant_a_encaisser(livraison),
            "tours_precedents": services.montant_tours_precedents(livraison) if dernier else 0,
            "dernier": dernier,
            "nom_receptionnaire": request.POST.get("nom_receptionnaire", ""),
        },
        status=400 if erreur else 200,
    )


@role_requis(CHAUFFEUR)
def encaissements_chauffeur(request):
    """Encaissements du jour, espèces à remettre, livraisons encore à encaisser (F-42, audit N1)."""
    chauffeur = _chauffeur(request)
    jour = aujourd_hui()
    du_jour = Encaissement.objects.filter(chauffeur=chauffeur, date__date=jour).select_related(
        "livraison__commande__client"
    )
    # Livraisons à encaisser : celles du jour, et celles des 7 derniers jours restées sans encaissement, tant que
    # le commercial n'a pas passé le dû en créance (audit N1).
    a_encaisser = []
    for livraison in (
        Livraison.objects.filter(
            chauffeur=chauffeur,
            date__range=(jour - timedelta(days=JOURS_POUR_ENCAISSER), jour),
            statut__in=TERMINEES,
            tour_intermediaire=False,  # en plusieurs tours, tout s'encaisse au dernier (Q41)
            commande__mode_reglement="A_LA_LIVRAISON",
            commande__facture__isnull=False,
            encaissements__isnull=True,
        )
        .exclude(commande__facture__creances__isnull=False)
        .select_related("commande__client")
        .order_by("date", "confirmee_le")
    ):
        livraison.anterieure = livraison.date < jour
        a_encaisser.append(livraison)
    numero = request.POST.get("livraison") or request.GET.get("livraison")
    choisie = next(
        (livraison for livraison in a_encaisser if str(livraison.uuid_client) == numero),
        a_encaisser[0] if a_encaisser else None,
    )
    form = None
    if choisie:
        form = FormulaireEncaissement(
            request.POST or None,
            initial={
                "montant": services.montant_a_encaisser(choisie),
                "uuid_client": uuid.uuid4(),
                "canal": choisie.commande.canal_paiement_prevu or "ESPECES",
            },
        )
        if request.method == "POST" and form.is_valid():
            d = form.cleaned_data
            try:
                une_seule_fois(
                    request,
                    "encaissement",
                    lambda: enregistrer_encaissement(
                        request.user, choisie, d["montant"], d["canal"], d["reference"], d["uuid_client"]
                    ),
                )
            except DejaRecue:
                messages.info(request, MESSAGE_DEJA_RECUE)
                return reussite(request, reverse("deliveries:encaissements"))
            except ErreurMetier as erreur:
                form.add_error(None, str(erreur))
            else:
                messages.success(request, f"Encaissement de {choisie.commande.numero} enregistré.")
                return reussite(request, reverse("deliveries:encaissements"))
    ecarts = Encaissement.objects.filter(
        chauffeur=chauffeur, confirme=True, ecart_resolu=False, montant_remis__isnull=False
    ).select_related("livraison__commande")
    livrees_sans_encaissement = Livraison.objects.filter(
        chauffeur=chauffeur,
        date=jour,
        commande__mode_reglement="DIFFERE",
        statut__in=[StatutLivraison.LIVREE, StatutLivraison.LIVREE_PARTIELLEMENT],
    ).select_related("commande__client")
    return render(
        request,
        "deliveries/encaissements.html",
        {
            "ecran": ECRANS["encaissements-chauffeur"],
            "chauffeur": chauffeur,
            "du_jour": du_jour,
            "total": du_jour.aggregate(t=Sum("montant"))["t"] or 0,
            "especes": du_jour.filter(canal="ESPECES").aggregate(t=Sum("montant"))["t"] or 0,
            "mobile": du_jour.exclude(canal="ESPECES").aggregate(t=Sum("montant"))["t"] or 0,
            "a_encaisser": a_encaisser,
            "choisie": choisie,
            "form": form,
            "ecarts": [e for e in ecarts if e.montant != e.montant_remis],
            "differees": livrees_sans_encaissement,
        },
        status=400 if form is not None and form.errors else 200,
    )


@role_requis(MAGASINIER)
def remise(request, numero):
    """Remise au client d'une commande en retrait au dépôt, avec sa preuve (F-16, RG-12, audit N2, Q70)."""
    commande = get_object_or_404(services.retraits_a_remettre(), numero=numero)
    erreur = None
    if request.method == "POST":
        try:
            une_seule_fois(
                request,
                "remise_au_depot",
                lambda: services.remettre_au_depot(
                    request.user,
                    commande,
                    request.POST.get("nom_receptionnaire", ""),
                    signature=request.POST.get("signature", ""),
                    photo=request.FILES.get("photo"),
                ),
            )
        except DejaRecue:
            messages.info(request, MESSAGE_DEJA_RECUE)
            return redirect("stock:sorties")
        except ErreurMetier as e:
            erreur = str(e)
        else:
            messages.success(request, f"{commande.numero} remise au client : la facture est émise.")
            return redirect("stock:sorties")
    return render(
        request,
        "deliveries/remise.html",
        {
            "commande": commande,
            "lignes": commande.lignes.select_related("produit"),
            "erreur": erreur,
            "nom_receptionnaire": request.POST.get("nom_receptionnaire", ""),
        },
        status=400 if erreur else 200,
    )


@require_GET
@role_requis(CHAUFFEUR)
def profil(request):
    chauffeur = _chauffeur(request)
    return render(request, "deliveries/profil.html", {"ecran": ECRANS["profil-chauffeur"], "chauffeur": chauffeur})


@require_GET
@connexion_requise
def bon_de_livraison(request, uuid_livraison):
    """Bon de livraison au format PDF (F-41), avec la signature du réceptionnaire (audit B8)."""
    import base64

    from apps.core.pdf import rendre_pdf

    livraison = get_object_or_404(
        Livraison.objects.select_related("commande__client", "camion", "chauffeur"), uuid_client=uuid_livraison
    )
    refus = refus_document(request, livraison.commande.client, livraison.chauffeur)
    if refus:
        return refus
    signature = ""
    if livraison.signature:
        with livraison.signature.open("rb") as fichier:
            signature = "data:image/png;base64," + base64.b64encode(fichier.read()).decode()
    return rendre_pdf(
        request,
        "documents/bon_livraison.html",
        {
            "livraison": livraison,
            "lignes": livraison.lignes.select_related("ligne_commande__produit"),
            "signature": signature,
        },
        f"bon-de-livraison-{livraison.commande.numero}.pdf",
    )


class FormulaireIncident(FormulaireAykan):
    nature = forms.ChoiceField(label="Que se passe-t-il ?", choices=services.INCIDENTS, widget=forms.RadioSelect)
    note = forms.CharField(
        label="Précision",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ex. client injoignable, rappel à 14 h"}),
    )


@role_requis(CHAUFFEUR)
def incident(request, uuid_livraison):
    """Signaler un incident : client absent, retard, chantier inaccessible (F-40), aussi hors ligne."""
    chauffeur = _chauffeur(request)
    livraison = get_object_or_404(
        Livraison.objects.select_related("commande__client"), uuid_client=uuid_livraison, chauffeur=chauffeur
    )
    form = FormulaireIncident(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            une_seule_fois(
                request, "incident", lambda: services.signaler_incident(request.user, livraison, d["nature"], d["note"])
            )
        except DejaRecue:
            messages.info(request, MESSAGE_DEJA_RECUE)
            return reussite(request, reverse("deliveries:tournee"))
        except ErreurMetier as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(request, f"Incident signalé sur {livraison.commande.numero} : le bureau est prévenu.")
            return reussite(request, reverse("deliveries:tournee"))
    return render(
        request, "deliveries/incident.html", {"livraison": livraison, "form": form}, status=400 if form.errors else 200
    )


TYPES_DE_PREUVE = {"signature": "signature", "photo": "preuve"}


@require_GET
@connexion_requise
def preuve(request, uuid_livraison, nature):
    """Signature ou photo du bon signé, après la règle des documents (RG-12, NF-02, audit A8, Q39).

    Les preuves ne sont jamais servies directement depuis ``media/`` : leur nom est prévisible, et le serveur
    web les rendrait publiques. Ici : le bureau, le client de la commande et le chauffeur de la livraison.
    """
    import mimetypes

    from django.http import FileResponse, Http404

    if nature not in TYPES_DE_PREUVE:
        raise Http404
    livraison = get_object_or_404(
        Livraison.objects.select_related("commande__client", "chauffeur"), uuid_client=uuid_livraison
    )
    refus = refus_document(request, livraison.commande.client, livraison.chauffeur)
    if refus:
        return refus
    fichier = getattr(livraison, TYPES_DE_PREUVE[nature])
    if not fichier:
        raise Http404
    type_mime = mimetypes.guess_type(fichier.name)[0] or ""
    if type_mime not in ("image/png", "image/jpeg"):
        raise Http404  # preuve antérieure au contrôle des images (audit A7) : on ne la sert pas comme une page
    try:
        contenu = fichier.open("rb")
    except FileNotFoundError:
        raise Http404
    reponse = FileResponse(contenu, content_type=type_mime)
    reponse["Content-Disposition"] = f'inline; filename="{livraison.commande.numero}-{nature}.{type_mime[6:]}"'
    reponse["Cache-Control"] = "private, no-store"
    return reponse
