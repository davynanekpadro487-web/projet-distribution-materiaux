"""Connexions, déconnexions et échecs de connexion écrits au journal des actions (F-05)."""

from django.contrib.auth.models import update_last_login
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from apps.core.horloge import maintenant
from apps.core.models import Action
from apps.core.services import journaliser

from . import verrou

DETAIL_BLOQUEE = "Connexion bloquée : trop d'échecs en 15 minutes"

# La dernière connexion suit l'horloge métier (démonstration du 5 novembre), pas l'horloge système.
user_logged_in.disconnect(update_last_login, dispatch_uid="update_last_login")


@receiver(user_logged_in, dispatch_uid="aykan_derniere_connexion")
def noter_derniere_connexion(sender, request, user, **kwargs):
    user.last_login = maintenant()
    user.save(update_fields=["last_login"])


@receiver(user_logged_in)
def journaliser_connexion(sender, request, user, **kwargs):
    journaliser(user, Action.CONNEXION, objet=user.username, detail=f"Rôle : {user.role or 'aucun'}")
    verrou.effacer(user.username)


@receiver(user_logged_out)
def journaliser_deconnexion(sender, request, user, **kwargs):
    if user is not None:
        journaliser(user, Action.DECONNEXION, objet=user.username)


@receiver(user_login_failed)
def journaliser_echec(sender, credentials, request=None, **kwargs):
    """Échec journalisé et compté (audit B1). Un essai déjà bloqué ne prolonge pas le verrou."""
    identifiant = (credentials or {}).get("username", "")
    if verrou.bloquee(identifiant, request):
        journaliser(None, Action.CONNEXION_ECHOUEE, objet=identifiant, detail=DETAIL_BLOQUEE)
        return
    verrou.noter_echec(identifiant, request)
    journaliser(None, Action.CONNEXION_ECHOUEE, objet=identifiant, detail="Identifiant ou mot de passe incorrect")
