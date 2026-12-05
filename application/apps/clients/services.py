"""Services clients : fiche, crédit, invitation et validation des comptes (F-04, F-08, RG-15, RG-18).

- Le commercial crée et tient à jour les fiches, envoie les liens d'invitation et valide les comptes.
- L'administrateur fixe le plafond, la remise, le délai et le paiement différé (RG-15, RG-22).
- Le lien d'invitation est signé, limité dans le temps (7 jours par défaut, réglé dans Paramètres, Q23) et
  utilisable une seule fois (NF-02).
"""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import signing
from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Action, Parametres
from apps.core.permissions import a_un_role
from apps.core.roles import ADMINISTRATEUR, CLIENT, COMMERCIAL
from apps.core.services import journaliser
from apps.core.templatetags.typo import fcfa

from .models import Client, Invitation, TypeClient

SEL_INVITATION = "aykan.clients.invitation"


def encours(client):
    """Encours d'un client = somme des restes dus de ses créances (RG-15, RG-17)."""
    from apps.payments.models import Creance

    total = Creance.objects.filter(client=client, montant_du__gt=0).aggregate(t=Coalesce(Sum("montant_du"), 0))["t"]
    return int(total)


def engage_non_facture(client, sauf=None):
    """Commandes différées validées, pas encore livrées : ni facture ni créance, mais déjà promises (RG-15).

    Sans elles, plusieurs commandes validées l'une après l'autre passeraient chacune sous le plafond
    (audit A1, Q59). ``sauf`` : la commande contrôlée, qui ne se compte pas deux fois.
    """
    from apps.orders.models import Commande, ModeReglement, StatutCommande

    commandes = Commande.objects.filter(
        client=client,
        mode_reglement=ModeReglement.DIFFERE,
        statut__in=(StatutCommande.VALIDEE, StatutCommande.EN_PREPARATION, StatutCommande.EN_LIVRAISON),
    )
    if sauf is not None and sauf.pk:
        commandes = commandes.exclude(pk=sauf.pk)
    return int(commandes.aggregate(t=Coalesce(Sum("total"), 0))["t"])


def encours_engage(client, sauf=None):
    """Encours comparé au plafond : créances + commandes différées validées non facturées (RG-15, Q59)."""
    return encours(client) + engage_non_facture(client, sauf)


def depasse_plafond(client, montant_commande, sauf=None):
    """Vrai si l'encours engagé augmenté de la commande dépasse le plafond du client (RG-15)."""
    return encours_engage(client, sauf) + montant_commande > client.plafond_credit


def _exiger(par, role, message):
    if not a_un_role(par, role):
        raise ErreurMetier(message)


# ---------------------------------------------------------------- fiche client (commercial)

CHAMPS_FICHE = ("nom_raison", "type", "contact", "adresse_livraison")
LIBELLES_FICHE = {"nom_raison": "nom", "type": "type", "contact": "contact", "adresse_livraison": "adresse"}


@transaction.atomic
def enregistrer_fiche(par, client, donnees):
    """Crée ou modifie la fiche d'un client (F-08). Le crédit reste du ressort de l'administrateur."""
    _exiger(par, COMMERCIAL, "Seul le commercial tient les fiches clients (F-08).")
    creation = client.pk is None
    avant = {c: getattr(client, c) for c in CHAMPS_FICHE}
    for champ in CHAMPS_FICHE:
        setattr(client, champ, donnees[champ].strip() if isinstance(donnees[champ], str) else donnees[champ])
    if creation:
        client.cree_le = maintenant()
        client.compte_valide = True  # saisi par le commercial lui-même : rien à valider (RG-18)
        client.delai_paiement_jours = Parametres.courants().delai_paiement_jours_defaut
    if client.type == TypeClient.PARTICULIER and client.paiement_differe_autorise:
        client.paiement_differe_autorise = False  # le différé est réservé aux sociétés (RG-15)
    client.save()
    if creation:
        detail = f"Nouveau client, {client.get_type_display().lower()}"
    else:
        detail = " ; ".join(
            f"{LIBELLES_FICHE[c]} : {avant[c] or '—'} → {getattr(client, c) or '—'}"
            for c in CHAMPS_FICHE
            if avant[c] != getattr(client, c)
        )
    if detail:
        journaliser(par, Action.MODIFICATION_CLIENT, objet=client.nom_raison, detail=detail)
    return client


@transaction.atomic
def modifier_profil(par, client, contact, adresse_livraison):
    """Le client corrige son contact et son adresse de livraison depuis le portail (F-34, NF-11). Journalisé.

    Nom, type de client et conditions de crédit restent du ressort du bureau (F-08, RG-15).
    """
    _exiger(par, CLIENT, "Seul le client modifie son profil depuis le portail (F-34).")
    if getattr(par, "client", None) != client:
        raise ErreurMetier("Vous ne pouvez modifier que votre propre profil.")
    contact, adresse = " ".join(contact.split()), " ".join(adresse_livraison.split())
    if not contact:
        raise ErreurMetier("Indiquez un contact : le chauffeur appelle avant chaque livraison.")
    if not adresse:
        raise ErreurMetier("Indiquez votre adresse de livraison.")
    if len(contact) > 200 or len(adresse) > 200:
        raise ErreurMetier("Contact et adresse : 200 caractères au plus.")
    avant = {"contact": client.contact, "adresse_livraison": client.adresse_livraison}
    client.contact, client.adresse_livraison = contact, adresse
    client.save(update_fields=["contact", "adresse_livraison"])
    detail = " ; ".join(
        f"{LIBELLES_FICHE[c]} : {avant[c] or '—'} → {getattr(client, c)}"
        for c in avant
        if avant[c] != getattr(client, c)
    )
    if detail:
        journaliser(par, Action.MODIFICATION_CLIENT, objet=client.nom_raison, detail=f"Par le client : {detail}")
    return client


# ---------------------------------------------------------------- crédit (administrateur)


@transaction.atomic
def modifier_credit(par, client, plafond, remise, delai, differe):
    """Plafond, remise, délai et paiement différé d'un client (RG-15, RG-21, RG-22, RG-23)."""
    _exiger(
        par, ADMINISTRATEUR, "Seul l'administrateur fixe un plafond ou autorise le paiement différé (RG-15, RG-22)."
    )
    if differe and client.type != TypeClient.SOCIETE:
        raise ErreurMetier("Le paiement différé est réservé aux sociétés (RG-15).")
    if not 0 <= remise <= 100:
        raise ErreurMetier("La remise est un pourcentage entre 0 et 100.")
    avant = (client.plafond_credit, client.remise, client.delai_paiement_jours, client.paiement_differe_autorise)
    client.plafond_credit, client.remise, client.delai_paiement_jours = plafond, remise, delai
    client.paiement_differe_autorise = differe
    client.save(update_fields=["plafond_credit", "remise", "delai_paiement_jours", "paiement_differe_autorise"])
    apres = (plafond, remise, delai, differe)
    textes = (
        ("plafond", fcfa),
        ("remise", lambda v: f"{Decimal(v).normalize():f} %"),
        ("délai", lambda v: f"{v} jours"),
        ("paiement différé", lambda v: "autorisé" if v else "non autorisé"),
    )
    changements = [f"{nom} : {f(a)} → {f(b)}" for (nom, f), a, b in zip(textes, avant, apres) if a != b]
    if changements:
        journaliser(par, Action.MODIFICATION_CREDIT, objet=client.nom_raison, detail=" ; ".join(changements))
    return client


# ---------------------------------------------------------------- invitation et inscription (F-04)


def jeton_signe(invitation):
    return signing.dumps(str(invitation.jeton), salt=SEL_INVITATION)


@transaction.atomic
def creer_invitation(par, destinataire=""):
    """Prépare un lien personnel d'inscription, à envoyer au client par WhatsApp ou SMS (F-04)."""
    _exiger(par, COMMERCIAL, "Seul le commercial envoie les liens d'invitation (F-04).")
    instant = maintenant()
    duree = timedelta(days=Parametres.courants().duree_invitation_jours)  # Q23
    invitation = Invitation.objects.create(
        destinataire=destinataire.strip(), cree_par=par, cree_le=instant, expire_le=instant + duree
    )
    journaliser(
        par,
        Action.INVITATION_CLIENT,
        objet=destinataire.strip() or "lien d'invitation",
        detail=f"Valable jusqu'au {invitation.expire_le:%d/%m à %H:%M}",
    )
    return invitation


def lire_invitation(jeton):
    """Retrouve l'invitation d'un lien signé, ou explique pourquoi le lien ne marche plus."""
    try:
        valeur = signing.loads(jeton, salt=SEL_INVITATION)
        invitation = Invitation.objects.select_related("cree_par").get(jeton=valeur)
    except (signing.BadSignature, Invitation.DoesNotExist, ValueError):
        raise ErreurMetier("Ce lien n'est pas valide. Demandez un nouveau lien à votre commercial.") from None
    if invitation.utilisee_le:
        raise ErreurMetier("Ce lien a déjà servi à créer un compte. Connectez-vous avec votre identifiant.")
    if maintenant() > invitation.expire_le:
        raise ErreurMetier("Ce lien a expiré. Demandez un nouveau lien à votre commercial.")
    return invitation


@transaction.atomic
def inscrire_client(invitation, donnees):
    """Crée le compte client depuis le lien : compte « en attente » jusqu'à validation (F-04, RG-18, NF-11).

    ``donnees`` : nom_raison, type, contact, telephone, adresse_livraison, identifiant, mot_de_passe,
    consentement (vrai obligatoire).
    """
    invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
    if invitation.utilisee_le:
        raise ErreurMetier("Ce lien a déjà servi à créer un compte.")
    if not donnees.get("consentement"):
        raise ErreurMetier("Votre accord sur l'utilisation de vos données est nécessaire pour créer le compte.")
    Utilisateur = get_user_model()
    identifiant = donnees["identifiant"].strip().lower()
    if Utilisateur.objects.filter(username__iexact=identifiant).exists():
        raise ErreurMetier(f"L'identifiant « {identifiant} » est déjà pris. Choisissez-en un autre.")

    instant = maintenant()
    prenom, _, nom = donnees["contact"].strip().partition(" ")
    utilisateur = Utilisateur(
        username=identifiant, first_name=prenom, last_name=nom, telephone=donnees.get("telephone", "").strip()
    )
    utilisateur.set_password(donnees["mot_de_passe"])
    utilisateur.save()
    utilisateur.groups.add(Group.objects.get_or_create(name=CLIENT)[0])

    contact = donnees["contact"].strip()
    if donnees.get("telephone"):
        contact = f"{contact}, {donnees['telephone'].strip()}"
    client = Client.objects.create(
        nom_raison=donnees["nom_raison"].strip(),
        type=donnees["type"],
        contact=contact,
        adresse_livraison=donnees["adresse_livraison"].strip(),
        compte_valide=False,
        paiement_differe_autorise=False,
        plafond_credit=0,
        delai_paiement_jours=Parametres.courants().delai_paiement_jours_defaut,
        utilisateur=utilisateur,
        cree_le=instant,
        consentement_le=instant,
    )
    invitation.utilisee_le, invitation.client = instant, client
    invitation.save(update_fields=["utilisee_le", "client"])
    journaliser(
        utilisateur,
        Action.INSCRIPTION_CLIENT,
        objet=client.nom_raison,
        detail=f"Compte créé depuis le lien de {invitation.cree_par.nom_affiche}, en attente de validation",
    )
    return client


@transaction.atomic
def valider_compte(par, client):
    """Le commercial valide le compte : le client peut commander (F-04, RG-18)."""
    _exiger(par, COMMERCIAL, "Seul le commercial valide un compte client (RG-18).")
    if client.compte_valide:
        raise ErreurMetier("Ce compte est déjà validé.")
    client.compte_valide = True
    client.save(update_fields=["compte_valide"])
    journaliser(par, Action.VALIDATION_COMPTE_CLIENT, objet=client.nom_raison, detail="Le client peut commander")
    return client
