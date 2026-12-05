"""Services du catalogue : produits, prix par palier, matières premières (F-07, F-09, F-10).

Un produit n'est jamais supprimé : on le désactive (US-B1). L'unité de vente se fige dès qu'un
mouvement de stock existe (RG-02). Chaque changement est écrit au journal (F-05).
"""

from django.db import transaction

from apps.core.exceptions import ErreurMetier
from apps.core.models import Action
from apps.core.permissions import a_un_role
from apps.core.roles import ADMINISTRATEUR
from apps.core.services import journaliser
from apps.core.templatetags.typo import milliers

from .models import Fournisseur, MatierePremiere, PrixPalier, Produit

CHAMPS_PRODUIT = ("designation", "categorie", "dimensions", "unite", "qte_par_palette", "prix", "seuil_min")
LIBELLES = {
    "code": "code",
    "designation": "désignation",
    "categorie": "catégorie",
    "dimensions": "dimensions",
    "unite": "unité",
    "qte_par_palette": "par palette",
    "prix": "prix catalogue",
    "seuil_min": "seuil",
}


def _exiger_administrateur(par):
    if not a_un_role(par, ADMINISTRATEUR):
        raise ErreurMetier("Seul l'administrateur gère le catalogue et les prix (F-07, RG-22).")


def unite_verrouillee(produit):
    """L'unité ne change plus dès que des mouvements existent : sinon le stock serait faux (RG-02)."""
    return produit.pk is not None and produit.mouvements.exists()


def verifier_paliers(prix_catalogue, paliers):
    """Paliers cohérents (RG-21) : quantités distinctes au-delà de 1, prix sous le catalogue, dégressifs.

    ``paliers`` est une liste de couples (quantité minimale, prix). Renvoie la liste triée.
    """
    paliers = sorted(paliers)
    quantites = [q for q, _ in paliers]
    if len(set(quantites)) != len(quantites):
        raise ErreurMetier("Deux paliers ont la même quantité de départ.")
    precedent = prix_catalogue
    for quantite, prix in paliers:
        if quantite <= 1:
            raise ErreurMetier("Un palier commence au-delà de 1 : la première ligne reprend le prix catalogue.")
        if prix >= precedent:
            raise ErreurMetier(
                f"Le palier dès {milliers(quantite)} doit être moins cher que {milliers(precedent)} FCFA : "
                "un palier fait baisser le prix quand la quantité augmente."
            )
        precedent = prix
    return paliers


def _texte_paliers(paliers):
    return ", ".join(f"{milliers(p)} dès {milliers(q)}" for q, p in paliers) or "aucun"


@transaction.atomic
def enregistrer_produit(par, produit, donnees, paliers):
    """Crée ou modifie un produit et remplace ses paliers (F-07, F-09, RG-02, RG-21).

    ``donnees`` contient les champs de ``CHAMPS_PRODUIT`` (et ``code`` à la création).
    """
    _exiger_administrateur(par)
    creation = produit.pk is None
    if creation:
        code = donnees["code"].strip().upper()
        if Produit.objects.filter(code__iexact=code).exists():
            raise ErreurMetier(f"Le code {code} existe déjà.")
        produit.code = code
    elif donnees.get("unite", produit.unite) != produit.unite and unite_verrouillee(produit):
        raise ErreurMetier("L'unité ne peut plus changer : des mouvements de stock existent déjà (RG-02).")

    paliers = verifier_paliers(donnees["prix"], paliers)
    avant = {c: getattr(produit, c) for c in CHAMPS_PRODUIT} if not creation else {}
    anciens_paliers = list(produit.paliers.values_list("qte_min", "prix")) if not creation else []

    for champ in CHAMPS_PRODUIT:
        setattr(produit, champ, donnees[champ])
    produit.save()
    if paliers != anciens_paliers:
        produit.paliers.all().delete()
        PrixPalier.objects.bulk_create([PrixPalier(produit=produit, qte_min=q, prix=p) for q, p in paliers])

    if creation:
        detail = (
            f"Nouveau produit {produit.designation}, {milliers(produit.prix)} FCFA ; "
            f"paliers : {_texte_paliers(paliers)}"
        )
    else:
        changements = [
            f"{LIBELLES[c]} : {_valeur(avant[c])} → {_valeur(getattr(produit, c))}"
            for c in CHAMPS_PRODUIT
            if avant[c] != getattr(produit, c)
        ]
        if paliers != anciens_paliers:
            changements.append(f"paliers : {_texte_paliers(anciens_paliers)} → {_texte_paliers(paliers)}")
        detail = " ; ".join(changements)
    if detail:
        journaliser(par, Action.MODIFICATION_CATALOGUE, objet=produit.code, detail=detail)
    return produit


def _valeur(v):
    return milliers(v) if isinstance(v, int) else (v or "—")


@transaction.atomic
def changer_activite_produit(par, produit, actif):
    """Désactive (retire de la vente) ou réactive un produit, sans jamais le supprimer (US-B1)."""
    _exiger_administrateur(par)
    if produit.actif == actif:
        return produit
    produit.actif = actif
    produit.save(update_fields=["actif"])
    journaliser(
        par,
        Action.MODIFICATION_CATALOGUE,
        objet=produit.code,
        detail="Produit remis en vente" if actif else "Produit retiré de la vente (désactivé)",
    )
    return produit


@transaction.atomic
def enregistrer_matiere(par, matiere, designation, unite, seuil_min):
    """Crée ou modifie une matière première (F-10). Son stock bouge par les entrées (F-20)."""
    _exiger_administrateur(par)
    creation = matiere.pk is None
    avant = (matiere.designation, matiere.unite, matiere.seuil_min)
    matiere.designation, matiere.unite, matiere.seuil_min = designation.strip(), unite.strip(), seuil_min
    if MatierePremiere.objects.filter(designation__iexact=matiere.designation).exclude(pk=matiere.pk).exists():
        raise ErreurMetier(f"La matière « {matiere.designation} » existe déjà.")
    matiere.save()
    if creation:
        detail = f"Nouvelle matière, unité {matiere.unite}, seuil {matiere.seuil_min}"
    else:
        detail = " ; ".join(
            f"{libelle} : {a} → {b}"
            for libelle, a, b in zip(
                ("désignation", "unité", "seuil"), avant, (matiere.designation, matiere.unite, matiere.seuil_min)
            )
            if a != b
        )
    if detail:
        journaliser(par, Action.MODIFICATION_MATIERE, objet=matiere.designation, detail=detail)
    return matiere


@transaction.atomic
def enregistrer_fournisseur(par, fournisseur, nom, contact="", adresse="", matieres=()):
    """Crée ou modifie un fournisseur et les matières qu'il livre (F-12). Journalisé (F-05)."""
    _exiger_administrateur(par)
    creation = fournisseur.pk is None
    nom = " ".join(nom.split())
    if not nom:
        raise ErreurMetier("Le nom du fournisseur est obligatoire.")
    if Fournisseur.objects.filter(nom__iexact=nom).exclude(pk=fournisseur.pk).exists():
        raise ErreurMetier(f"Le fournisseur « {nom} » existe déjà.")
    avant = (
        (
            fournisseur.nom,
            fournisseur.contact,
            fournisseur.adresse,
            sorted(m.designation for m in fournisseur.matieres.all()),
        )
        if not creation
        else None
    )
    fournisseur.nom, fournisseur.contact, fournisseur.adresse = nom, contact.strip(), adresse.strip()
    fournisseur.save()
    fournisseur.matieres.set(matieres)
    apres = (fournisseur.nom, fournisseur.contact, fournisseur.adresse, sorted(m.designation for m in matieres))
    if creation:
        detail = "Nouveau fournisseur" + (f" ; matières : {', '.join(apres[3])}" if apres[3] else "")
    else:
        detail = " ; ".join(
            f"{libelle} : {', '.join(a) if isinstance(a, list) else a or '—'} → "
            f"{', '.join(b) if isinstance(b, list) else b or '—'}"
            for libelle, a, b in zip(("nom", "contact", "adresse", "matières"), avant, apres)
            if a != b
        )
    if detail:
        journaliser(par, Action.MODIFICATION_FOURNISSEUR, objet=fournisseur.nom, detail=detail)
    return fournisseur


@transaction.atomic
def mouvement_matiere(par, matiere, quantite, sens, motif=""):
    """Entrée (livraison d'un fournisseur) ou consommation (production) d'une matière première (F-20).

    Seul le magasinier saisit les mouvements (RG-09) ; le stock ne passe jamais sous zéro ;
    chaque mouvement est au journal (RG-07). Une alerte part sous le seuil (RG-19).
    """
    from decimal import Decimal

    from apps.core.roles import MAGASINIER

    if not a_un_role(par, MAGASINIER):
        raise ErreurMetier("Seul le magasinier enregistre les entrées et consommations de matières (RG-09).")
    quantite = Decimal(quantite)
    if quantite <= 0:
        raise ErreurMetier("La quantité doit être positive.")
    matiere = MatierePremiere.objects.select_for_update().get(pk=matiere.pk)
    if sens == "SORTIE" and quantite > matiere.stock:
        raise ErreurMetier(f"Il ne reste que {matiere.stock.normalize():f} {matiere.unite} de {matiere.designation}.")
    matiere.stock = matiere.stock + quantite if sens == "ENTREE" else matiere.stock - quantite
    matiere.save(update_fields=["stock"])
    libelle = "Entrée" if sens == "ENTREE" else "Consommation"
    journaliser(
        par,
        Action.MOUVEMENT_MATIERE,
        objet=matiere.designation,
        detail=f"{libelle} de {quantite.normalize():f} {matiere.unite}"
        + (f" : {motif.strip()}" if motif.strip() else "")
        + f" ; stock {matiere.stock.normalize():f}",
    )
    return matiere
