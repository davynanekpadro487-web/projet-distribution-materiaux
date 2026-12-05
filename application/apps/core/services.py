"""Services du socle : journal des actions (F-05) et numérotation sans doublon (RG-23)."""

from django.db import transaction

from .horloge import maintenant
from .models import Action, JournalAction, Sequence


def journaliser(utilisateur, action, objet="", detail=""):
    """Écrit une ligne du journal des actions sensibles (F-05).

    ``utilisateur`` peut être anonyme (connexion échouée) ; ``objet`` peut être une
    instance de modèle ou un texte.
    """
    if utilisateur is not None and not getattr(utilisateur, "is_authenticated", False):
        utilisateur = None
    if action not in Action.values:
        raise ValueError(f"Action de journal inconnue : {action}")
    return JournalAction.objects.create(
        utilisateur=utilisateur,
        action=action,
        objet=str(objet)[:200] if objet else "",
        date=maintenant(),
        detail=detail,
    )


@transaction.atomic
def prochain_numero(prefixe):
    """Attribue le numéro suivant d'une série, sous verrou de ligne (RG-23).

    Deux saisies simultanées ne reçoivent jamais le même numéro, et la suite n'a pas de trou.
    """
    Sequence.objects.get_or_create(prefixe=prefixe)
    sequence = Sequence.objects.select_for_update().get(prefixe=prefixe)
    sequence.dernier += 1
    sequence.save(update_fields=["dernier"])
    return f"{prefixe}-{sequence.dernier:04d}"


def fixer_sequence(prefixe, dernier):
    """Fixe le dernier numéro attribué d'une série (reprise du carnet papier, démonstration)."""
    Sequence.objects.update_or_create(prefixe=prefixe, defaults={"dernier": dernier})


@transaction.atomic
def modifier_parametres(par, formulaire):
    """Enregistre les paramètres et trace chaque valeur changée au journal."""
    from .models import Parametres

    avant = Parametres.objects.get(pk=1)
    parametres = formulaire.save()
    changements = [
        f"{formulaire.fields[nom].label} : {getattr(avant, nom)} → {getattr(parametres, nom)}"
        for nom in formulaire.changed_data
    ]
    if changements:
        journaliser(par, Action.MODIFICATION_PARAMETRES, objet="Paramètres", detail=" ; ".join(changements))
    return parametres
