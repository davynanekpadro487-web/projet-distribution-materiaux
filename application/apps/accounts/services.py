"""Services des comptes : création, rôle, désactivation, mot de passe provisoire (F-02, F-03, F-06).

Un compte n'est jamais supprimé : il est désactivé, et son historique reste (RG-07, NF-09).
Chaque action est écrite au journal (F-05).
"""

import secrets
import unicodedata

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction

from apps.core.exceptions import ErreurMetier
from apps.core.horloge import maintenant
from apps.core.models import Action
from apps.core.permissions import a_un_role
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, ROLES_INTERNES
from apps.core.services import journaliser

# Sans 0/O, 1/l/I : un mot de passe provisoire se dicte ou se recopie sans hésiter.
_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generer_mot_de_passe_provisoire():
    """Trois groupes de quatre caractères : « Kx7m-p2Rq-9tWb »."""
    return "-".join("".join(secrets.choice(_ALPHABET) for _ in range(4)) for _ in range(3))


def proposer_identifiant(nom_complet):
    """« Adjoua Kra » → « a.kra » : initiale du prénom, point, nom, sans accent (F-01)."""
    sans_accent = unicodedata.normalize("NFKD", nom_complet).encode("ascii", "ignore").decode()
    mots = [m for m in "".join(c if c.isalnum() or c.isspace() else " " for c in sans_accent).lower().split() if m]
    if not mots:
        return ""
    if len(mots) == 1:
        return mots[0]
    return f"{mots[0][0]}.{''.join(mots[1:])}"


def separer_nom(nom_complet):
    """« Adjoua Kra » → (« Adjoua », « Kra ») ; l'ordre saisi est conservé à l'affichage."""
    parties = nom_complet.strip().split(maxsplit=1)
    return (parties[0], parties[1]) if len(parties) == 2 else (nom_complet.strip(), "")


def _exiger_administrateur(par):
    if not a_un_role(par, ADMINISTRATEUR):
        raise ErreurMetier("Seul l'administrateur gère les comptes de l'équipe (F-02, RG-22).")


def _attribuer_role(utilisateur, role):
    utilisateur.groups.set([Group.objects.get_or_create(name=role)[0]])
    utilisateur.__dict__.pop("_role_cache", None)
    if role == CHAUFFEUR:
        from apps.deliveries.models import Chauffeur

        chauffeur, cree = Chauffeur.objects.get_or_create(
            utilisateur=utilisateur, defaults={"nom": utilisateur.nom_affiche, "contact": utilisateur.telephone}
        )
        if not cree and chauffeur.nom != utilisateur.nom_affiche:
            chauffeur.nom = utilisateur.nom_affiche
            chauffeur.save(update_fields=["nom"])


def _identifiant_libre(identifiant, sauf=None):
    qs = get_user_model().objects.filter(username__iexact=identifiant)
    if sauf is not None:
        qs = qs.exclude(pk=sauf.pk)
    if qs.exists():
        raise ErreurMetier(f"L'identifiant « {identifiant} » est déjà pris. Ajoutez une lettre ou un chiffre.")


@transaction.atomic
def creer_compte_interne(par, nom_complet, identifiant, role, telephone="", intitule=""):
    """Crée un membre de l'équipe avec un mot de passe provisoire à changer (F-02, F-03).

    Renvoie ``(utilisateur, mot_de_passe_provisoire)`` : le mot de passe n'est montré qu'une fois.
    """
    _exiger_administrateur(par)
    if role not in ROLES_INTERNES:
        raise ErreurMetier("Choisissez un rôle de l'équipe.")
    identifiant = identifiant.strip().lower()
    _identifiant_libre(identifiant)
    prenom, nom = separer_nom(nom_complet)
    mot_de_passe = generer_mot_de_passe_provisoire()
    utilisateur = get_user_model()(
        username=identifiant,
        first_name=prenom,
        last_name=nom,
        telephone=telephone.strip(),
        intitule=intitule.strip(),
        doit_changer_mdp=True,
    )
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    _attribuer_role(utilisateur, role)
    journaliser(par, Action.CREATION_COMPTE, objet=identifiant, detail=f"{utilisateur.nom_affiche}, rôle {role}")
    return utilisateur, mot_de_passe


def _administrateurs_actifs():
    return get_user_model().objects.filter(groups__name=ADMINISTRATEUR, is_active=True)


@transaction.atomic
def modifier_compte(par, utilisateur, nom_complet, identifiant, role, telephone="", intitule=""):
    """Modifie un membre de l'équipe et son rôle (F-02, F-03). Un seul rôle par compte."""
    _exiger_administrateur(par)
    if role not in ROLES_INTERNES:
        raise ErreurMetier("Choisissez un rôle de l'équipe.")
    ancien_role = utilisateur.role
    if utilisateur.pk == par.pk and role != ancien_role:
        raise ErreurMetier("Vous ne pouvez pas changer votre propre rôle : demandez-le à un autre administrateur.")
    if ancien_role == ADMINISTRATEUR and role != ADMINISTRATEUR and utilisateur.is_active:
        if _administrateurs_actifs().exclude(pk=utilisateur.pk).count() == 0:
            raise ErreurMetier("Il doit rester au moins un administrateur actif.")
    identifiant = identifiant.strip().lower()
    _identifiant_libre(identifiant, sauf=utilisateur)

    avant = (utilisateur.nom_affiche, utilisateur.username, ancien_role, utilisateur.telephone, utilisateur.intitule)
    utilisateur.first_name, utilisateur.last_name = separer_nom(nom_complet)
    utilisateur.username = identifiant
    utilisateur.telephone = telephone.strip()
    utilisateur.intitule = intitule.strip()
    utilisateur.save()
    if role != ancien_role:
        _attribuer_role(utilisateur, role)
    apres = (utilisateur.nom_affiche, utilisateur.username, role, utilisateur.telephone, utilisateur.intitule)
    libelles = ("nom", "identifiant", "rôle", "téléphone", "intitulé")
    changements = [f"{libelle} : {a or '—'} → {b or '—'}" for libelle, a, b in zip(libelles, avant, apres) if a != b]
    if changements:
        journaliser(par, Action.MODIFICATION_COMPTE, objet=identifiant, detail=" ; ".join(changements))
    return utilisateur


@transaction.atomic
def desactiver_compte(par, utilisateur):
    """Désactive un compte : il ne peut plus se connecter, son historique reste (F-02, RG-07)."""
    _exiger_gestion(par, utilisateur)
    if utilisateur.pk == par.pk:
        raise ErreurMetier("Vous ne pouvez pas désactiver votre propre compte.")
    if not utilisateur.is_active:
        raise ErreurMetier("Ce compte est déjà désactivé.")
    if utilisateur.role == ADMINISTRATEUR and _administrateurs_actifs().exclude(pk=utilisateur.pk).count() == 0:
        raise ErreurMetier("Il doit rester au moins un administrateur actif.")
    utilisateur.is_active = False
    utilisateur.desactive_le = maintenant()
    utilisateur.save(update_fields=["is_active", "desactive_le"])
    journaliser(
        par,
        Action.DESACTIVATION_COMPTE,
        objet=utilisateur.username,
        detail=f"{utilisateur.nom_affiche}, historique conservé",
    )
    return utilisateur


@transaction.atomic
def reactiver_compte(par, utilisateur):
    _exiger_gestion(par, utilisateur)
    if utilisateur.is_active:
        raise ErreurMetier("Ce compte est déjà actif.")
    utilisateur.is_active = True
    utilisateur.desactive_le = None
    utilisateur.save(update_fields=["is_active", "desactive_le"])
    journaliser(par, Action.REACTIVATION_COMPTE, objet=utilisateur.username, detail=utilisateur.nom_affiche)
    return utilisateur


def _exiger_gestion(par, utilisateur):
    """Seul l'administrateur désactive ou réactive un compte, de l'équipe comme du portail."""
    if a_un_role(par, ADMINISTRATEUR):
        return
    raise ErreurMetier("Seul l'administrateur gère les comptes (F-02, RG-22).")


@transaction.atomic
def reinitialiser_mot_de_passe(par, utilisateur):
    """Donne un mot de passe provisoire, à changer à la prochaine connexion (F-06).

    L'administrateur le fait pour tout compte ; le commercial pour un compte client du portail.
    Renvoie le mot de passe provisoire, montré une seule fois.
    """
    est_client = utilisateur.groups.filter(name=CLIENT).exists()
    if not (a_un_role(par, ADMINISTRATEUR) or (est_client and a_un_role(par, COMMERCIAL))):
        raise ErreurMetier("Votre rôle ne permet pas de réinitialiser ce mot de passe (RG-22).")
    if utilisateur.pk == par.pk:
        raise ErreurMetier("Pour votre propre compte, utilisez « Changer mon mot de passe ».")
    mot_de_passe = generer_mot_de_passe_provisoire()
    utilisateur.set_password(mot_de_passe)
    utilisateur.doit_changer_mdp = True
    utilisateur.save(update_fields=["password", "doit_changer_mdp"])
    journaliser(
        par, Action.REINITIALISATION_MDP, objet=utilisateur.username, detail="À changer à la prochaine connexion"
    )
    return mot_de_passe


@transaction.atomic
def changer_mot_de_passe(utilisateur, nouveau):
    """L'utilisateur choisit son mot de passe ; le provisoire n'est plus exigé (F-06)."""
    utilisateur.set_password(nouveau)
    utilisateur.doit_changer_mdp = False
    utilisateur.save(update_fields=["password", "doit_changer_mdp"])
    journaliser(utilisateur, Action.CHANGEMENT_MDP, objet=utilisateur.username)
