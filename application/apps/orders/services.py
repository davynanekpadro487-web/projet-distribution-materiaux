"""Services des commandes (F-21 à F-25).

- Prix d'une ligne : catalogue, puis palier, puis remise du client ; le détail est tracé (RG-21).
- Validation : compte validé (RG-18), stock disponible ligne par ligne (RG-04), plafond de crédit
  en paiement différé (RG-15) ; elle réserve le stock (RG-03).
- Statuts dans l'ordre, sans retour en arrière, sauf annulation avant préparation (RG-11).
- Seul le commercial saisit, valide, refuse ou annule ; seul le gérant accorde un dépassement
  de plafond (RG-09, RG-22). Chaque action est journalisée (F-05).
"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Action
from apps.core.permissions import a_un_role
from apps.core.roles import COMMERCIAL, GERANT
from apps.core.services import journaliser, prochain_numero
from apps.core.templatetags.typo import fcfa, milliers

from .models import Commande, LigneCommande, ModeReglement, StatutCommande

S = StatutCommande

# Transitions permises (RG-11). Livrée partiellement et retours arrivent avec les livraisons (Sprint 3).
TRANSITIONS = {
    S.EN_ATTENTE: {S.VALIDEE, S.ANNULEE},
    S.VALIDEE: {S.EN_PREPARATION, S.EN_LIVRAISON, S.ANNULEE},
    S.EN_PREPARATION: {S.EN_LIVRAISON},
    S.EN_LIVRAISON: {S.LIVREE, S.LIVREE_PARTIELLEMENT, S.ANNULEE},
    S.LIVREE: {S.CLOTUREE},
    S.LIVREE_PARTIELLEMENT: {S.CLOTUREE},
    S.CLOTUREE: set(),
    S.ANNULEE: set(),
}

# Étapes affichées sur la commande (ak-etapes).
ETAPES = [S.EN_ATTENTE, S.VALIDEE, S.EN_PREPARATION, S.EN_LIVRAISON, S.LIVREE]


@dataclass(frozen=True)
class DetailPrix:
    prix_unitaire: int  # prix catalogue
    prix_palier: int  # après le palier de quantité
    remise: Decimal  # remise du client, en %
    prix_applique: int  # après la remise, arrondi au franc

    def montant(self, quantite):
        return quantite * self.prix_applique


def detail_prix(produit, quantite, remise_pourcent=0):
    """Prix d'une ligne : catalogue, puis palier de quantité, puis remise du client (F-27, RG-21).

    Le détail est renvoyé pour être tracé sur la ligne. Montants en FCFA entiers.
    """
    palier = produit.paliers.filter(qte_min__lte=quantite).order_by("-qte_min").first()
    prix_palier = palier.prix if palier else produit.prix
    remise = Decimal(str(remise_pourcent))
    applique = (Decimal(prix_palier) * (Decimal(100) - remise) / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return DetailPrix(produit.prix, prix_palier, remise, int(applique))


def verifier_transition(actuel, cible):
    """Refuse un retour en arrière ou un saut interdit entre statuts (RG-11)."""
    if cible not in TRANSITIONS.get(actuel, set()):
        raise ErreurMetier(f"Une commande « {S(actuel).label} » ne peut pas passer à « {S(cible).label} » (RG-11).")


def _exiger(par, role, message):
    if not a_un_role(par, role):
        raise ErreurMetier(message)


def _exiger_commercial(par):
    _exiger(par, COMMERCIAL, "Seul le commercial saisit, valide ou refuse une commande (RG-09, RG-22).")


# ---------------------------------------------------------------- saisie (F-22)


def _regrouper(lignes):
    """[(produit, quantité)] → quantités regroupées par produit, dans l'ordre de saisie."""
    total = defaultdict(int)
    ordre = []
    for produit, quantite in lignes:
        if quantite <= 0:
            continue
        if produit.pk not in total:
            ordre.append(produit)
        total[produit.pk] += quantite
    return [(p, total[p.pk]) for p in ordre]


def _verifier_donnees(client, lignes, mode_reglement):
    if not lignes:
        raise ErreurMetier("Ajoutez au moins un produit avec une quantité.")
    for produit, _ in lignes:
        if not produit.actif:
            raise ErreurMetier(f"{produit.code} est retiré de la vente.")
    if mode_reglement == ModeReglement.DIFFERE and not client.paiement_differe_autorise:
        raise ErreurMetier(
            f"{client.nom_raison} n'est pas autorisé au paiement différé : "
            "choisissez le paiement à la livraison (RG-14, RG-15)."
        )


def _ecrire_lignes(commande, lignes):
    commande.lignes.all().delete()
    total = 0
    for produit, quantite in lignes:
        prix = detail_prix(produit, quantite, commande.client.remise)
        LigneCommande.objects.create(
            commande=commande,
            produit=produit,
            quantite=quantite,
            prix_unitaire=prix.prix_unitaire,
            prix_palier=prix.prix_palier,
            remise=prix.remise,
            prix_applique=prix.prix_applique,
        )
        total += prix.montant(quantite)
    commande.total = total
    return total


def _texte_lignes(lignes):
    return ", ".join(f"{milliers(q)} {p.code}" for p, q in lignes)


CHAMPS_SAISIE = (
    "canal",
    "mode_reception",
    "mode_reglement",
    "canal_paiement_prevu",
    "adresse_livraison",
    "date_souhaitee",
    "precision_souhaitee",
)


@transaction.atomic
def creer_commande(par, client, lignes, **donnees):
    """Saisit une commande reçue au bureau, par WhatsApp ou par email (F-22). Statut « En attente »."""
    _exiger_commercial(par)
    lignes = _regrouper(lignes)
    _verifier_donnees(client, lignes, donnees.get("mode_reglement"))
    commande = Commande(
        numero=prochain_numero("CMD"), date=maintenant(), client=client, saisie_par=par, statut=S.EN_ATTENTE
    )
    for champ in CHAMPS_SAISIE:
        setattr(commande, champ, donnees.get(champ) or ("" if champ != "date_souhaitee" else None))
    if not commande.adresse_livraison:
        commande.adresse_livraison = client.adresse_livraison
    commande.save()
    _ecrire_lignes(commande, lignes)
    commande.save(update_fields=["total"])
    journaliser(
        par,
        Action.SAISIE_COMMANDE,
        objet=commande.numero,
        detail=f"{client.nom_raison}, {commande.get_canal_display().lower()} : {_texte_lignes(lignes)}, "
        f"{fcfa(commande.total)}",
    )
    return commande


@transaction.atomic
def creer_commande_portail(utilisateur, lignes, **donnees):
    """Commande passée par le client sur le portail (F-21, F-30, F-31). Statut « En attente ».

    Le compte doit être validé (RG-18) ; le paiement différé est réservé aux sociétés autorisées (RG-15).
    """
    from apps.core.roles import CLIENT

    if not a_un_role(utilisateur, CLIENT):
        raise ErreurMetier("Seul un client commande depuis le portail.")
    client = getattr(utilisateur, "client", None)
    if client is None:
        raise ErreurMetier("Votre compte n'est rattaché à aucun client : contactez votre commercial.")
    if not client.compte_valide:
        raise ErreurMetier(
            "Votre compte attend la validation de votre commercial : vous pourrez commander ensuite (RG-18)."
        )
    lignes = _regrouper(lignes)
    _verifier_donnees(client, lignes, donnees.get("mode_reglement"))
    commande = Commande(
        numero=prochain_numero("CMD"), date=maintenant(), client=client, canal="PORTAIL", statut=S.EN_ATTENTE
    )
    for champ in CHAMPS_SAISIE:
        if champ != "canal":
            setattr(commande, champ, donnees.get(champ) or ("" if champ != "date_souhaitee" else None))
    if not commande.adresse_livraison and commande.mode_reception == "LIVRAISON":
        commande.adresse_livraison = client.adresse_livraison
    commande.save()
    _ecrire_lignes(commande, lignes)
    commande.save(update_fields=["total"])
    journaliser(
        utilisateur,
        Action.COMMANDE_PORTAIL,
        objet=commande.numero,
        detail=f"{client.nom_raison} : {_texte_lignes(lignes)}, {fcfa(commande.total)}, "
        f"{commande.get_mode_reglement_display().lower()}",
    )
    return commande


@transaction.atomic
def modifier_commande(par, commande, lignes, **donnees):
    """Modifie une commande encore « En attente ». Un accord de crédit déjà demandé est à refaire."""
    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut != S.EN_ATTENTE:
        raise ErreurMetier("Seule une commande en attente se modifie (RG-11).")
    lignes = _regrouper(lignes)
    _verifier_donnees(commande.client, lignes, donnees.get("mode_reglement"))
    ancien_total = commande.total
    for champ in CHAMPS_SAISIE:
        setattr(commande, champ, donnees.get(champ) or ("" if champ != "date_souhaitee" else None))
    _ecrire_lignes(commande, lignes)
    if commande.total != ancien_total or commande.mode_reglement != ModeReglement.DIFFERE:
        commande.accord_demande_le = commande.accord_credit_le = commande.accord_credit_par = None
        commande.accord_credit_accorde = None
        commande.motif_accord = ""
    commande.save()
    journaliser(
        par,
        Action.MODIFICATION_COMMANDE,
        objet=commande.numero,
        detail=f"{_texte_lignes(lignes)}, {fcfa(ancien_total)} → {fcfa(commande.total)}",
    )
    return commande


# ---------------------------------------------------------------- contrôles et validation (F-23)


@dataclass
class Controle:
    ok: bool
    titre: str
    texte: str = ""


def controle_stock(commande):
    """Pour chaque produit : demandé, disponible, suffisant (RG-04)."""
    from apps.stock.services import stock_disponible

    demandes = defaultdict(int)
    produits = {}
    for ligne in commande.lignes.select_related("produit"):
        demandes[ligne.produit_id] += ligne.quantite
        produits[ligne.produit_id] = ligne.produit
    resultat = []
    for pk, demande in demandes.items():
        dispo = stock_disponible(produits[pk])
        resultat.append(
            {
                "produit": produits[pk],
                "demande": demande,
                "disponible": dispo,
                "ok": demande <= dispo,
                "pct": min(100, round(demande * 100 / dispo, 1)) if dispo > 0 else 100,
            }
        )
    return resultat


def controle_credit(commande):
    """Encours, commande, plafond et dépassement pour une commande en paiement différé (RG-15).

    L'encours comparé au plafond compte les créances et les autres commandes différées déjà validées,
    pas encore facturées (audit A1, Q59) ; la commande contrôlée n'y est pas comptée deux fois.
    """
    from apps.clients.services import encours, engage_non_facture

    client = commande.client
    creances = encours(client)
    engage = engage_non_facture(client, sauf=commande)
    actuel = creances + engage
    apres = actuel + commande.total
    echelle = max(apres, client.plafond_credit, 1) / 0.9
    return {
        "creances": creances,
        "engage": engage,
        "encours": actuel,
        "apres": apres,
        "plafond": client.plafond_credit,
        "depassement": max(0, apres - client.plafond_credit),
        "depasse": apres > client.plafond_credit,
        "pct_encours": round(actuel * 100 / echelle, 1),
        "pct_commande": round(commande.total * 100 / echelle, 1),
        "pct_plafond": round(client.plafond_credit * 100 / echelle, 1),
    }


def accord_requis(commande):
    """Vrai si la commande différée dépasse le plafond sans accord donné par le gérant (RG-15)."""
    if commande.mode_reglement != ModeReglement.DIFFERE:
        return False
    return controle_credit(commande)["depasse"] and commande.accord_credit_accorde is not True


@transaction.atomic
def valider_commande(par, commande):
    """Valide la commande et réserve le stock (F-23, RG-03, RG-04, RG-15, RG-18)."""
    from apps.catalog.models import Produit
    from apps.clients.models import Client

    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().select_related("client").get(pk=commande.pk)
    verifier_transition(commande.statut, S.VALIDEE)
    if commande.mode_reglement == ModeReglement.DIFFERE:
        # Verrou sur le client : deux commandes différées validées en même temps ne passent pas chacune
        # sous le plafond en ignorant l'autre (RG-15, audit A1).
        Client.objects.select_for_update().get(pk=commande.client_id)
    if not commande.client.compte_valide:
        raise ErreurMetier(f"Le compte de {commande.client.nom_raison} n'est pas encore validé (RG-18).")
    if commande.mode_reglement == ModeReglement.DIFFERE and not commande.client.paiement_differe_autorise:
        raise ErreurMetier("Ce client n'est pas autorisé au paiement différé (RG-15).")
    # Verrou sur les produits : deux validations simultanées ne réservent pas deux fois le même stock.
    list(Produit.objects.select_for_update().filter(lignes_commande__commande=commande))
    manques = [c for c in controle_stock(commande) if not c["ok"]]
    if manques:
        raise ErreurMetier(
            " ; ".join(
                f"Stock insuffisant pour {c['produit'].code} : {milliers(c['disponible'])} disponibles pour "
                f"{milliers(c['demande'])} demandées"
                for c in manques
            )
            + ". Réduisez la quantité ou attendez la prochaine production (RG-04)."
        )
    if accord_requis(commande):
        credit = controle_credit(commande)
        raise ErreurMetier(
            f"Plafond de crédit dépassé : l'encours passerait à {fcfa(credit['apres'])} pour un plafond de "
            f"{fcfa(credit['plafond'])}. L'accord du gérant est requis (RG-15)."
        )
    commande.statut = S.VALIDEE
    commande.validee_le, commande.validee_par = maintenant(), par
    commande.save(update_fields=["statut", "validee_le", "validee_par"])
    reserve = ", ".join(
        f"{milliers(ligne.quantite)} {ligne.produit.code}" for ligne in commande.lignes.select_related("produit")
    )
    journaliser(par, Action.VALIDATION, objet=commande.numero, detail=f"Commande validée, réservé : {reserve}")
    return commande


@transaction.atomic
def passer_a_la_livraison_et_valider(par, commande):
    """Le client paiera à la livraison : plus de contrôle de plafond, puis validation (RG-14, RG-15)."""
    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut != S.EN_ATTENTE:
        raise ErreurMetier("Seule une commande en attente change de mode de paiement.")
    commande.mode_reglement = ModeReglement.A_LA_LIVRAISON
    commande.save(update_fields=["mode_reglement"])
    journaliser(
        par,
        Action.MODIFICATION_COMMANDE,
        objet=commande.numero,
        detail="Paiement différé remplacé par un paiement à la livraison",
    )
    return valider_commande(par, commande)


@transaction.atomic
def demander_accord(par, commande):
    """Le commercial demande au gérant d'accorder le dépassement de plafond (RG-15)."""
    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut != S.EN_ATTENTE or commande.mode_reglement != ModeReglement.DIFFERE:
        raise ErreurMetier("Un accord de crédit se demande pour une commande en attente, en paiement différé.")
    if not controle_credit(commande)["depasse"]:
        raise ErreurMetier("Le plafond n'est pas dépassé : vous pouvez valider directement.")
    if commande.accord_demande_le and commande.accord_credit_le is None:
        raise ErreurMetier("L'accord a déjà été demandé au gérant.")
    commande.accord_demande_le = maintenant()
    commande.accord_credit_le = commande.accord_credit_par = commande.accord_credit_accorde = None
    commande.motif_accord = ""
    commande.save(
        update_fields=[
            "accord_demande_le",
            "accord_credit_le",
            "accord_credit_par",
            "accord_credit_accorde",
            "motif_accord",
        ]
    )
    credit = controle_credit(commande)
    journaliser(
        par,
        Action.DEMANDE_ACCORD,
        objet=commande.numero,
        detail=f"Encours porté à {fcfa(credit['apres'])}, plafond {fcfa(credit['plafond'])}",
    )
    return commande


@transaction.atomic
def decider_accord(par, commande, accorde, motif=""):
    """Le gérant accorde ou refuse le dépassement de plafond (RG-15, RG-22)."""
    _exiger(par, GERANT, "Seul le gérant accorde un dépassement de plafond (RG-15, RG-22).")
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut != S.EN_ATTENTE or commande.accord_demande_le is None:
        raise ErreurMetier("Aucun accord de crédit n'est demandé pour cette commande.")
    if commande.accord_credit_le is not None:
        raise ErreurMetier("Le gérant a déjà décidé pour cette commande.")
    if not accorde and not motif.strip():
        raise ErreurMetier("Indiquez le motif du refus : le commercial le transmettra au client.")
    commande.accord_credit_accorde = accorde
    commande.accord_credit_par, commande.accord_credit_le = par, maintenant()
    commande.motif_accord = motif.strip()
    commande.save(update_fields=["accord_credit_accorde", "accord_credit_par", "accord_credit_le", "motif_accord"])
    journaliser(
        par,
        Action.DECISION_ACCORD,
        objet=commande.numero,
        detail=("Dépassement accordé" if accorde else "Dépassement refusé")
        + (f" : {motif.strip()}" if motif.strip() else ""),
    )
    return commande


@transaction.atomic
def refuser_commande(par, commande, motif):
    """Refus avec motif d'une commande en attente (F-23). Elle passe « Annulée »."""
    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut != S.EN_ATTENTE:
        raise ErreurMetier("Seule une commande en attente se refuse ; une commande validée s'annule.")
    if not motif.strip():
        raise ErreurMetier("Le motif du refus est obligatoire (F-23).")
    verifier_transition(commande.statut, S.ANNULEE)
    commande.statut, commande.motif_refus = S.ANNULEE, motif.strip()
    commande.save(update_fields=["statut", "motif_refus"])
    journaliser(par, Action.REFUS_COMMANDE, objet=commande.numero, detail=motif.strip())
    return commande


@transaction.atomic
def annuler_commande(par, commande, motif):
    """Annulation avant préparation : le stock réservé est libéré (F-25, RG-03, RG-11)."""
    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    if commande.statut != S.VALIDEE:
        raise ErreurMetier("Une commande s'annule seulement avant sa préparation (RG-11).")
    if not motif.strip():
        raise ErreurMetier("Le motif de l'annulation est obligatoire.")
    verifier_transition(commande.statut, S.ANNULEE)
    commande.statut, commande.motif_refus = S.ANNULEE, motif.strip()
    commande.save(update_fields=["statut", "motif_refus"])
    journaliser(par, Action.ANNULATION_COMMANDE, objet=commande.numero, detail=f"Stock libéré : {motif.strip()}")
    return commande


@transaction.atomic
def cloturer_commande(par, commande):
    """Clôture une commande livrée : encaissement réglé ou créance enregistrée (plan §3.2, RG-11, RG-17).

    Payée à la livraison, la commande se clôture quand la facture est payée, ou quand le reste d'un paiement
    partiel est passé en créance au rapprochement (audit A5, Q60).
    """
    from apps.payments.models import Facture, StatutFacture

    _exiger_commercial(par)
    commande = Commande.objects.select_for_update().get(pk=commande.pk)
    verifier_transition(commande.statut, S.CLOTUREE)
    facture = Facture.objects.filter(commande=commande).first()
    if facture is None:
        raise ErreurMetier("Aucune facture n'est émise pour cette commande.")
    reste_en_creance = facture.creances.filter(montant_du__gt=0).exists()
    if commande.mode_reglement != ModeReglement.DIFFERE and facture.statut != StatutFacture.PAYEE:
        if facture.encaissements.filter(confirme=False).exists():
            raise ErreurMetier(
                "L'encaissement n'est pas encore confirmé par le bureau : "
                "la commande ne peut pas être clôturée (RG-16)."
            )
        if not facture.encaissements.exists():
            raise ErreurMetier(
                f"Aucun encaissement n'est enregistré pour {commande.numero} : le chauffeur le saisit après la "
                "livraison (F-42)."
            )
        if not reste_en_creance:
            raise ErreurMetier(f"{facture.numero} n'est pas réglée : la commande ne peut pas être clôturée (RG-17).")
    ecarts = [
        e
        for e in facture.encaissements.filter(confirme=True, ecart_resolu=False, montant_remis__isnull=False)
        if e.montant != e.montant_remis
    ]
    if ecarts:
        raise ErreurMetier("Un écart d'encaissement est en examen par le gérant : la commande reste ouverte (RG-16).")
    commande.statut = S.CLOTUREE
    commande.save(update_fields=["statut"])
    journaliser(
        par,
        Action.CLOTURE_COMMANDE,
        objet=commande.numero,
        detail=(
            "Créance enregistrée"
            if commande.mode_reglement == ModeReglement.DIFFERE
            else "Reste en créance" if reste_en_creance else "Encaissement réglé"
        ),
    )
    return commande


# ---------------------------------------------------------------- devis (F-26, RG-20)


def expirer_devis(jour=None):
    """Passe « Expiré » les devis envoyés dont la date de validité est dépassée (RG-20).

    Appelée chaque nuit par ``python manage.py taches_du_jour``, et non plus à l'affichage des devis : une
    consultation n'écrit rien (audit, écarts mineurs). L'écran lit ``Devis.statut_du_jour`` en attendant.
    """
    from apps.core.horloge import aujourd_hui

    from .models import Devis, StatutDevis

    jour = jour or aujourd_hui()
    return Devis.objects.filter(statut=StatutDevis.ENVOYE, date_validite__lt=jour).update(statut=StatutDevis.EXPIRE)


def _ecrire_lignes_devis(devis, lignes):
    from .models import LigneDevis

    total = 0
    for produit, quantite in lignes:
        prix = detail_prix(produit, quantite, devis.client.remise)
        LigneDevis.objects.create(
            devis=devis,
            produit=produit,
            quantite=quantite,
            prix_unitaire=prix.prix_unitaire,
            prix_palier=prix.prix_palier,
            remise=prix.remise,
            prix=prix.prix_applique,
        )
        total += prix.montant(quantite)
    devis.total = total
    devis.save(update_fields=["total"])
    return total


@transaction.atomic
def creer_devis(par, client, lignes):
    """Établit un devis au prix courant, valable le nombre de jours paramétré (F-26, RG-20, RG-21)."""
    from datetime import timedelta

    from apps.core.horloge import aujourd_hui
    from apps.core.models import Parametres

    from .models import Devis, StatutDevis

    _exiger_commercial(par)
    lignes = _regrouper(lignes)
    _verifier_donnees(client, lignes, ModeReglement.A_LA_LIVRAISON)
    jour = aujourd_hui()
    devis = Devis.objects.create(
        numero=prochain_numero("DEV"),
        client=client,
        date=jour,
        statut=StatutDevis.ENVOYE,
        date_validite=jour + timedelta(days=Parametres.courants().validite_devis_jours),
    )
    _ecrire_lignes_devis(devis, lignes)
    journaliser(
        par,
        Action.SAISIE_DEVIS,
        objet=devis.numero,
        detail=f"{client.nom_raison} : {_texte_lignes(lignes)}, {fcfa(devis.total)}, valable jusqu'au "
        f"{devis.date_validite:%d/%m}"
        + (f", remise client de {client.remise.normalize():f} % appliquée" if client.remise else ""),
    )
    return devis


def devis_valable(devis, jour=None):
    from apps.core.horloge import aujourd_hui

    from .models import StatutDevis

    return devis.statut == StatutDevis.ENVOYE and devis.date_validite >= (jour or aujourd_hui())


@transaction.atomic
def transformer_devis(par, devis, **donnees):
    """Transforme un devis encore valable en commande, aux prix du devis (F-26, RG-20)."""
    from .models import Devis, LigneCommande, StatutDevis

    _exiger_commercial(par)
    devis = Devis.objects.select_for_update().select_related("client").get(pk=devis.pk)
    if devis.statut == StatutDevis.TRANSFORME:
        raise ErreurMetier(f"{devis.numero} est déjà transformé en {devis.commande.numero}.")
    if not devis_valable(devis):
        raise ErreurMetier(
            f"{devis.numero} a expiré le {devis.date_validite:%d/%m} : rééditez-le au prix courant (RG-20)."
        )
    reglement = donnees.get("mode_reglement") or ModeReglement.A_LA_LIVRAISON
    lignes = [(ligne.produit, ligne.quantite) for ligne in devis.lignes.select_related("produit")]
    _verifier_donnees(devis.client, lignes, reglement)
    commande = Commande(
        numero=prochain_numero("CMD"),
        date=maintenant(),
        client=devis.client,
        saisie_par=par,
        statut=S.EN_ATTENTE,
        canal=donnees.get("canal") or "BUREAU",
    )
    for champ in CHAMPS_SAISIE:
        if champ != "canal":
            setattr(commande, champ, donnees.get(champ) or ("" if champ != "date_souhaitee" else None))
    commande.mode_reglement = reglement
    if not commande.adresse_livraison:
        commande.adresse_livraison = devis.client.adresse_livraison
    commande.save()
    for ligne in devis.lignes.all():
        # RG-20 : la commande garde le prix du devis, même si le catalogue a changé depuis.
        LigneCommande.objects.create(
            commande=commande,
            produit=ligne.produit,
            quantite=ligne.quantite,
            prix_unitaire=ligne.prix_unitaire,
            prix_palier=ligne.prix_palier,
            remise=ligne.remise,
            prix_applique=ligne.prix,
        )
    commande.total = devis.total
    commande.save(update_fields=["total"])
    devis.statut, devis.commande = StatutDevis.TRANSFORME, commande
    devis.save(update_fields=["statut", "commande"])
    journaliser(par, Action.TRANSFORMATION_DEVIS, objet=devis.numero, detail=f"Transformé en {commande.numero}")
    journaliser(
        par,
        Action.SAISIE_COMMANDE,
        objet=commande.numero,
        detail=f"Issue du devis {devis.numero}, {fcfa(commande.total)}",
    )
    return commande


def reeditions(devis):
    """Numéros des devis issus des rééditions de ``devis``, du plus ancien au plus récent (RG-20, Q66).

    La trace est la ligne « Devis réédité » du journal : aucun champ n'est ajouté au modèle.
    """
    import re

    from apps.core.models import JournalAction

    numeros = []
    for detail in (
        JournalAction.objects.filter(action=Action.REEDITION_DEVIS, objet=devis.numero)
        .order_by("date", "id")
        .values_list("detail", flat=True)
    ):
        suite = re.search(r"DEV-\d+", detail)
        if suite:
            numeros.append(suite.group(0))
    return numeros


@transaction.atomic
def reediter_devis(par, devis, reeditions_vues=None):
    """Réédite un devis expiré au prix courant : nouveau numéro, nouvelle validité (RG-20).

    Un devis peut être réédité plusieurs fois, chaque fois sous un nouveau numéro (Q66, choix de Davyna du
    04/12/2026). Contre le double clic (audit B9), le devis est verrouillé et l'écran envoie le nombre de
    rééditions qu'il affichait (``reeditions_vues``) : si une réédition a eu lieu depuis, l'envoi est refusé.
    """
    from .models import Devis, StatutDevis

    _exiger_commercial(par)
    devis = Devis.objects.select_for_update().get(pk=devis.pk)
    deja = reeditions(devis)
    if reeditions_vues is not None and reeditions_vues != len(deja):
        raise ErreurMetier(f"{devis.numero} vient d'être réédité" + (f" : {deja[-1]}." if deja else "."))
    if devis.statut == StatutDevis.TRANSFORME:
        raise ErreurMetier("Un devis transformé en commande ne se réédite pas.")
    if devis_valable(devis):
        raise ErreurMetier(f"{devis.numero} est encore valable jusqu'au {devis.date_validite:%d/%m}.")
    if devis.statut == StatutDevis.ENVOYE:
        devis.statut = StatutDevis.EXPIRE
        devis.save(update_fields=["statut"])
    nouveau = creer_devis(
        par, devis.client, [(ligne.produit, ligne.quantite) for ligne in devis.lignes.select_related("produit")]
    )
    journaliser(
        par,
        Action.REEDITION_DEVIS,
        objet=devis.numero,
        detail=f"Réédité au prix courant : {nouveau.numero}, {fcfa(devis.total)} → {fcfa(nouveau.total)}",
    )
    return nouveau
