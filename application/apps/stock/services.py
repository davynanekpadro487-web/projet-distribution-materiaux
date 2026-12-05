"""Services du stock (F-14 à F-19).

- Physique = somme des mouvements signés ; disponible = physique − réservé, toujours calculé (RG-01).
- Production : seules les unités conformes entrent ; les cassées sont une casse de production (RG-05).
- Casse de stockage ou de chargement : une sortie de stock ; casse en transport : écart de
  livraison, sans mouvement (RG-06).
- Sortie au chargement : rattachée à une commande validée, jamais plus que commandé (RG-10).
- Inventaire : écart calculé, justification obligatoire, ajustement à la validation (RG-08).
- Seul le magasinier modifie le stock (RG-09, RG-22). Rien ne s'efface (RG-07).
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce

from apps.catalog.models import Produit
from apps.core.exceptions import ErreurMetier
from apps.core.horloge import aujourd_hui, maintenant
from apps.core.models import Action
from apps.core.permissions import a_un_role
from apps.core.roles import MAGASINIER
from apps.core.services import journaliser
from apps.core.templatetags.typo import milliers
from apps.orders.models import STATUTS_RESERVANT, LigneCommande, StatutCommande

from .models import Casse, Inventaire, MouvementStock, TypeCasse, TypeMouvement

# ---------------------------------------------------------------- lecture (RG-01, RG-02)


def stock_physique(produit, jusqu_a=None):
    """Somme des mouvements signés du produit (RG-01, RG-07), à l'instant ``jusqu_a`` s'il est donné."""
    mouvements = MouvementStock.objects.filter(produit=produit)
    if jusqu_a is not None:
        mouvements = mouvements.filter(date__lte=jusqu_a)
    return int(mouvements.aggregate(t=Coalesce(Sum("quantite"), 0))["t"])


def _sorti_pour(produit, commande_id):
    return -int(
        MouvementStock.objects.filter(produit=produit, commande_id=commande_id, type=TypeMouvement.SORTIE).aggregate(
            t=Coalesce(Sum("quantite"), 0)
        )["t"]
    )


def reservations(produit):
    """Réservations par commande : [(commande, quantité encore réservée)] (RG-01, RG-03).

    Une commande validée réserve ses quantités ; la sortie au chargement les libère.
    """
    lignes = (
        LigneCommande.objects.filter(produit=produit, commande__statut__in=STATUTS_RESERVANT)
        .values("commande_id", "commande__numero")
        .annotate(qte=Sum("quantite"))
        .order_by("commande__numero")
    )
    resultat = []
    for ligne in lignes:
        reste = max(0, ligne["qte"] - _sorti_pour(produit, ligne["commande_id"]))
        if reste:
            resultat.append((ligne["commande__numero"], reste))
    return resultat


def stock_reserve(produit):
    """Quantités réservées par les commandes validées et pas encore sorties (RG-01, RG-03)."""
    return sum(q for _, q in reservations(produit))


def stock_disponible(produit):
    """Stock disponible = physique − réservé (RG-01). Jamais stocké en dur."""
    return stock_physique(produit) - stock_reserve(produit)


def palettes(produit, quantite):
    """Conversion pour l'affichage seulement : la palette n'est pas une unité de comptage (RG-02)."""
    return quantite / produit.qte_par_palette


def etat_du_stock(produit):
    """Physique, réservé, disponible et jauge d'un produit, pour les écrans (F-17)."""
    physique = stock_physique(produit)
    resa = reservations(produit)
    reserve = sum(q for _, q in resa)
    dispo = physique - reserve
    echelle = max(2 * produit.seuil_min, (max(dispo, 0) + reserve) / 0.8, 1)
    return {
        "physique": physique,
        "reserve": reserve,
        "reservations": resa,
        "disponible": dispo,
        "palettes": round(palettes(produit, max(dispo, 0)), 1),
        "critique": dispo < produit.seuil_min,
        "pct_dispo": round(max(dispo, 0) * 100 / echelle, 1),
        "pct_reserve": round(reserve * 100 / echelle, 1),
        "pct_seuil": round(produit.seuil_min * 100 / echelle, 1),
    }


# ---------------------------------------------------------------- écritures (magasinier)


def _exiger_magasinier(par):
    if not a_un_role(par, MAGASINIER):
        raise ErreurMetier("Seul le magasinier modifie le stock (RG-09, RG-22).")


def _unite(produit, quantite):
    if produit.unite == "M2":
        return f"{milliers(quantite)} m²"
    return f"{milliers(quantite)} pièce{'s' if abs(quantite) > 1 else ''}"


@transaction.atomic
def enregistrer_production(par, produit, produite, cassee=0, motif_casse="", date=None):
    """Production du jour : les conformes entrent en stock, les cassées sont une casse (F-14, RG-05)."""
    _exiger_magasinier(par)
    if produite <= 0:
        raise ErreurMetier("La quantité produite doit être positive.")
    if not 0 <= cassee <= produite:
        raise ErreurMetier("Les unités cassées ne peuvent pas dépasser la quantité produite.")
    if cassee and not motif_casse.strip():
        raise ErreurMetier("Indiquez le motif de la casse de production (RG-06).")
    date = date or maintenant()
    conformes = produite - cassee
    mouvement = None
    if conformes:
        mouvement = MouvementStock.objects.create(
            produit=produit,
            type=TypeMouvement.PRODUCTION,
            quantite=conformes,
            date=date,
            auteur=par,
            motif=f"{milliers(produite)} produites, {milliers(cassee)} cassées" if cassee else "Production",
        )
    if cassee:
        Casse.objects.create(
            produit=produit,
            type=TypeCasse.PRODUCTION,
            quantite=cassee,
            motif=motif_casse.strip(),
            date=date,
            auteur=par,
        )
    journaliser(
        par,
        Action.PRODUCTION,
        objet=produit.code,
        detail=f"{_unite(produit, produite)} produites, {_unite(produit, conformes)} en stock"
        + (f", {milliers(cassee)} cassées ({motif_casse.strip()})" if cassee else ""),
    )
    return mouvement


@transaction.atomic
def declarer_casse(par, produit, type_casse, quantite, motif, livraison=None, date=None):
    """Casse avec quantité, motif et auteur (F-15, RG-06).

    Stockage et chargement : sortie de stock. Transport : écart de livraison, sans mouvement.
    La casse de production se déclare avec la production (RG-05).
    """
    _exiger_magasinier(par)
    if type_casse not in TypeCasse.values:
        raise ErreurMetier("Choisissez le type de casse : stockage ou chargement.")
    if type_casse == TypeCasse.PRODUCTION:
        raise ErreurMetier("La casse de production se déclare avec la production (RG-05).")
    if type_casse == TypeCasse.TRANSPORT and livraison is None:
        raise ErreurMetier("La casse en transport se déclare à la livraison, comme écart (RG-06).")
    if quantite <= 0:
        raise ErreurMetier("La quantité cassée doit être positive.")
    if not motif.strip():
        raise ErreurMetier("Le motif de la casse est obligatoire (RG-06).")
    if len(motif.strip()) > 150:
        raise ErreurMetier("Motif de la casse : 150 caractères au plus.")
    date = date or maintenant()
    mouvement = None
    if type_casse in (TypeCasse.STOCKAGE, TypeCasse.CHARGEMENT):
        Produit.objects.select_for_update().get(pk=produit.pk)
        if quantite > stock_physique(produit):
            raise ErreurMetier(
                f"Le stock physique de {produit.code} est de {_unite(produit, stock_physique(produit))} : "
                "impossible de déclarer plus de casse."
            )
        mouvement = MouvementStock.objects.create(
            produit=produit,
            type=TypeMouvement.SORTIE,
            quantite=-quantite,
            date=date,
            auteur=par,
            motif=f"Casse {TypeCasse(type_casse).label.lower()} : {motif.strip()}",
        )
    casse = Casse.objects.create(
        produit=produit,
        type=type_casse,
        quantite=quantite,
        motif=motif.strip(),
        date=date,
        auteur=par,
        livraison=livraison,
        mouvement=mouvement,
    )
    journaliser(
        par,
        Action.CASSE,
        objet=produit.code,
        detail=f"Casse {TypeCasse(type_casse).label.lower()} de {_unite(produit, quantite)} : {motif.strip()}",
    )
    return casse


def a_charger(commande):
    """Pour chaque ligne : (ligne, déjà sorti, reste à charger) (RG-10)."""
    resultat = []
    for ligne in commande.lignes.select_related("produit"):
        sorti = _sorti_pour(ligne.produit, commande.pk)
        resultat.append((ligne, sorti, max(0, ligne.quantite - sorti)))
    return resultat


@transaction.atomic
def enregistrer_sortie(par, commande, quantites, date=None):
    """Sortie au chargement d'une commande validée (F-16, RG-10).

    ``quantites`` : {id de ligne : quantité chargée}. La commande passe « En livraison » quand
    tout est chargé ; sinon elle reste « En préparation » et le reste demeure réservé.
    """
    _exiger_magasinier(par)
    from apps.orders.models import Commande

    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut not in STATUTS_RESERVANT:
        raise ErreurMetier(f"{commande.numero} n'est pas une commande validée : pas de sortie possible (RG-10).")
    date = date or maintenant()
    morceaux = []
    for ligne, _sorti, reste in a_charger(commande):
        qte = int(quantites.get(ligne.pk, 0) or 0)
        if qte < 0:
            raise ErreurMetier("Une quantité chargée ne peut pas être négative.")
        if qte == 0:
            continue
        if qte > reste:
            raise ErreurMetier(
                f"{ligne.produit.code} : {_unite(ligne.produit, qte)} chargées pour "
                f"{_unite(ligne.produit, reste)} restant à charger (RG-10)."
            )
        Produit.objects.select_for_update().get(pk=ligne.produit_id)
        physique = stock_physique(ligne.produit)
        if qte > physique:
            raise ErreurMetier(f"{ligne.produit.code} : seulement {_unite(ligne.produit, physique)} en stock.")
        MouvementStock.objects.create(
            produit=ligne.produit,
            type=TypeMouvement.SORTIE,
            quantite=-qte,
            date=date,
            auteur=par,
            commande=commande,
            motif=f"Sortie au chargement {commande.numero}",
        )
        morceaux.append(f"{_unite(ligne.produit, qte)} {ligne.produit.code}")
    if not morceaux:
        raise ErreurMetier("Indiquez au moins une quantité chargée.")
    tout_charge = all(reste == 0 for _, _, reste in a_charger(commande))
    cible = StatutCommande.EN_LIVRAISON if tout_charge else StatutCommande.EN_PREPARATION
    if cible != commande.statut:
        from apps.orders.services import verifier_transition

        verifier_transition(commande.statut, cible)
        commande.statut = cible
        commande.save(update_fields=["statut"])
    from apps.deliveries.services import noter_chargement

    noter_chargement(commande, date)  # les tours dont les quantités sont sorties partent « En cours » (Q41)
    journaliser(
        par,
        Action.SORTIE_STOCK,
        objet=commande.numero,
        detail=f"Chargé : {', '.join(morceaux)}" + ("" if tout_charge else " (chargement partiel)"),
    )
    return commande


def inventaire_du_jour(produit, jour=None):
    jour = jour or aujourd_hui()
    return Inventaire.objects.filter(produit=produit, date__date=jour).order_by("-date").first()


def instant_du_comptage(produit, qte_comptee=None, instant=None):
    """Heure à laquelle le stock a été compté (RG-08).

    Un comptage saisi le matin et validé plus tard garde son heure : l'écart se mesure par rapport au
    stock de ce moment-là, pas après une sortie survenue entre-temps. Un nouveau chiffre est un nouveau comptage.
    """
    instant = instant or maintenant()
    brouillon = Inventaire.objects.filter(produit=produit, date__date=instant.date(), valide=False).first()
    if brouillon and (qte_comptee is None or brouillon.qte_comptee == qte_comptee):
        return brouillon.date
    return instant


@transaction.atomic
def valider_inventaire(par, produit, qte_comptee, justification="", commentaire=""):
    """Comptage d'un produit : écart calculé, justifié, ajusté à la validation (F-18, RG-07, RG-08).

    Le théorique est le stock physique (réservé compris) à l'heure du comptage. Un écart crée un
    mouvement d'ajustement ; au-delà du seuil paramétré, le gérant est alerté (tableau de bord).
    """
    _exiger_magasinier(par)
    if qte_comptee < 0:
        raise ErreurMetier("La quantité comptée ne peut pas être négative.")
    Produit.objects.select_for_update().get(pk=produit.pk)
    instant = maintenant()
    compte_le = instant_du_comptage(produit, qte_comptee, instant)
    theorique = stock_physique(produit, jusqu_a=compte_le)
    ecart = qte_comptee - theorique
    if ecart and not justification.strip():
        raise ErreurMetier("Un écart doit être justifié avant validation (RG-08).")
    inventaire = Inventaire.objects.filter(produit=produit, date__date=instant.date(), valide=False).first()
    if inventaire is None:
        inventaire = Inventaire(produit=produit, utilisateur=par)
    inventaire.date, inventaire.utilisateur = compte_le, par
    inventaire.qte_theorique, inventaire.qte_comptee, inventaire.ecart = theorique, qte_comptee, ecart
    inventaire.justification, inventaire.commentaire = justification.strip(), commentaire.strip()
    inventaire.valide, inventaire.valide_le = True, instant
    inventaire.save()
    if ecart:
        MouvementStock.objects.create(
            produit=produit,
            type=TypeMouvement.AJUSTEMENT,
            quantite=ecart,
            date=instant,
            auteur=par,
            motif=f"Inventaire du {instant:%d/%m} : {justification.strip()}"[:200],
        )
    detail = f"Compté {_unite(produit, qte_comptee)} pour {_unite(produit, theorique)} théoriques"
    if ecart:
        pourcent = inventaire.ecart_pourcent
        pourcent = "" if pourcent is None else " (" + f"{pourcent:+.1f}".replace(".", ",").replace("-", "−") + " %)"
        detail += f", écart {'+' if ecart > 0 else '−'}{milliers(abs(ecart))}{pourcent} : {justification.strip()}"
    journaliser(par, Action.INVENTAIRE, objet=produit.code, detail=detail)
    return inventaire


# ---------------------------------------------------------------- indicateurs


def debut_de_semaine(jour=None):
    jour = jour or aujourd_hui()
    return jour - timedelta(days=jour.weekday())


def casse_entre(debut, fin):
    """Casse en stock (production, stockage, chargement) et briques produites entre deux dates incluses."""
    casses = Casse.objects.filter(date__date__gte=debut, date__date__lte=fin).exclude(type=TypeCasse.TRANSPORT)
    casse_pieces = casses.filter(produit__unite="PIECE").aggregate(t=Coalesce(Sum("quantite"), 0))["t"]
    conformes = MouvementStock.objects.filter(
        type=TypeMouvement.PRODUCTION, date__date__gte=debut, date__date__lte=fin, produit__unite="PIECE"
    ).aggregate(t=Coalesce(Sum("quantite"), 0))["t"]
    casse_prod = casses.filter(type=TypeCasse.PRODUCTION, produit__unite="PIECE").aggregate(
        t=Coalesce(Sum("quantite"), 0)
    )["t"]
    produites = conformes + casse_prod
    return {
        "debut": debut,
        "fin": fin,
        "casse": int(casse_pieces),
        "produites": int(produites),
        "taux": round(casse_pieces * 100 / produites, 1) if produites else None,
        "casses": casses.select_related("produit", "auteur").order_by("-date"),
    }


def casse_de_la_semaine(jour=None):
    """Casse en stock et pièces produites de la semaine en cours (lundi → aujourd'hui)."""
    jour = jour or aujourd_hui()
    resultat = casse_entre(debut_de_semaine(jour), jour)
    resultat["transport"] = Casse.objects.filter(
        date__date__gte=resultat["debut"], date__date__lte=jour, type=TypeCasse.TRANSPORT
    )
    return resultat
