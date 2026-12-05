"""Écrans et menus par rôle, repris des maquettes (`maquettes/html/`).

Chaque écran a une clé, un titre, les rôles autorisés (vérifiés côté serveur, RG-22),
son gabarit (interne, terrain ou portail), son icône Lucide et le sprint où il arrive.
"""

from dataclasses import dataclass, field

from django.urls import NoReverseMatch, reverse

from .roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER

INTERNE = "base_interne.html"
TERRAIN = "base_terrain.html"
PORTAIL = "base_portail.html"

# Tracés Lucide simplifiés, repris tels quels des maquettes (trait 1,75 px via .ak-ico).
ICONES = {
    "grille": '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"></rect><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"></rect><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"></rect><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"></rect>',
    "bouclier": '<path d="M12 3l7 3v5.5c0 4.5-3 7.8-7 9.5-4-1.7-7-5-7-9.5V6z"></path><path d="M8.8 12.2l2.2 2.2 4.2-4.4"></path>',
    "barres": '<path d="M5 20V10M12 20V4M19 20v-7"></path>',
    "horloge": '<circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3 2"></path>',
    "liste": '<path d="M9 6h11M9 12h11M9 18h11"></path><path d="M4.5 6h.01M4.5 12h.01M4.5 18h.01"></path>',
    "presse-papiers": '<rect x="5" y="4.5" width="14" height="16.5" rx="2"></rect><path d="M9 3h6v3H9z"></path><path d="M9 11h6M9 15h4"></path>',
    "inventaire": '<rect x="5" y="4.5" width="14" height="16.5" rx="2"></rect><path d="M9 3h6v3H9z"></path><path d="m9 13.5 2 2 4-4"></path>',
    "boite": '<path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5z"></path><path d="M3.5 7.5 12 12l8.5-4.5"></path><path d="M12 12v9"></path>',
    "paquet": '<path d="M21 8 12 3 3 8v8l9 5 9-5z"></path><path d="M3 8l9 5 9-5"></path><path d="M12 13v8"></path>',
    "camion": '<path d="M3 6.5h11v9.5H3z"></path><path d="M14 9.5h4l3 3.5v3h-7"></path><circle cx="7" cy="17.5" r="1.75"></circle><circle cx="17" cy="17.5" r="1.75"></circle>',
    "pieces": '<circle cx="9" cy="9" r="5.5"></circle><path d="M15.5 9.3a5.5 5.5 0 1 1-6.2 6.2"></path>',
    "document": '<path d="M14 3H6.5A1.5 1.5 0 0 0 5 4.5v15A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5V8z"></path><path d="M14 3v5h5"></path><path d="M9 13h6M9 17h6"></path>',
    "personnes": '<circle cx="9" cy="8" r="3.5"></circle><path d="M2.5 20a6.5 6.5 0 0 1 13 0"></path><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8"></path><path d="M18 14.6a6.5 6.5 0 0 1 3.5 5.4"></path>',
    "carte-bancaire": '<rect x="3" y="6" width="18" height="13" rx="2"></rect><path d="M3 10h18"></path><path d="M15.5 14.5h2"></path>',
    "reglages": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"></path><circle cx="15" cy="7" r="2"></circle><circle cx="9" cy="17" r="2"></circle>',
    "usine": '<path d="M3 20V10l5 3v-3l5 3v-3l5 3V4h3v16z"></path>',
    "sortie": '<path d="M14 4h5v16h-5"></path><path d="M10 8l-4 4 4 4"></path><path d="M6 12h9"></path>',
    "profil": '<circle cx="12" cy="8" r="4"></circle><path d="M4.5 21a7.5 7.5 0 0 1 15 0"></path>',
    "catalogue": '<rect x="4" y="4" width="7" height="7" rx="1.5"></rect><rect x="13" y="4" width="7" height="7" rx="1.5"></rect><rect x="4" y="13" width="7" height="7" rx="1.5"></rect><rect x="13" y="13" width="7" height="7" rx="1.5"></rect>',
    "panier": '<path d="M3 4h2.5l2.2 10.5h10.8L21 7.5H7"></path><circle cx="9.5" cy="19" r="1.5"></circle><circle cx="17" cy="19" r="1.5"></circle>',
    "facture": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"></path><path d="M9 8h6M9 12h6"></path>',
}


@dataclass(frozen=True)
class Ecran:
    titre: str
    url: str
    roles: tuple
    gabarit: str = INTERNE
    sprint: int = 1
    contenu: str = ""
    icone: str = "grille"


ECRANS = {
    # Gérant
    "tableau-de-bord": Ecran(
        "Tableau de bord",
        "dashboard:accueil",
        (GERANT,),
        sprint=4,
        icone="grille",
        contenu="Ventes du jour et du mois, commandes en cours, stock, créances, casse et alertes (F-47, F-48).",
    ),
    "accords-credit": Ecran(
        "Accords de crédit",
        "orders:accords_credit",
        (GERANT,),
        sprint=2,
        icone="bouclier",
        contenu="Commandes en paiement différé qui dépassent le plafond du client, à accorder ou refuser (RG-15).",
    ),
    "rapports": Ecran(
        "Rapports",
        "dashboard:rapports",
        (GERANT,),
        sprint=4,
        icone="barres",
        contenu="Rapports périodiques exportables et statistiques de vente (F-49, F-50).",
    ),
    "journal": Ecran("Journal des actions", "core:journal", (GERANT, ADMINISTRATEUR), icone="liste"),
    # Administration
    "comptes": Ecran(
        "Comptes et rôles",
        "accounts:comptes",
        (ADMINISTRATEUR,),
        sprint=1,
        icone="personnes",
        contenu="Comptes de l'équipe, rôles et désactivation (F-02, F-03).",
    ),
    "catalogue-prix": Ecran(
        "Catalogue et prix",
        "catalog:catalogue",
        (ADMINISTRATEUR,),
        sprint=1,
        icone="paquet",
        contenu="Produits, prix par palier, seuils de stock, matières premières et fournisseurs (F-07, F-09, F-10, F-12).",
    ),
    "clients-credit": Ecran(
        "Clients et crédit",
        "clients:credit",
        (ADMINISTRATEUR,),
        sprint=1,
        icone="carte-bancaire",
        contenu="Plafonds de crédit, remises, délai de paiement et paiement différé autorisé (F-08, RG-15).",
    ),
    "camions": Ecran(
        "Camions",
        "deliveries:camions",
        (ADMINISTRATEUR,),
        sprint=3,
        icone="camion",
        contenu="Camions, capacité, disponibilité et chauffeurs associés (F-11).",
    ),
    "seuils": Ecran(
        "Seuils et alertes",
        "core:parametres",
        (ADMINISTRATEUR,),
        sprint=1,
        icone="reglages",
        contenu="Validité des devis, seuil d'écart d'inventaire, capacité des camions, délai de paiement.",
    ),
    # Commercial
    "commandes": Ecran(
        "Commandes",
        "orders:liste",
        (COMMERCIAL, GERANT),
        sprint=2,
        icone="presse-papiers",
        contenu=(
            "Commandes reçues et saisies, validation avec réservation du stock et contrôle du plafond (F-21 à F-24)."
        ),
    ),
    "devis": Ecran(
        "Devis",
        "orders:devis",
        (COMMERCIAL,),
        sprint=4,
        icone="document",
        contenu="Devis avec durée de validité, transformés en commande (F-26, RG-20).",
    ),
    "clients": Ecran(
        "Clients",
        "clients:liste",
        (COMMERCIAL,),
        sprint=1,
        icone="personnes",
        contenu="Fiches clients, historique des commandes et validation des comptes du portail (F-04, F-08).",
    ),
    "livraisons": Ecran(
        "Livraisons",
        "deliveries:planification",
        (COMMERCIAL, GERANT),
        sprint=3,
        icone="camion",
        contenu="Planification des livraisons par camion, chauffeur et date (F-36).",
    ),
    "encaissements": Ecran(
        "Encaissements",
        "payments:encaissements",
        (COMMERCIAL,),
        sprint=3,
        icone="carte-bancaire",
        contenu="Rapprochement quotidien des encaissements des chauffeurs (F-43, RG-16).",
    ),
    "creances": Ecran(
        "Créances",
        "payments:creances",
        (COMMERCIAL, GERANT),
        sprint=3,
        icone="pieces",
        contenu="Créances par client, échéances et retards à relancer (F-45, F-46).",
    ),
    # Magasinier
    "stock": Ecran(
        "Stock",
        "stock:etat",
        (MAGASINIER, GERANT),
        sprint=2,
        icone="boite",
        contenu="Stock physique, réservé et disponible par produit, en pièces et en palettes (F-17, RG-01).",
    ),
    "production-casse": Ecran(
        "Production et casse",
        "stock:production",
        (MAGASINIER,),
        sprint=2,
        icone="usine",
        contenu="Productions du jour et casse déclarée avec motif (F-14, F-15, RG-05, RG-06).",
    ),
    "inventaire": Ecran(
        "Inventaire tournant",
        "stock:inventaire",
        (MAGASINIER,),
        gabarit=TERRAIN,
        sprint=2,
        icone="inventaire",
        contenu="Comptage, écarts calculés et justification obligatoire (F-18, RG-08).",
    ),
    "sorties": Ecran(
        "Sorties",
        "stock:sorties",
        (MAGASINIER,),
        sprint=2,
        icone="sortie",
        contenu="Sorties au chargement rattachées à une commande validée (F-16, RG-10).",
    ),
    # Chauffeur (terrain, mobile)
    "tournee": Ecran(
        "Tournée du jour",
        "deliveries:tournee",
        (CHAUFFEUR,),
        gabarit=TERRAIN,
        sprint=3,
        icone="camion",
        contenu="Livraisons du jour : adresse, contact, produits et montant à encaisser (F-37).",
    ),
    "encaissements-chauffeur": Ecran(
        "Encaissements",
        "deliveries:encaissements",
        (CHAUFFEUR,),
        gabarit=TERRAIN,
        sprint=3,
        icone="carte-bancaire",
        contenu="Encaissements enregistrés à la livraison (F-42).",
    ),
    "profil-chauffeur": Ecran(
        "Profil",
        "deliveries:profil",
        (CHAUFFEUR,),
        gabarit=TERRAIN,
        sprint=3,
        icone="profil",
        contenu="Vos informations et votre camion.",
    ),
    # Client (portail, mobile d'abord)
    "portail-catalogue": Ecran(
        "Catalogue",
        "portal:catalogue",
        (CLIENT,),
        gabarit=PORTAIL,
        sprint=3,
        icone="catalogue",
        contenu="Produits, prix et disponibilité (F-29).",
    ),
    "portail-commande": Ecran(
        "Ma commande",
        "portal:commande",
        (CLIENT,),
        gabarit=PORTAIL,
        sprint=3,
        icone="panier",
        contenu="Produits, quantités, livraison ou retrait, et mode de paiement (F-30, F-31).",
    ),
    "portail-suivi": Ecran(
        "Suivi",
        "portal:suivi",
        (CLIENT,),
        gabarit=PORTAIL,
        sprint=3,
        icone="camion",
        contenu="L'état de vos commandes en temps réel (F-32).",
    ),
    "portail-factures": Ecran(
        "Factures",
        "portal:factures",
        (CLIENT,),
        gabarit=PORTAIL,
        sprint=3,
        icone="facture",
        contenu="Historique de vos commandes et téléchargement de vos factures (F-33).",
    ),
    "portail-compte": Ecran(
        "Mon compte",
        "portal:compte",
        (CLIENT,),
        gabarit=PORTAIL,
        sprint=3,
        icone="profil",
        contenu="Votre contact et vos adresses de livraison (F-34).",
    ),
}


@dataclass(frozen=True)
class Espace:
    sous_titre: str  # sous le mot-marque, ou nom de la barre du bas
    sections: tuple = field(default_factory=tuple)  # ((titre, (clés…)), …)
    barre_bas: tuple = field(default_factory=tuple)  # (clés…) pour le terrain et le portail
    accueil: str = ""


ESPACES = {
    GERANT: Espace(
        "Espace gérant",
        sections=(
            ("Pilotage", ("tableau-de-bord", "accords-credit", "rapports", "journal")),
            ("Activité", ("commandes", "stock", "livraisons", "creances")),
        ),
        accueil="tableau-de-bord",
    ),
    ADMINISTRATEUR: Espace(
        "Espace administration",
        sections=(
            ("Administration", ("comptes", "catalogue-prix", "clients-credit", "camions")),
            ("Paramètres", ("seuils", "journal")),
        ),
        accueil="comptes",
    ),
    COMMERCIAL: Espace(
        "Espace commercial",
        sections=(
            ("Ventes", ("commandes", "devis", "clients")),
            ("Opérations", ("livraisons", "encaissements", "creances")),
        ),
        accueil="commandes",
    ),
    MAGASINIER: Espace(
        "Espace dépôt",
        sections=(("Dépôt", ("stock", "production-casse", "inventaire", "sorties")),),
        # Sur téléphone, la barre du bas remplace la barre latérale (design § 6, Q56).
        barre_bas=("stock", "inventaire", "production-casse", "sorties"),
        accueil="stock",
    ),
    CHAUFFEUR: Espace(
        "Navigation chauffeur",
        barre_bas=("tournee", "encaissements-chauffeur", "profil-chauffeur"),
        accueil="tournee",
    ),
    CLIENT: Espace(
        "Navigation client",
        barre_bas=("portail-catalogue", "portail-commande", "portail-suivi", "portail-factures"),
        accueil="portail-catalogue",
    ),
}

# Libellés de la barre du bas, plus courts que les titres d'écran.
LIBELLES_COURTS = {"tournee": "Tournée", "inventaire": "Inventaire", "production-casse": "Production"}


def url_ecran(cle):
    try:
        return reverse(ECRANS[cle].url)
    except NoReverseMatch:
        return ""


def accueil_du_role(role):
    """URL de la page d'arrivée d'un rôle après connexion."""
    espace = ESPACES.get(role)
    return url_ecran(espace.accueil) if espace else ""


def menu_du_role(role, chemin_courant):
    """Menu prêt à afficher : sections de la barre latérale ou onglets de la barre du bas."""
    espace = ESPACES.get(role)
    if espace is None:
        return None

    def entree(cle, court=False):
        ecran = ECRANS[cle]
        url = url_ecran(cle)
        return {
            "cle": cle,
            "libelle": LIBELLES_COURTS.get(cle, ecran.titre) if court else ecran.titre,
            "url": url,
            "icone": ICONES[ecran.icone],
            "actif": bool(url) and chemin_courant == url,
        }

    return {
        "sous_titre": espace.sous_titre,
        "sections": [{"titre": titre, "entrees": [entree(c) for c in cles]} for titre, cles in espace.sections],
        "barre_bas": [entree(c, court=True) for c in espace.barre_bas],
    }
