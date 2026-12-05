"""Services des livraisons (F-11, F-36 à F-39, RG-06, RG-12, RG-13, RG-23).

- Planification : une commande validée, un camion disponible, un chauffeur, une date ; la charge
  du camion ce jour-là ne dépasse pas sa capacité en palettes (F-36). Une commande plus grosse qu'un
  camion se livre en plusieurs tours, chacun avec ses quantités (Q41).
- Confirmation : quantités livrées, écart motivé, preuve de réception obligatoire (RG-12).
  Casse en transport : écart, sans nouvelle sortie de stock (RG-06). Refus : retour en stock (RG-13).
  La facture est émise, l'encaissement à la livraison enregistré, au tour qui solde la commande (RG-23, F-42).
"""

import base64
import binascii
import io
import math
import uuid
from collections import defaultdict

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q, Sum
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Action
from apps.core.permissions import a_un_role
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, COMMERCIAL, MAGASINIER
from apps.core.services import journaliser
from apps.core.templatetags.typo import milliers
from apps.orders.models import Commande, StatutCommande
from apps.orders.services import verifier_transition

from .models import TERMINEES, Camion, Chauffeur, LigneLivraison, Livraison, StatutLivraison

S = StatutCommande
ACTIVES = (StatutLivraison.PLANIFIEE, StatutLivraison.EN_COURS)

MOTIF_CASSE = "CASSE_TRANSPORT"
MOTIF_REFUS = "REFUS"
MOTIFS_ECART = [(MOTIF_CASSE, "Casse pendant le transport"), (MOTIF_REFUS, "Refusé par le client, retour au dépôt")]


# ---------------------------------------------------------------- palettes et charge


def palettes_ligne(produit, quantite):
    """Palettes entamées comptent pleines au chargement (RG-02)."""
    return math.ceil(quantite / produit.qte_par_palette) if quantite else 0


def palettes_commande(commande):
    return sum(palettes_ligne(ligne.produit, ligne.quantite) for ligne in commande.lignes.select_related("produit"))


def charge(camion, jour, sauf=None):
    """Palettes déjà prévues sur ce camion ce jour-là (livraisons non refusées)."""
    livraisons = Livraison.objects.filter(camion=camion, date=jour).exclude(statut=StatutLivraison.REFUSEE)
    if sauf is not None:
        livraisons = livraisons.exclude(pk=sauf.pk)
    return sum(
        palettes_ligne(ligne.ligne_commande.produit, ligne.qte_chargee)
        for liv in livraisons.prefetch_related("lignes__ligne_commande__produit")
        for ligne in liv.lignes.all()
    )


def camion_disponible(camion, jour):
    """Faux si le camion est indisponible ce jour-là (vidange, panne…)."""
    if camion.disponible:
        return True
    if camion.indisponible_jusqu_au is None:
        return False
    return jour > camion.indisponible_jusqu_au.date()


def livraison_active(commande):
    return commande.livraisons.filter(statut__in=ACTIVES).first()


# ---------------------------------------------------------------- planification (F-36)


# Validée, en préparation (chargement partiel ou rien de chargé) ou en livraison (tout chargé avant la
# planification, Q32), tant qu'il reste quelque chose à confier à un camion (Q41).
STATUTS_PLANIFIABLES = (S.VALIDEE, S.EN_PREPARATION, S.EN_LIVRAISON)


def qte_planifiee(ligne):
    """Quantité de la ligne déjà confiée à une livraison, tous tours confondus, refusés compris (Q41)."""
    total = LigneLivraison.objects.filter(ligne_commande=ligne).aggregate(t=Sum("qte_chargee"))["t"]
    return int(total or 0)


def reste_a_planifier(commande):
    """[(ligne, quantité pas encore confiée à un camion)] pour chaque ligne de la commande (F-36, Q41)."""
    return [
        (ligne, max(0, ligne.quantite - qte_planifiee(ligne)))
        for ligne in commande.lignes.select_related("produit").order_by("pk")
    ]


def proposition_de_tour(restes, places):
    """Quantités d'un tour qui tient dans ``places`` palettes (Q41).

    Les lignes les plus lourdes d'abord, en palettes pleines. CMD-0014 (120 m² PV-AB, 10 palettes ;
    3 000 BR-20, 3 palettes) dans un camion de 12 : 120 m² et 2 000 BR-20, puis 1 000 BR-20 au second tour.
    """
    proposition = {}
    for ligne, reste in sorted(restes, key=lambda x: -palettes_ligne(x[0].produit, x[1])):
        if not reste or places <= 0:
            continue
        besoin = palettes_ligne(ligne.produit, reste)
        qte = reste if besoin <= places else places * ligne.produit.qte_par_palette
        proposition[ligne.pk] = qte
        places -= min(besoin, places)
    return proposition


def quantites_livrees(commande):
    """{ligne de commande : quantité remise au client}, tous tours confirmés confondus (F-38, RG-23, Q41)."""
    lignes = (
        LigneLivraison.objects.filter(livraison__commande=commande, livraison__statut__in=TERMINEES)
        .values("ligne_commande_id")
        .annotate(t=Sum("qte_livree"))
    )
    return {x["ligne_commande_id"]: int(x["t"] or 0) for x in lignes}


def est_dernier_tour(livraison):
    """Vrai si la livraison solde la commande : aucun autre tour en route ni rien à planifier (RG-23, Q41)."""
    if livraison.tour_intermediaire:
        return False
    commande = livraison.commande
    if commande.livraisons.filter(statut__in=ACTIVES).exclude(pk=livraison.pk).exists():
        return False
    return not any(reste for _, reste in reste_a_planifier(commande))


def _derniere_sortie(commande):
    from apps.stock.models import MouvementStock, TypeMouvement

    sortie = MouvementStock.objects.filter(commande=commande, type=TypeMouvement.SORTIE).order_by("-date").first()
    return sortie.date if sortie else maintenant()


def _detail_quantites(quantites):
    return " + ".join(
        f"{milliers(q)}{' m²' if ligne.produit.unite == 'M2' else ''} {ligne.produit.code}" for ligne, q in quantites
    )


@transaction.atomic
def planifier_livraison(par, commande, camion, chauffeur, jour, heure=None, quantites=None):
    """Planifie un tour de livraison d'une commande validée ; elle passe « En préparation » (F-36, RG-11, Q41).

    ``quantites`` : {id de ligne de commande : quantité de ce tour} ; par défaut, tout le reste à planifier.
    Une commande plus grosse qu'un camion se livre en plusieurs tours, chacun dans la capacité du camion ce
    jour-là : elle reste planifiable tant qu'il reste quelque chose à confier à un camion (Q41).

    Le chargement peut précéder la planification (Q32) : les tours portent toute la commande, et non le seul
    reste à charger, sinon les unités sorties avant ne seraient ni livrées ni facturées (audit A6). Un tour
    dont les quantités sont déjà chargées part « En cours ».
    """
    if not a_un_role(par, COMMERCIAL):
        raise ErreurMetier("Seul le commercial planifie les livraisons (F-36).")
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    restes = reste_a_planifier(commande)
    if commande.livraisons.exists() and not any(reste for _, reste in restes):
        raise ErreurMetier(f"{commande.numero} est déjà planifiée.")
    if commande.statut not in STATUTS_PLANIFIABLES:
        raise ErreurMetier(f"{commande.numero} doit être validée avant d'être planifiée.")
    if commande.mode_reception == "RETRAIT":
        raise ErreurMetier(f"{commande.numero} est un retrait au dépôt : rien à livrer.")
    Camion.objects.select_for_update().get(pk=camion.pk)
    if not camion_disponible(camion, jour):
        raise ErreurMetier(
            f"{camion.immatriculation} est indisponible ce jour-là"
            + (f" ({camion.motif_indisponibilite.lower()})" if camion.motif_indisponibilite else "")
            + "."
        )
    if quantites is None:
        quantites = {ligne.pk: reste for ligne, reste in restes}
    tour = []
    for ligne, reste in restes:
        qte = int(quantites.get(ligne.pk, 0) or 0)
        if not 0 <= qte <= reste:
            raise ErreurMetier(
                f"{ligne.produit.code} : {milliers(qte)} pour ce tour, {milliers(reste)} restant à planifier (Q41)."
            )
        if qte:
            tour.append((ligne, qte))
    if not tour:
        raise ErreurMetier("Indiquez au moins une quantité pour ce tour.")
    besoin = sum(palettes_ligne(ligne.produit, qte) for ligne, qte in tour)
    deja = charge(camion, jour)
    if besoin > camion.capacite:
        raise ErreurMetier(
            f"{commande.numero} demande {besoin} palettes pour une capacité de {camion.capacite} : "
            "livrez-la en plusieurs tours, en indiquant les quantités de ce tour (Q41)."
        )
    if deja + besoin > camion.capacite:
        raise ErreurMetier(
            f"{camion.immatriculation} porte déjà {deja} palette{'s' if deja > 1 else ''} ce jour-là ; "
            f"{commande.numero} en demande {besoin} pour une capacité de {camion.capacite}. "
            "Choisissez un autre camion ou un autre jour, ou réduisez ce tour."
        )
    numero_tour = commande.livraisons.count() + 1
    livraison = Livraison.objects.create(
        commande=commande, camion=camion, chauffeur=chauffeur, date=jour, heure_prevue=heure
    )
    for ligne, qte in tour:
        LigneLivraison.objects.create(livraison=livraison, ligne_commande=ligne, qte_chargee=qte)
    if commande.statut == S.VALIDEE:
        verifier_transition(commande.statut, S.EN_PREPARATION)
        commande.statut = S.EN_PREPARATION
        commande.save(update_fields=["statut"])
    noter_chargement(commande, _derniere_sortie(commande))
    livraison.refresh_from_db()
    reste_apres = [(ligne, reste - int(quantites.get(ligne.pk, 0) or 0)) for ligne, reste in restes]
    reste_apres = [(ligne, reste) for ligne, reste in reste_apres if reste]
    journaliser(
        par,
        Action.PLANIFICATION,
        objet=commande.numero,
        detail=f"{jour:%d/%m}{f' vers {heure:%H:%M}' if heure else ''}, {camion.immatriculation}, "
        f"{chauffeur.nom}, {besoin} palette{'s' if besoin > 1 else ''}"
        + (f", tour {numero_tour} : {_detail_quantites(tour)}" if numero_tour > 1 or reste_apres else "")
        + (f" ; reste à planifier : {_detail_quantites(reste_apres)}" if reste_apres else ""),
    )
    return livraison


def noter_chargement(commande, instant):
    """Après une sortie au chargement : chaque tour planifié dont les quantités sont sorties part « En cours ».

    Les tours se chargent dans l'ordre de leur planification (Q41) : un tour est couvert quand, pour chaque
    ligne, le cumul des sorties atteint le cumul des quantités de ce tour et des tours planifiés avant lui.
    Renvoie les livraisons parties.
    """
    from apps.stock.services import a_charger

    sorti = {ligne.pk: deja for ligne, deja, _ in a_charger(commande)}
    cumul, parties = defaultdict(int), []
    for livraison in commande.livraisons.prefetch_related("lignes").order_by("pk"):
        for ligne in livraison.lignes.all():
            cumul[ligne.ligne_commande_id] += ligne.qte_chargee
        couvert = all(sorti.get(cle, 0) >= qte for cle, qte in cumul.items())
        if livraison.statut == StatutLivraison.PLANIFIEE and couvert:
            livraison.statut, livraison.chargee_le = StatutLivraison.EN_COURS, instant
            livraison.save(update_fields=["statut", "chargee_le"])
            parties.append(livraison)
    return parties


def prochain_tour(commande):
    """Premier tour planifié pas encore chargé, et ce qu'il reste à sortir pour lui (F-16, Q41).

    Renvoie (livraison, {id de ligne de commande : quantité}) ou (None, {}).
    """
    from apps.stock.services import a_charger

    sorti = {ligne.pk: deja for ligne, deja, _ in a_charger(commande)}
    cumul = defaultdict(int)
    for livraison in commande.livraisons.prefetch_related("lignes").order_by("pk"):
        for ligne in livraison.lignes.all():
            cumul[ligne.ligne_commande_id] += ligne.qte_chargee
        if livraison.statut == StatutLivraison.PLANIFIEE:
            return livraison, {cle: max(0, qte - sorti.get(cle, 0)) for cle, qte in cumul.items()}
    return None, {}


# ---------------------------------------------------------------- confirmation (F-38, RG-12)


# Preuves de livraison (RG-12, audit A7) : jamais gardées telles quelles.
PHOTO_OCTETS_MAX = 8 * 1024 * 1024  # une photo de téléphone non réduite fait 2 à 6 Mo
PHOTO_PIXELS_MAX = 50_000_000  # au-delà, image démesurée (ou piégée pour saturer la mémoire)
PHOTO_COTE_MAX = 1600  # assez pour lire un bon signé
FORMATS_PHOTO = ("JPEG", "MPO", "PNG", "WEBP")


def _ouvrir_image(contenu, formats, pixels_max, message):
    """Ouvre une image avec Pillow ; tout ce qui n'est pas une image des formats attendus est refusé."""
    try:
        image = Image.open(contenu)
        if image.format not in formats:
            raise ErreurMetier(message)
        if image.width * image.height > pixels_max:
            raise ErreurMetier(message.replace("illisible", "trop grande"))
        image.load()
    except ErreurMetier:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        raise ErreurMetier(message) from None
    return image


def _image_signature(donnees_url):
    """Signature dessinée sur l'écran (data URL PNG) → PNG redessiné par Pillow (RG-12, audit A7)."""
    if not donnees_url:
        return None
    entete, _, brut = donnees_url.partition(",")
    if not entete.startswith("data:image/png;base64"):
        raise ErreurMetier("Signature illisible : recommencez.")
    try:
        contenu = base64.b64decode(brut, validate=True)
    except (binascii.Error, ValueError):
        raise ErreurMetier("Signature illisible : recommencez.") from None
    if len(contenu) < 200 or len(contenu) > 2_000_000:
        raise ErreurMetier("Signature illisible : recommencez.")
    image = _ouvrir_image(io.BytesIO(contenu), ("PNG",), 4_000_000, "Signature illisible : recommencez.")
    sortie = io.BytesIO()
    image.save(sortie, format="PNG", optimize=True)
    return ContentFile(sortie.getvalue(), name="signature.png")


def preparer_photo(fichier):
    """Photo du bon signé : vraie image, taille limitée, redessinée en JPEG sous un nom neutre (RG-12, audit A7).

    Le fichier reçu (écran ou file hors ligne) n'est jamais gardé tel quel : un HTML ou un SVG déguisé est
    refusé ; une image est redessinée en JPEG de 1 600 px au plus, droite, sans métadonnées (appareil,
    position), sous un nom tiré au hasard. Renvoie ``None`` sans photo.
    """
    if not fichier:
        return None
    message = "Photo illisible : prenez une photo du bon signé (JPEG ou PNG)."
    if fichier.size > PHOTO_OCTETS_MAX:
        raise ErreurMetier("Photo trop lourde : 8 Mo au plus.")
    fichier.seek(0)
    image = _ouvrir_image(fichier, FORMATS_PHOTO, PHOTO_PIXELS_MAX, message)
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((PHOTO_COTE_MAX, PHOTO_COTE_MAX))
    sortie = io.BytesIO()
    image.save(sortie, format="JPEG", quality=80, optimize=True)
    return ContentFile(sortie.getvalue(), name=f"{uuid.uuid4()}.jpg")


@transaction.atomic
def confirmer_livraison(
    par, livraison, quantites, nom_receptionnaire, signature="", photo=None, encaissement=None, instant=None
):
    """Confirme une livraison sur place (F-38, RG-06, RG-12, RG-13, RG-23).

    ``quantites`` : {id de ligne de livraison : (quantité livrée, motif d'écart)}.
    ``encaissement`` : {montant, canal, reference, uuid_client} pour un paiement à la livraison.
    Renvoie la livraison ; la facture et l'encaissement sont créés au passage.
    """
    from apps.payments.services import emettre_facture, enregistrer_encaissement
    from apps.stock.models import Casse, MouvementStock, TypeCasse, TypeMouvement

    if not a_un_role(par, CHAUFFEUR):
        raise ErreurMetier("Seul le chauffeur confirme une livraison (F-38).")
    livraison = (
        Livraison.objects.select_for_update(of=("self",)).select_related("commande", "chauffeur").get(pk=livraison.pk)
    )
    if livraison.chauffeur is None or livraison.chauffeur.utilisateur_id != par.pk:
        raise ErreurMetier("Cette livraison est confiée à un autre chauffeur.")
    if livraison.statut in (StatutLivraison.LIVREE, StatutLivraison.LIVREE_PARTIELLEMENT, StatutLivraison.REFUSEE):
        raise ErreurMetier("Cette livraison est déjà confirmée.")
    if livraison.statut != StatutLivraison.EN_COURS:
        raise ErreurMetier("La commande n'est pas encore chargée : la sortie se fait au dépôt avant le départ (F-16).")
    if not nom_receptionnaire.strip():
        raise ErreurMetier("Indiquez le nom de la personne qui réceptionne (RG-12).")
    if len(nom_receptionnaire.strip()) > 120:
        raise ErreurMetier("Nom de la personne qui réceptionne : 120 caractères au plus.")
    image = _image_signature(signature)
    photo = preparer_photo(photo)
    if image is None and photo is None:
        raise ErreurMetier("Une preuve de réception est obligatoire : signature ou photo (RG-12).")

    instant = instant or maintenant()
    commande = Commande.objects.select_for_update().get(pk=livraison.commande_id)
    montant, total_livre, ecarts = 0, 0, []
    for ligne in livraison.lignes.select_related("ligne_commande__produit"):
        qte, motif = quantites.get(ligne.pk, (ligne.qte_chargee, ""))
        qte = int(qte)
        if not 0 <= qte <= ligne.qte_chargee:
            raise ErreurMetier(
                f"{ligne.ligne_commande.produit.code} : la quantité livrée doit être entre 0 et "
                f"{milliers(ligne.qte_chargee)} chargées."
            )
        ecart = ligne.qte_chargee - qte
        if ecart and motif not in dict(MOTIFS_ECART):
            raise ErreurMetier(
                f"{ligne.ligne_commande.produit.code} : indiquez le motif de l'écart de {milliers(ecart)}."
            )
        ligne.qte_livree, ligne.motif_ecart = qte, dict(MOTIFS_ECART).get(motif, "") if ecart else ""
        ligne.save(update_fields=["qte_livree", "motif_ecart"])
        produit = ligne.ligne_commande.produit
        if ecart and motif == MOTIF_CASSE:
            # RG-06 : unités déjà sorties au chargement, aucun nouveau mouvement de stock.
            Casse.objects.create(
                produit=produit,
                type=TypeCasse.TRANSPORT,
                quantite=ecart,
                date=instant,
                auteur=par,
                livraison=livraison,
                motif=f"Casse pendant le transport, {commande.numero}",
            )
        elif ecart and motif == MOTIF_REFUS:
            # RG-13 : unités conformes refusées, ré-entrées en stock par un mouvement de retour.
            MouvementStock.objects.create(
                produit=produit,
                type=TypeMouvement.RETOUR,
                quantite=ecart,
                date=instant,
                auteur=par,
                commande=commande,
                motif=f"Retour client {commande.numero}",
            )
        if ecart:
            ecarts.append(f"{milliers(ecart)} {produit.code} ({ligne.motif_ecart.lower()})")
        montant += qte * ligne.ligne_commande.prix_applique
        total_livre += qte

    livraison.nom_receptionnaire, livraison.confirmee_le = nom_receptionnaire.strip(), instant
    if image is not None:
        livraison.signature.save(f"{livraison.uuid_client}.png", image, save=False)
    if photo:
        livraison.preuve = photo
    livraison.statut = (
        StatutLivraison.REFUSEE
        if total_livre == 0
        else StatutLivraison.LIVREE if not ecarts else StatutLivraison.LIVREE_PARTIELLEMENT
    )
    # Plusieurs tours (Q41) : la commande est verrouillée, un tour confirmé en même temps attend celui-ci.
    autres_en_route = commande.livraisons.filter(statut__in=ACTIVES).exclude(pk=livraison.pk).exists()
    dernier = not autres_en_route and not any(reste for _, reste in reste_a_planifier(commande))
    livraison.tour_intermediaire = not dernier
    livraison.save()
    detail = f"Réceptionné par {nom_receptionnaire.strip()}" + (
        f" ; écart : {', '.join(ecarts)}" if ecarts else " ; sans écart"
    )
    if not dernier:
        # Tour intermédiaire : la commande garde son statut ; facture et paiement suivent le dernier tour (RG-23).
        journaliser(par, Action.LIVRAISON, objet=commande.numero, detail=detail + " ; tour intermédiaire")
        return livraison

    lignes_commande = list(commande.lignes.all())
    livrees = quantites_livrees(commande)
    montant = sum(livrees.get(ligne.pk, 0) * ligne.prix_applique for ligne in lignes_commande)
    if not any(livrees.values()):
        cible = S.ANNULEE
        commande.motif_refus = "Refusée à la livraison"
    else:
        complet = all(livrees.get(ligne.pk, 0) == ligne.quantite for ligne in lignes_commande)
        cible = S.LIVREE if complet else S.LIVREE_PARTIELLEMENT
    verifier_transition(commande.statut, cible)
    commande.statut = cible
    commande.save(update_fields=["statut", "motif_refus"])
    journaliser(par, Action.LIVRAISON, objet=commande.numero, detail=detail)

    facture = emettre_facture(commande, montant, par, instant=instant) if montant else None
    if encaissement and commande.mode_reglement == "A_LA_LIVRAISON" and facture is not None:
        enregistrer_encaissement(
            par,
            livraison,
            encaissement["montant"],
            encaissement["canal"],
            encaissement.get("reference", ""),
            encaissement.get("uuid_client"),
            date=instant,
        )
    return livraison


def montant_a_encaisser(livraison):
    """Montant prévu (quantités chargées) ou dû (quantités livrées), en paiement à la livraison (F-42).

    En plusieurs tours, tout se paie au dernier : les tours précédents n'encaissent rien, et le dernier encaisse
    aussi ce qu'ils ont livré (RG-23, Q41).
    """
    if livraison.commande.mode_reglement != "A_LA_LIVRAISON" or not est_dernier_tour(livraison):
        return 0
    ce_tour = sum(
        (ligne.qte_livree if ligne.qte_livree is not None else ligne.qte_chargee) * ligne.ligne_commande.prix_applique
        for ligne in livraison.lignes.select_related("ligne_commande")
    )
    return ce_tour + montant_tours_precedents(livraison)


def montant_tours_precedents(livraison):
    """Montant livré par les autres tours confirmés de la même commande (Q41) ; 0 pour une livraison unique."""
    return sum(
        (ligne.qte_livree or 0) * ligne.ligne_commande.prix_applique
        for ligne in LigneLivraison.objects.filter(
            livraison__commande_id=livraison.commande_id, livraison__statut__in=TERMINEES
        )
        .exclude(livraison=livraison)
        .select_related("ligne_commande")
    )


# ---------------------------------------------------------------- retrait au dépôt (audit N2, Q70)


def retraits_a_remettre():
    """Commandes en retrait au dépôt, entièrement sorties du stock, que le client n'a pas encore emportées."""
    return (
        Commande.objects.filter(mode_reception="RETRAIT", statut=S.EN_LIVRAISON)
        .select_related("client")
        .prefetch_related("lignes__produit")
        .order_by("validee_le", "numero")
    )


@transaction.atomic
def remettre_au_depot(par, commande, nom_receptionnaire, signature="", photo=None, instant=None):
    """Le magasinier remet au client une commande en retrait au dépôt (F-16, RG-12, RG-23, audit N2).

    La commande, entièrement sortie du stock, est remise contre une preuve (signature ou photo du bon signé),
    comme une livraison confirmée : une livraison sans camion la trace, la commande passe « Livrée » et la
    facture est émise (créance en paiement différé). Payée au retrait, la commande se règle au bureau : le
    commercial enregistre le paiement sur la commande (F-44).
    """
    from apps.payments.services import emettre_facture

    if not a_un_role(par, MAGASINIER):
        raise ErreurMetier("Seul le magasinier remet une commande au dépôt (F-16).")
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.mode_reception != "RETRAIT":
        raise ErreurMetier(f"{commande.numero} se livre par camion : le chauffeur confirme la livraison (F-38).")
    if commande.statut != S.EN_LIVRAISON:
        raise ErreurMetier(
            f"{commande.numero} n'est pas prête : sortez d'abord toute la commande du stock (F-16, RG-10)."
        )
    if commande.livraisons.exists():
        raise ErreurMetier(f"{commande.numero} est déjà remise au client.")
    if not nom_receptionnaire.strip():
        raise ErreurMetier("Indiquez le nom de la personne qui emporte la commande (RG-12).")
    if len(nom_receptionnaire.strip()) > 120:
        raise ErreurMetier("Nom de la personne qui emporte la commande : 120 caractères au plus.")
    image = _image_signature(signature)
    photo = preparer_photo(photo)
    if image is None and photo is None:
        raise ErreurMetier("Une preuve de remise est obligatoire : signature ou photo du bon signé (RG-12).")

    instant = instant or maintenant()
    livraison = Livraison(
        commande=commande,
        date=instant.date(),
        statut=StatutLivraison.LIVREE,
        chargee_le=_derniere_sortie(commande),
        confirmee_le=instant,
        nom_receptionnaire=nom_receptionnaire.strip(),
    )
    if image is not None:
        livraison.signature.save(f"{livraison.uuid_client}.png", image, save=False)
    if photo:
        livraison.preuve = photo
    livraison.save()
    montant = 0
    for ligne in commande.lignes.select_related("produit"):
        LigneLivraison.objects.create(
            livraison=livraison, ligne_commande=ligne, qte_chargee=ligne.quantite, qte_livree=ligne.quantite
        )
        montant += ligne.quantite * ligne.prix_applique
    verifier_transition(commande.statut, S.LIVREE)
    commande.statut = S.LIVREE
    commande.save(update_fields=["statut"])
    journaliser(par, Action.LIVRAISON, objet=commande.numero, detail=f"Remise au dépôt à {nom_receptionnaire.strip()}")
    emettre_facture(commande, montant, par, instant=instant)
    return livraison


# ---------------------------------------------------------------- camions (F-11)


@transaction.atomic
def enregistrer_camion(
    par, camion, immatriculation, capacite, disponible, indisponible_jusqu_au=None, motif="", chauffeurs=()
):
    """Crée ou modifie un camion et ses chauffeurs (F-11)."""
    if not a_un_role(par, ADMINISTRATEUR):
        raise ErreurMetier("Seul l'administrateur gère les camions (F-11).")
    immatriculation = immatriculation.strip().upper().replace(" ", "-")
    if Camion.objects.filter(immatriculation__iexact=immatriculation).exclude(pk=camion.pk).exists():
        raise ErreurMetier(f"Le camion {immatriculation} existe déjà.")
    camion.immatriculation, camion.capacite, camion.disponible = immatriculation, capacite, disponible
    camion.indisponible_jusqu_au = None if disponible else indisponible_jusqu_au
    camion.motif_indisponibilite = "" if disponible else motif.strip()
    camion.save()
    Chauffeur.objects.filter(camion=camion).exclude(pk__in=[c.pk for c in chauffeurs]).update(camion=None)
    Chauffeur.objects.filter(pk__in=[c.pk for c in chauffeurs]).update(camion=camion)
    etat = (
        "disponible"
        if disponible
        else f"indisponible{' : ' + camion.motif_indisponibilite if camion.motif_indisponibilite else ''}"
    )
    journaliser(
        par,
        Action.MODIFICATION_CAMION,
        objet=immatriculation,
        detail=f"{capacite} palettes, {etat}, chauffeurs : {', '.join(c.nom for c in chauffeurs) or 'aucun'}",
    )
    return camion


def livraisons_du_chauffeur(chauffeur, jour):
    return (
        Livraison.objects.filter(chauffeur=chauffeur, date=jour)
        .exclude(Q(statut=StatutLivraison.PLANIFIEE) & Q(commande__statut=S.ANNULEE))
        .select_related("commande__client", "camion")
        .prefetch_related("lignes__ligne_commande__produit", "encaissements")
        .order_by("heure_prevue", "chargee_le", "id")
    )


# ---------------------------------------------------------------- incidents (F-40)

INCIDENTS = [
    ("CLIENT_ABSENT", "Client absent"),
    ("RETARD", "Retard"),
    ("ACCES", "Chantier inaccessible"),
    ("AUTRE", "Autre"),
]


@transaction.atomic
def signaler_incident(par, livraison, nature, note="", instant=None):
    """Le chauffeur signale un incident : client absent, retard, chantier inaccessible… (F-40).

    La livraison reste ouverte ; le commercial voit l'incident au planning et sur la commande.
    La casse en transport, elle, se déclare à la confirmation, comme écart (RG-06).
    """
    if not a_un_role(par, CHAUFFEUR):
        raise ErreurMetier("Seul le chauffeur signale un incident de livraison (F-40).")
    livraison = (
        Livraison.objects.select_for_update(of=("self",)).select_related("commande", "chauffeur").get(pk=livraison.pk)
    )
    if livraison.chauffeur is None or livraison.chauffeur.utilisateur_id != par.pk:
        raise ErreurMetier("Cette livraison est confiée à un autre chauffeur.")
    if livraison.statut not in ACTIVES:
        raise ErreurMetier("Cette livraison est déjà terminée.")
    libelles = dict(INCIDENTS)
    if nature not in libelles:
        raise ErreurMetier("Choisissez le type d'incident.")
    if nature == "AUTRE" and not note.strip():
        raise ErreurMetier("Décrivez l'incident.")
    if len(note.strip()) > 150:
        raise ErreurMetier("Précision : 150 caractères au plus.")
    instant = instant or maintenant()
    texte = libelles[nature] + (f" : {note.strip()}" if note.strip() else "")
    livraison.incident, livraison.incident_le = texte[:200], instant
    livraison.save(update_fields=["incident", "incident_le"])
    journaliser(par, Action.INCIDENT, objet=livraison.commande.numero, detail=f"{texte} ({instant:%H:%M})")
    return livraison
