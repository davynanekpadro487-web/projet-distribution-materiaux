"""Tentatives de connexion limitées (NF-01, audit B1, Q65).

Chaque échec est compté deux fois, pendant 15 minutes : pour l'identifiant tapé et pour l'adresse d'où il
vient. Au-delà de 5 échecs sur un identifiant, ou de 20 depuis une adresse (un bureau entier peut partager
une même box), la connexion est refusée, même avec le bon mot de passe, jusqu'à ce que les échecs les plus
anciens sortent de la fenêtre.

Les compteurs vivent dans le cache de Django (aucune dépendance de plus). Ils suivent l'heure réelle, pas
l'horloge métier : en démonstration, « aujourd'hui » est figé, pas le temps qui passe entre deux essais.
"""

import time

from django.conf import settings
from django.core.cache import cache

ECHECS_PAR_IDENTIFIANT = 5
ECHECS_PAR_ADRESSE = 20
FENETRE_SECONDES = 15 * 60
MESSAGE = (
    "Trop de tentatives de connexion. Réessayez dans 15 minutes, "
    "ou demandez un mot de passe provisoire à l'administrateur."
)


def instant():
    return time.time()


def adresse(request):
    """Adresse du poste. Derrière notre proxy (réglage ``AYKAN_DERRIERE_PROXY``), la dernière de X-Forwarded-For.

    Sans proxy, l'en-tête est ignoré : n'importe quel client pourrait l'inventer pour échapper au compteur.
    """
    if request is None:
        return ""
    if getattr(settings, "AYKAN_DERRIERE_PROXY", False):
        chaine = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if chaine.strip():
            return chaine.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR", "")


def _cles(identifiant, adr):
    cles = []
    if identifiant:
        cles.append((f"aykan:connexion:identifiant:{identifiant.strip().lower()}", ECHECS_PAR_IDENTIFIANT))
    if adr:
        cles.append((f"aykan:connexion:adresse:{adr}", ECHECS_PAR_ADRESSE))
    return cles


def _recents(cle):
    limite = instant() - FENETRE_SECONDES
    return [t for t in cache.get(cle, []) if t > limite]


def bloquee(identifiant, request):
    """Vrai si l'identifiant ou l'adresse a dépassé son nombre d'échecs dans la fenêtre."""
    return any(len(_recents(cle)) >= maximum for cle, maximum in _cles(identifiant, adresse(request)))


def noter_echec(identifiant, request):
    for cle, maximum in _cles(identifiant, adresse(request)):
        echecs = _recents(cle)[-(maximum * 2) :] + [instant()]  # liste bornée : un robot ne la fait pas enfler
        cache.set(cle, echecs, FENETRE_SECONDES)


def effacer(identifiant):
    """Connexion réussie : l'identifiant repart de zéro. L'adresse garde ses échecs (autres identifiants)."""
    for cle, _ in _cles(identifiant, ""):
        cache.delete(cle)
