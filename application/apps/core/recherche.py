"""Recherche globale de l'en-tête (F-13) : commandes, clients, produits, camions, comptes.

Chaque rôle ne voit que les catégories qui le concernent, avec un lien vers son écran.
"""

from dataclasses import dataclass, field

from django.db.models import Q
from django.urls import reverse

from .roles import ADMINISTRATEUR, COMMERCIAL, GERANT, MAGASINIER
from .templatetags.typo import fcfa, milliers

LIMITE = 8


@dataclass
class Groupe:
    titre: str
    resultats: list = field(default_factory=list)


@dataclass
class Resultat:
    code: str
    libelle: str
    detail: str = ""
    url: str = ""
    statut: str = ""
    classe_statut: str = ""


def rechercher(utilisateur, texte):
    """Résultats groupés par catégorie, limités à ce que le rôle peut voir (RG-22)."""
    texte = (texte or "").strip()
    if len(texte) < 2:
        return []
    role = utilisateur.role
    groupes = []
    if role in (GERANT, COMMERCIAL):
        groupes.append(_commandes(texte))
    if role in (COMMERCIAL, ADMINISTRATEUR):
        groupes.append(_clients(texte, role))
    if role in (ADMINISTRATEUR, GERANT, COMMERCIAL, MAGASINIER):
        groupes.append(_produits(texte, role))
    if role in (ADMINISTRATEUR, GERANT, COMMERCIAL):
        groupes.append(_camions(texte, role))
    if role == ADMINISTRATEUR:
        groupes.append(_comptes(texte))
        groupes.append(_matieres(texte))
    return [g for g in groupes if g.resultats]


def _commandes(texte):
    from apps.orders.models import Commande

    from .templatetags.statuts import classe_statut

    qs = (
        Commande.objects.select_related("client")
        .filter(Q(numero__icontains=texte) | Q(client__nom_raison__icontains=texte))
        .order_by("-date")[:LIMITE]
    )
    return Groupe(
        "Commandes",
        [
            Resultat(
                c.numero,
                c.client.nom_raison,
                f"{c.date:%d/%m} · {fcfa(c.total)}",
                reverse("orders:detail", args=[c.numero]),
                c.get_statut_display(),
                classe_statut(c.statut),
            )
            for c in qs
        ],
    )


def _clients(texte, role):
    from apps.clients.models import Client

    qs = Client.objects.filter(
        Q(nom_raison__icontains=texte) | Q(contact__icontains=texte) | Q(adresse_livraison__icontains=texte)
    )[:LIMITE]
    nom_url = "clients:fiche" if role == COMMERCIAL else "clients:credit_modifier"
    return Groupe(
        "Clients",
        [Resultat("", c.nom_raison, c.contact or c.get_type_display(), reverse(nom_url, args=[c.pk])) for c in qs],
    )


def _produits(texte, role):
    from apps.catalog.models import Produit
    from apps.stock.services import stock_disponible

    qs = Produit.objects.filter(Q(code__icontains=texte) | Q(designation__icontains=texte))[:LIMITE]
    resultats = []
    for p in qs:
        url = ""
        if role == ADMINISTRATEUR:
            url = f"{reverse('catalog:catalogue')}?produit={p.code}#fiche"
        elif role in (MAGASINIER, GERANT):
            url = reverse("stock:etat")
        dispo = stock_disponible(p)
        unite = p.get_unite_display() + ("s" if p.unite == "PIECE" and dispo > 1 else "")
        detail = f"{milliers(dispo)}\u00a0{unite} disponible{'s' if dispo > 1 else ''}"
        resultats.append(Resultat(p.code, p.designation, detail if p.actif else "désactivé", url))
    return Groupe("Produits", resultats)


def _camions(texte, role):
    from apps.deliveries.models import Camion

    qs = Camion.objects.filter(immatriculation__icontains=texte.replace(" ", ""))[:LIMITE]
    url = reverse("deliveries:camions") if role == ADMINISTRATEUR else reverse("deliveries:planification")
    return Groupe(
        "Camions",
        [
            Resultat(
                c.immatriculation,
                f"{c.capacite} palettes",
                "disponible" if c.disponible else (c.motif_indisponibilite or "indisponible"),
                url,
            )
            for c in qs
        ],
    )


def _comptes(texte):
    from django.contrib.auth import get_user_model

    qs = (
        get_user_model()
        .objects.filter(Q(username__icontains=texte) | Q(first_name__icontains=texte) | Q(last_name__icontains=texte))
        .exclude(groups__name="Client")[:LIMITE]
    )
    return Groupe(
        "Comptes",
        [
            Resultat(
                u.username,
                u.nom_affiche,
                u.intitule_affiche if u.is_active else "désactivé",
                reverse("accounts:compte_modifier", args=[u.pk]) if u.role else "",
            )
            for u in qs
        ],
    )


def _matieres(texte):
    from apps.catalog.models import MatierePremiere

    qs = MatierePremiere.objects.filter(designation__icontains=texte)[:LIMITE]
    url = f"{reverse('catalog:catalogue')}?vue=matieres"
    return Groupe("Matières premières", [Resultat("", m.designation, m.unite, url) for m in qs])
