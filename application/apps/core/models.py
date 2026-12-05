"""Modèles du socle : traçabilité (RG-07), journal des actions (F-05), paramètres, numérotation."""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .exceptions import ModificationInterdite


class QuerySetInalterable(models.QuerySet):
    """Interdit les suppressions et les mises à jour en masse (RG-07)."""

    def delete(self):
        raise ModificationInterdite(
            f"Suppression interdite : un enregistrement « {self.model._meta.verbose_name} » "
            "ne s'efface jamais. Enregistrez une correction justifiée (RG-07)."
        )

    delete.queryset_only = True

    def update(self, **kwargs):
        raise ModificationInterdite(f"Modification en masse interdite sur « {self.model._meta.verbose_name} » (RG-07).")


class ModeleInalterable(models.Model):
    """Base des enregistrements de traçabilité : jamais supprimés, figés après création (RG-07).

    ``champs_modifiables`` liste les seuls champs qu'un service peut encore changer
    (par exemple la confirmation d'un encaissement ou le statut d'une facture).
    """

    champs_modifiables: tuple[str, ...] = ()

    objects = QuerySetInalterable.as_manager()

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise ModificationInterdite(
            f"Suppression interdite : « {self} » ne s'efface jamais. " "Enregistrez une correction justifiée (RG-07)."
        )

    def save(self, *args, **kwargs):
        if not self._state.adding and self.pk is not None:
            self._verifier_champs_figes()
        super().save(*args, **kwargs)

    def _verifier_champs_figes(self):
        figes = [
            f.attname for f in self._meta.concrete_fields if not f.primary_key and f.name not in self.champs_modifiables
        ]
        if not figes:
            return
        en_base = type(self).objects.filter(pk=self.pk).values(*figes).first()
        if en_base is None:
            return
        changes = [nom for nom in figes if en_base[nom] != getattr(self, nom)]
        if changes:
            raise ModificationInterdite(
                f"Modification interdite de {', '.join(changes)} sur « {self} » : "
                "passez par une correction justifiée (RG-07)."
            )


class Action(models.TextChoices):
    CONNEXION = "CONNEXION", "Connexion"
    CONNEXION_ECHOUEE = "CONNEXION_ECHOUEE", "Connexion échouée"
    DECONNEXION = "DECONNEXION", "Déconnexion"
    ACCES_REFUSE = "ACCES_REFUSE", "Accès refusé"
    MOUVEMENT_STOCK = "MOUVEMENT_STOCK", "Mouvement de stock"
    VALIDATION = "VALIDATION", "Validation"
    ENCAISSEMENT = "ENCAISSEMENT", "Encaissement"
    CORRECTION = "CORRECTION", "Correction"
    DESACTIVATION_COMPTE = "DESACTIVATION_COMPTE", "Désactivation de compte"
    CREATION_COMPTE = "CREATION_COMPTE", "Création de compte"
    MODIFICATION_COMPTE = "MODIFICATION_COMPTE", "Modification de compte"
    REACTIVATION_COMPTE = "REACTIVATION_COMPTE", "Réactivation de compte"
    REINITIALISATION_MDP = "REINITIALISATION_MDP", "Mot de passe provisoire"
    CHANGEMENT_MDP = "CHANGEMENT_MDP", "Changement de mot de passe"
    INVITATION_CLIENT = "INVITATION_CLIENT", "Invitation client"
    INSCRIPTION_CLIENT = "INSCRIPTION_CLIENT", "Inscription client"
    VALIDATION_COMPTE_CLIENT = "VALIDATION_COMPTE_CLIENT", "Validation de compte client"
    MODIFICATION_CLIENT = "MODIFICATION_CLIENT", "Fiche client"
    MODIFICATION_CREDIT = "MODIFICATION_CREDIT", "Crédit client"
    MODIFICATION_CATALOGUE = "MODIFICATION_CATALOGUE", "Catalogue et prix"
    MODIFICATION_MATIERE = "MODIFICATION_MATIERE", "Matière première"
    MODIFICATION_FOURNISSEUR = "MODIFICATION_FOURNISSEUR", "Fournisseur"
    MODIFICATION_PARAMETRES = "MODIFICATION_PARAMETRES", "Paramètres"
    SAISIE_COMMANDE = "SAISIE_COMMANDE", "Saisie de commande"
    MODIFICATION_COMMANDE = "MODIFICATION_COMMANDE", "Modification de commande"
    REFUS_COMMANDE = "REFUS_COMMANDE", "Refus de commande"
    ANNULATION_COMMANDE = "ANNULATION_COMMANDE", "Annulation de commande"
    DEMANDE_ACCORD = "DEMANDE_ACCORD", "Demande d'accord de crédit"
    DECISION_ACCORD = "DECISION_ACCORD", "Décision de crédit"
    PRODUCTION = "PRODUCTION", "Production"
    CASSE = "CASSE", "Casse"
    SORTIE_STOCK = "SORTIE_STOCK", "Sortie de stock"
    INVENTAIRE = "INVENTAIRE", "Inventaire"
    PLANIFICATION = "PLANIFICATION", "Planification de livraison"
    LIVRAISON = "LIVRAISON", "Confirmation de livraison"
    FACTURE = "FACTURE", "Facture émise"
    CONFIRMATION_ENCAISSEMENT = "CONFIRMATION_ENCAISSEMENT", "Rapprochement"
    PAIEMENT = "PAIEMENT", "Paiement de facture"
    RELANCE = "RELANCE", "Relance"
    MISE_EN_CREANCE = "MISE_EN_CREANCE", "Mise en créance"
    CLOTURE_COMMANDE = "CLOTURE_COMMANDE", "Clôture de commande"
    COMMANDE_PORTAIL = "COMMANDE_PORTAIL", "Commande du portail"
    MODIFICATION_CAMION = "MODIFICATION_CAMION", "Camion"
    SAISIE_DEVIS = "SAISIE_DEVIS", "Devis établi"
    TRANSFORMATION_DEVIS = "TRANSFORMATION_DEVIS", "Devis transformé"
    REEDITION_DEVIS = "REEDITION_DEVIS", "Devis réédité"
    SAUVEGARDE = "SAUVEGARDE", "Sauvegarde"
    INCIDENT = "INCIDENT", "Incident de livraison"
    MOUVEMENT_MATIERE = "MOUVEMENT_MATIERE", "Matière première"
    DEMONSTRATION = "DEMONSTRATION", "Chargement de la démonstration"


class JournalAction(ModeleInalterable):
    """Une action sensible : qui, quoi, sur quel objet, quand (F-05). Écriture seule."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="actions_journal",
        verbose_name="utilisateur",
    )
    action = models.CharField("action", max_length=32, choices=Action.choices)
    objet = models.CharField("objet", max_length=200, blank=True)
    date = models.DateTimeField("date", db_index=True)
    detail = models.TextField("détail", blank=True)

    class Meta:
        verbose_name = "action du journal"
        verbose_name_plural = "journal des actions"
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["action", "date"])]

    def __str__(self):
        qui = self.utilisateur.username if self.utilisateur_id else "anonyme"
        return f"{self.get_action_display()} · {qui} · {self.date:%d/%m/%Y %H:%M}"


class Parametres(models.Model):
    """Réglages modifiables par l'administrateur : un seul enregistrement (pk = 1)."""

    validite_devis_jours = models.PositiveSmallIntegerField("validité d'un devis (jours)", default=15)
    seuil_ecart_inventaire = models.DecimalField(
        "seuil d'alerte d'écart d'inventaire (%)", max_digits=5, decimal_places=2, default=Decimal("1.00")
    )
    capacite_camion_palettes = models.PositiveSmallIntegerField("capacité d'un camion (palettes)", default=12)
    delai_paiement_jours_defaut = models.PositiveSmallIntegerField(
        "délai de paiement différé par défaut (jours)", default=30
    )
    seuil_retard_fort_jours = models.PositiveSmallIntegerField(
        "retard affiché en rouge à partir de (jours)", default=15
    )
    # Q23, choix de Davyna du 04/12/2026 : la durée du lien d'invitation se règle ici. Toujours limitée (NF-02).
    duree_invitation_jours = models.PositiveSmallIntegerField(
        "validité d'un lien d'invitation (jours)",
        default=7,
        validators=[MinValueValidator(1), MaxValueValidator(30)],
    )

    class Meta:
        verbose_name = "paramètres"
        verbose_name_plural = "paramètres"
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="parametres_enregistrement_unique")]

    def __str__(self):
        return "Paramètres d'AYKAN Gestion"

    @classmethod
    def courants(cls):
        """Renvoie l'enregistrement unique, créé avec les valeurs par défaut au besoin."""
        parametres, _ = cls.objects.get_or_create(pk=1)
        return parametres


class Sequence(models.Model):
    """Dernier numéro attribué pour une série (CMD, DEV, FAC), lu sous verrou (RG-23)."""

    prefixe = models.CharField("préfixe", max_length=8, unique=True)
    dernier = models.PositiveIntegerField("dernier numéro attribué", default=0)

    class Meta:
        verbose_name = "série de numérotation"
        verbose_name_plural = "séries de numérotation"

    def __str__(self):
        return f"{self.prefixe}-{self.dernier:04d}"


class SaisieHorsLigne(models.Model):
    """Trace de chaque saisie du terrain reçue par synchronisation : un renvoi ne crée jamais de doublon (NF-06).

    L'identifiant ``uuid_client`` est créé sur le téléphone au moment de la saisie.
    """

    uuid_client = models.UUIDField("identifiant de saisie", unique=True)
    nature = models.CharField("nature", max_length=40)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="saisies_hors_ligne", verbose_name="auteur"
    )
    saisie_le = models.DateTimeField("saisie le (téléphone)")
    recue_le = models.DateTimeField("reçue le (serveur)")
    resultat = models.CharField("résultat", max_length=200, blank=True)

    class Meta:
        verbose_name = "saisie hors ligne"
        verbose_name_plural = "saisies hors ligne"
        ordering = ["-recue_le"]

    def __str__(self):
        return f"{self.nature} {self.uuid_client}"
