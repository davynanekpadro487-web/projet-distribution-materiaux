"""Services des paiements (F-42 à F-46, RG-14, RG-16, RG-17, RG-23).

- La facture est émise à la livraison qui solde la commande, numérotée sans trou (RG-23).
  En paiement différé, son échéance est la date d'émission plus le délai du client, et le
  solde devient une créance (RG-17).
- Le chauffeur enregistre l'encaissement ; le commercial le confirme le jour même. Un écart
  entre déclaré et remis déclenche une alerte au gérant (RG-16).
- Une facture est payée, partiellement payée ou impayée selon les encaissements confirmés.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core.choix import CanalPaiement
from apps.core.exceptions import ErreurMetier
from apps.core.horloge import aujourd_hui, maintenant
from apps.core.models import Action
from apps.core.permissions import a_un_role
from apps.core.roles import CHAUFFEUR, COMMERCIAL
from apps.core.services import journaliser, prochain_numero
from apps.core.templatetags.typo import fcfa

from .models import Creance, Encaissement, Facture, Relance, StatutFacture

CANAUX_A_REFERENCE = (CanalPaiement.WAVE, CanalPaiement.ORANGE_MONEY)


# ---------------------------------------------------------------- lecture


def total_echu(jour=None):
    """Somme des restes dus dont l'échéance est passée (F-46)."""
    jour = jour or aujourd_hui()
    qs = Creance.objects.filter(montant_du__gt=0, echeance__lt=jour)
    return int(qs.aggregate(t=Coalesce(Sum("montant_du"), 0))["t"])


def total_a_echoir(jour=None):
    """Somme des restes dus dont l'échéance n'est pas encore passée (F-45)."""
    jour = jour or aujourd_hui()
    qs = Creance.objects.filter(montant_du__gt=0, echeance__gte=jour)
    return int(qs.aggregate(t=Coalesce(Sum("montant_du"), 0))["t"])


def montant_regle(facture):
    """Somme des encaissements confirmés d'une facture (montants payés par le client)."""
    return int(facture.encaissements.filter(confirme=True).aggregate(t=Coalesce(Sum("montant"), 0))["t"])


def reste_du(facture):
    return max(0, facture.montant - montant_regle(facture))


def _mettre_a_jour_statut(facture):
    regle = montant_regle(facture)
    statut = (
        StatutFacture.PAYEE
        if regle >= facture.montant
        else StatutFacture.PARTIELLE if regle > 0 else StatutFacture.IMPAYEE
    )
    if statut != facture.statut:
        facture.statut = statut
        facture.save(update_fields=["statut"])
    return facture


def liste_de_relance(jour=None):
    """Créances ouvertes, de la plus en retard à la moins en retard (F-46)."""
    jour = jour or aujourd_hui()
    creances = (
        Creance.objects.filter(montant_du__gt=0)
        .select_related("facture__commande", "client")
        .prefetch_related("relances")
        .order_by("echeance")
    )
    return list(creances)


# ---------------------------------------------------------------- facture (RG-23)


@transaction.atomic
def emettre_facture(commande, montant, par, instant=None):
    """Émet la facture de la commande à la livraison qui la solde (RG-23).

    ``instant`` : heure de la confirmation sur le téléphone. Une livraison confirmée hors ligne le soir et
    reçue le lendemain est facturée le jour de la livraison, échéance comprise (audit B4, Q62).
    """
    existante = Facture.objects.filter(commande=commande).first()
    if existante is not None:
        return existante
    if montant <= 0:
        return None
    jour = timezone.localdate(instant) if instant is not None else aujourd_hui()
    differe = commande.mode_reglement == "DIFFERE"
    facture = Facture.objects.create(
        numero=prochain_numero("FAC"),
        montant=montant,
        date=jour,
        client=commande.client,
        commande=commande,
        echeance=jour + timedelta(days=commande.client.delai_paiement_jours) if differe else None,
    )
    if differe:
        Creance.objects.create(facture=facture, client=commande.client, montant_du=montant, echeance=facture.echeance)
    journaliser(
        par,
        Action.FACTURE,
        objet=facture.numero,
        detail=f"{commande.numero}, {fcfa(montant)}" + (f", échéance {facture.echeance:%d/%m}" if differe else ""),
    )
    return facture


# ---------------------------------------------------------------- encaissement à la livraison (F-42)


@transaction.atomic
def enregistrer_encaissement(par, livraison, montant, canal, reference="", uuid_client=None, date=None):
    """Le chauffeur enregistre l'argent reçu à la livraison (F-42, RG-16, RG-22). Idempotent par ``uuid_client``.

    Seul le chauffeur de la livraison encaisse, une fois la livraison confirmée, une seule fois par livraison,
    et jamais plus que le dû de la facture (audit A4, B5). Un renvoi de la même saisie rend l'encaissement
    déjà reçu (NF-06).
    """
    from apps.deliveries.models import TERMINEES, Livraison

    if not a_un_role(par, CHAUFFEUR):
        raise ErreurMetier("Seul le chauffeur enregistre un encaissement à la livraison (F-42).")
    if uuid_client:
        existant = Encaissement.objects.filter(uuid_client=uuid_client).first()
        if existant is not None:
            return existant  # renvoi d'une saisie déjà reçue : pas de doublon
    # Verrou sur la livraison : deux envois simultanés ne créent pas deux encaissements.
    livraison = (
        Livraison.objects.select_for_update(of=("self",)).select_related("commande", "chauffeur").get(pk=livraison.pk)
    )
    commande = livraison.commande
    if livraison.chauffeur is None:
        raise ErreurMetier(f"{commande.numero} est un retrait au dépôt : le paiement se règle au bureau (Q70).")
    if livraison.chauffeur.utilisateur_id != par.pk:
        raise ErreurMetier("Cette livraison est confiée à un autre chauffeur : il encaisse lui-même (RG-22).")
    if commande.mode_reglement != "A_LA_LIVRAISON":
        raise ErreurMetier("Cette commande est en paiement différé : rien à encaisser à la livraison (RG-14).")
    if livraison.statut not in TERMINEES:
        raise ErreurMetier(
            f"{commande.numero} n'est pas encore livrée : l'encaissement suit la confirmation de livraison (F-42)."
        )
    if livraison.tour_intermediaire:
        raise ErreurMetier(
            f"{commande.numero} se livre en plusieurs tours : tout s'encaisse à la dernière livraison (RG-23, Q41)."
        )
    if Encaissement.objects.filter(livraison=livraison).exists():
        raise ErreurMetier(f"L'encaissement de {commande.numero} est déjà enregistré (F-42).")
    facture = Facture.objects.select_for_update().filter(commande=commande).first()
    if facture is None:
        raise ErreurMetier(f"{commande.numero} n'a pas de facture : rien à encaisser (RG-23).")
    if facture.creances.exists():
        raise ErreurMetier(f"Le dû de {commande.numero} est passé en créance : le paiement se règle au bureau (RG-17).")
    if montant <= 0:
        raise ErreurMetier("Le montant reçu doit être positif.")
    deja = Encaissement.objects.filter(facture=facture).aggregate(t=Coalesce(Sum("montant"), 0))["t"]
    du = max(0, facture.montant - deja)
    if montant > du:
        raise ErreurMetier(
            f"Le montant reçu dépasse le dû de {commande.numero} : {fcfa(du)} au plus. "
            "Rendez la monnaie au client (RG-16)."
        )
    if canal not in CanalPaiement.values:
        raise ErreurMetier("Choisissez le moyen de paiement : espèces, Wave ou Orange Money (RG-14).")
    if canal in CANAUX_A_REFERENCE and not reference.strip():
        raise ErreurMetier("Saisissez la référence de la transaction Wave ou Orange Money (F-42).")
    if len(reference.strip()) > 60:
        raise ErreurMetier("Référence de la transaction : 60 caractères au plus.")
    donnees = dict(
        montant=montant,
        canal=canal,
        reference=reference.strip(),
        date=date or maintenant(),
        livraison=livraison,
        facture=facture,
        chauffeur=livraison.chauffeur,
    )
    if uuid_client:
        donnees["uuid_client"] = uuid_client
    encaissement = Encaissement.objects.create(**donnees)
    journaliser(
        par,
        Action.ENCAISSEMENT,
        objet=commande.numero,
        detail=f"{fcfa(montant)} en {CanalPaiement(canal).label}"
        + (f", réf. {reference.strip()}" if reference.strip() else ""),
    )
    return encaissement


# ---------------------------------------------------------------- rapprochement (F-43, RG-16)


def _reste_en_creance(facture):
    """Paiement partiel à la livraison : le reste dû devient une créance (RG-17, audit A5, Q60).

    Le reste était dû à la livraison : la créance est à échéance le jour de la facture, et suit le parcours
    des créances (liste de relance, paiement du reste, encours du client). Rien si la facture est réglée.
    """
    reste = reste_du(facture)
    if reste <= 0:
        return None
    creance = facture.creances.select_for_update().first()
    if creance is None:
        return Creance.objects.create(facture=facture, client=facture.client, montant_du=reste, echeance=facture.date)
    creance.montant_du = reste
    creance.save(update_fields=["montant_du"])
    return creance


@transaction.atomic
def confirmer_encaissement(par, encaissement, montant_remis):
    """Le commercial confirme la remise des fonds ; un écart alerte le gérant (F-43, RG-16).

    La facture passe « Payée » ; une commande payée à la livraison sans écart est clôturée. Si le client n'a
    payé qu'une partie à la livraison, le reste devient une créance suivie comme les autres (RG-17, Q60).
    """
    if not a_un_role(par, COMMERCIAL):
        raise ErreurMetier("Seul le commercial confirme la remise des fonds (RG-09, RG-16).")
    encaissement = Encaissement.objects.select_for_update().get(pk=encaissement.pk)
    if encaissement.confirme:
        raise ErreurMetier("Cet encaissement est déjà confirmé.")
    if montant_remis < 0:
        raise ErreurMetier("Le montant remis ne peut pas être négatif.")
    encaissement.confirme, encaissement.confirme_par, encaissement.confirme_le = True, par, maintenant()
    encaissement.montant_remis = montant_remis
    encaissement.save(update_fields=["confirme", "confirme_par", "confirme_le", "montant_remis"])
    numero = (
        encaissement.livraison.commande.numero
        if encaissement.livraison_id
        else (encaissement.facture.numero if encaissement.facture_id else "")
    )
    ecart = encaissement.montant - montant_remis
    creance = None
    if encaissement.facture_id:
        _mettre_a_jour_statut(encaissement.facture)
        if encaissement.livraison_id and encaissement.facture.commande.mode_reglement != "DIFFERE":
            creance = _reste_en_creance(encaissement.facture)
    journaliser(
        par,
        Action.CONFIRMATION_ENCAISSEMENT,
        objet=numero,
        detail=f"Déclaré {fcfa(encaissement.montant)}, remis {fcfa(montant_remis)}"
        + (f" : écart de {fcfa(abs(ecart))}, gérant alerté" if ecart else "")
        + (f" ; reste de {fcfa(creance.montant_du)} en créance" if creance else ""),
    )
    if encaissement.facture_id:
        commande = encaissement.facture.commande
        if commande and not ecart and encaissement.facture.statut == StatutFacture.PAYEE:
            from apps.orders.models import StatutCommande

            if commande.statut in (StatutCommande.LIVREE, StatutCommande.LIVREE_PARTIELLEMENT):
                commande.statut = StatutCommande.CLOTUREE
                commande.save(update_fields=["statut"])
    return encaissement


# ---------------------------------------------------------------- livrée, jamais encaissée (audit N1)


def livrees_non_encaissees(jour=None):
    """Livraisons payables à la livraison, livrées avant aujourd'hui, dont le dû n'est suivi nulle part (F-48, N1).

    Ni encaissement saisi par le chauffeur, ni créance ouverte, et une facture qui n'est pas réglée. Le jour même,
    le chauffeur peut encore encaisser : elles ne comptent qu'à partir du lendemain.
    """
    from apps.deliveries.models import TERMINEES, Livraison

    jour = jour or aujourd_hui()
    return (
        Livraison.objects.filter(
            statut__in=TERMINEES,
            tour_intermediaire=False,
            commande__mode_reglement="A_LA_LIVRAISON",
            confirmee_le__date__lt=jour,
            encaissements__isnull=True,
            commande__facture__isnull=False,
            commande__facture__creances__isnull=True,
        )
        .exclude(commande__facture__statut=StatutFacture.PAYEE)
        .select_related("commande__client", "commande__facture", "chauffeur")
        .order_by("confirmee_le")
    )


@transaction.atomic
def passer_en_creance(par, livraison):
    """Livrée sans être encaissée : le commercial passe le dû en créance (F-46, RG-17, audit N1).

    Le client n'a pas payé à la livraison et le chauffeur n'a rien saisi. Le dû rejoint les créances : échéance
    le jour de la facture (il était dû à la livraison), relances et paiement au bureau. Le chauffeur ne
    l'encaisse plus ensuite.
    """
    from apps.deliveries.models import TERMINEES, Livraison

    if not a_un_role(par, COMMERCIAL):
        raise ErreurMetier("Seul le commercial passe un dû en créance (RG-09).")
    livraison = Livraison.objects.select_for_update().select_related("commande").get(pk=livraison.pk)
    commande = livraison.commande
    if commande.mode_reglement != "A_LA_LIVRAISON":
        raise ErreurMetier(f"{commande.numero} est en paiement différé : sa créance suit déjà la facture (RG-17).")
    if livraison.statut not in TERMINEES:
        raise ErreurMetier(f"{commande.numero} n'est pas encore livrée : rien n'est dû (F-42).")
    if livraison.tour_intermediaire:
        raise ErreurMetier(f"{commande.numero} se livre en plusieurs tours : le dû suit la dernière livraison (Q41).")
    if livraison.encaissements.exists():
        raise ErreurMetier(
            f"Un encaissement est déjà saisi pour {commande.numero} : confirmez-le au rapprochement (F-43)."
        )
    facture = Facture.objects.select_for_update().filter(commande=commande).first()
    if facture is None:
        raise ErreurMetier(f"{commande.numero} n'a pas de facture : rien n'est dû (RG-23).")
    if facture.creances.exists():
        raise ErreurMetier(f"Le dû de {commande.numero} est déjà en créance.")
    creance = _reste_en_creance(facture)
    if creance is None:
        raise ErreurMetier(f"La facture {facture.numero} est réglée : rien à passer en créance.")
    journaliser(
        par,
        Action.MISE_EN_CREANCE,
        objet=commande.numero,
        detail=f"{fcfa(creance.montant_du)} non encaissés à la livraison du {facture.date:%d/%m}, "
        f"facture {facture.numero}",
    )
    return creance


# ---------------------------------------------------------------- paiement différé et relances (F-44, F-46)


@transaction.atomic
def enregistrer_paiement(par, facture, montant, canal="", reference=""):
    """Paiement total ou partiel d'une facture en différé ; la facture et la créance se mettent à jour (F-44)."""
    if not a_un_role(par, COMMERCIAL):
        raise ErreurMetier("Seul le commercial enregistre un paiement (RG-22).")
    facture = Facture.objects.select_for_update().get(pk=facture.pk)
    reste = reste_du(facture)
    if montant <= 0:
        raise ErreurMetier("Le montant payé doit être positif.")
    if montant > reste:
        raise ErreurMetier(f"Le reste dû sur {facture.numero} est de {fcfa(reste)}.")
    if canal in CANAUX_A_REFERENCE and not reference.strip():
        raise ErreurMetier("Saisissez la référence de la transaction Wave ou Orange Money.")
    instant = maintenant()
    Encaissement.objects.create(
        montant=montant,
        canal=canal,
        reference=reference.strip(),
        date=instant,
        facture=facture,
        confirme=True,
        confirme_par=par,
        confirme_le=instant,
        montant_remis=montant,
    )
    for creance in facture.creances.select_for_update().filter(montant_du__gt=0):
        creance.montant_du = reste_du(facture)
        creance.save(update_fields=["montant_du"])
    _mettre_a_jour_statut(facture)
    journaliser(
        par,
        Action.PAIEMENT,
        objet=facture.numero,
        detail=f"{fcfa(montant)} reçus de {facture.client.nom_raison} ; reste {fcfa(reste_du(facture))}",
    )
    return facture


def paiement_au_bureau_possible(commande, facture):
    """Retrait au dépôt payé au retrait : un reste dû, sans créance ouverte (audit N2, Q70).

    En paiement différé, la facture a sa créance et se règle depuis l'écran Créances (F-44).
    """
    return (
        facture is not None
        and commande.mode_reception == "RETRAIT"
        and commande.mode_reglement != "DIFFERE"
        and reste_du(facture) > 0
        and not facture.creances.exists()
    )


@transaction.atomic
def noter_relance(par, creance, canal, note=""):
    """Trace une relance de créance et son résultat (F-46)."""
    if not a_un_role(par, COMMERCIAL):
        raise ErreurMetier("Seul le commercial relance les clients (F-46).")
    relance = Relance.objects.create(creance=creance, canal=canal, note=note.strip(), date=maintenant(), auteur=par)
    journaliser(
        par,
        Action.RELANCE,
        objet=creance.facture.numero,
        detail=f"{relance.get_canal_display()}" + (f" : {note.strip()}" if note.strip() else ""),
    )
    return relance
