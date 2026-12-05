"""Charge le jeu de démonstration : l'état du jeudi 5 novembre 2026 à 10:42.

Source unique : ``donnees/jeu-de-demonstration.md``. La commande efface d'abord toutes les
données métier (y compris les enregistrements de traçabilité, ce que l'application ne permet
jamais autrement), puis les recrée. Elle refuse de tourner hors démonstration
(``AYKAN_INSTANT_DEMO`` vide) sauf avec ``--forcer``.

Les choix faits là où le fichier laisse le contenu libre sont notés au journal des décisions du projet.
"""

import io
import random
import shutil
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from django.apps import apps as registre
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.catalog.models import Categorie, PrixPalier, Produit, Unite
from apps.clients.models import Client, Invitation, TypeClient
from apps.core.choix import CanalPaiement
from apps.core.models import Action, JournalAction, Parametres
from apps.core.roles import ADMINISTRATEUR, CHAUFFEUR, CLIENT, COMMERCIAL, GERANT, MAGASINIER
from apps.core.services import fixer_sequence, journaliser
from apps.deliveries.models import Camion, Chauffeur, LigneLivraison, Livraison, StatutLivraison
from apps.orders.models import (
    CanalCommande,
    Commande,
    Devis,
    LigneCommande,
    LigneDevis,
    ModeReglement,
    StatutCommande,
    StatutDevis,
)
from apps.orders.services import detail_prix
from apps.payments.models import CanalRelance, Creance, Encaissement, Facture, Relance, StatutFacture
from apps.stock.models import Casse, Inventaire, MouvementStock, TypeCasse, TypeMouvement

FUSEAU = ZoneInfo("Africa/Abidjan")

# Applications dont les tables sont vidées avant rechargement.
APPS_METIER = ("core", "catalog", "clients", "stock", "orders", "deliveries", "payments")

STOCK_PHYSIQUE_10H42 = {"BR-15": 5380, "BR-20": 6400, "BR-PL": 2300, "PV-AB": 820, "PV-HX": 260}

EQUIPE = [
    # identifiant, prénom, nom, rôle, actif, intitulé (maquette Comptes et rôles), dernière connexion
    ("s.aka", "Serge", "Aka", GERANT, True, "", "2026-11-05 10:40"),
    ("a.coulibaly", "Awa", "Coulibaly", ADMINISTRATEUR, True, "Administratrice", "2026-11-05 10:38"),
    ("m.kouassi", "Marie", "Kouassi", COMMERCIAL, True, "Commerciale", "2026-11-05 08:12"),
    ("p.nguessan", "Paul", "N'Guessan", MAGASINIER, True, "", "2026-11-05 06:20"),
    ("i.kone", "Koné", "Ibrahim", CHAUFFEUR, True, "", "2026-11-05 06:55"),
    ("m.traore", "Traoré", "Moussa", CHAUFFEUR, True, "", "2026-11-04 17:30"),
    ("y.kouame", "Kouamé", "Yao", CHAUFFEUR, False, "", "2026-09-29 17:10"),
]

CATALOGUE = [
    # code, désignation, catégorie, unité, par palette, prix, (palier dès, prix palier), seuil
    ("BR-15", "Brique creuse de 15", Categorie.BRIQUE, Unite.PIECE, 1250, 300, (5000, 275), 5000),
    ("BR-20", "Brique creuse de 20", Categorie.BRIQUE, Unite.PIECE, 1000, 400, (5000, 375), 5000),
    ("BR-PL", "Brique pleine", Categorie.BRIQUE, Unite.PIECE, 500, 450, (5000, 425), 2000),
    ("PV-AB", "Pavé autobloquant", Categorie.PAVE, Unite.M2, 12, 6500, (100, 6250), 300),
    ("PV-HX", "Pavé hexagonal", Categorie.PAVE, Unite.M2, 10, 7000, (100, 6750), 200),
]


RELANCES = {
    "FAC-0087": [
        ("2026-10-28 10:00", CanalRelance.WHATSAPP, "Sans réponse"),
        ("2026-11-02 11:00", CanalRelance.APPEL, "Paiement promis pour le samedi 7 novembre"),
    ],
    "FAC-0091": [("2026-10-30 10:00", CanalRelance.APPEL, "")],
}


def instant(texte):
    """« 2026-11-05 07:45 » → datetime conscient, fuseau Africa/Abidjan."""
    return datetime.strptime(texte, "%Y-%m-%d %H:%M").replace(tzinfo=FUSEAU)


def jour(texte):
    return date.fromisoformat(texte)


def signature_dessinee(nom):
    """PNG d'une signature tracée d'un trait, toujours la même pour un même nom (RG-12, Q57)."""
    from PIL import Image, ImageDraw

    hasard = random.Random(nom)
    largeur, hauteur = 360, 120
    image = Image.new("RGB", (largeur, hauteur), "white")
    trace = ImageDraw.Draw(image)
    points, x = [], 24
    while x < largeur - 24:
        points.append((x, hasard.randint(30, hauteur - 30)))
        x += hasard.randint(18, 34)
    trace.line(points, fill=(21, 39, 51), width=3, joint="curve")
    debut, fin = hasard.randint(40, 120), hasard.randint(200, 320)
    trace.line([(debut, hauteur - 26), (fin, hauteur - 30)], fill=(21, 39, 51), width=2)  # paraphe
    tampon = io.BytesIO()
    image.save(tampon, format="PNG", optimize=True)
    return tampon.getvalue()


class Command(BaseCommand):
    help = "Recharge le jeu de démonstration du jeudi 5 novembre 2026 à 10:42 (efface les données de démo)."

    def add_arguments(self, parser):
        parser.add_argument("--forcer", action="store_true", help="Autorise le chargement hors démonstration.")

    def handle(self, *args, **options):
        if not settings.AYKAN_INSTANT_DEMO and not options["forcer"]:
            raise CommandError(
                "AYKAN_INSTANT_DEMO est vide : ce n'est pas un environnement de démonstration. "
                "Relancez avec --forcer si vous êtes sûr de vouloir tout effacer."
            )
        self.mot_de_passe = getattr(settings, "DEMO_PASSWORD", "")
        if not self.mot_de_passe:
            raise CommandError("DEMO_PASSWORD est vide : renseignez-le dans .env.")

        with transaction.atomic():
            self.vider()
            self.charger()
        self.stdout.write(
            self.style.SUCCESS(
                f"Jeu de démonstration chargé : {Commande.objects.count()} commandes, "
                f"{MouvementStock.objects.count()} mouvements de stock, {get_user_model().objects.count()} comptes."
            )
        )

    # ------------------------------------------------------------------ effacement
    def vider(self):
        tables = [
            modele._meta.db_table
            for label in APPS_METIER
            for modele in registre.get_app_config(label).get_models(include_auto_created=True)
            if not modele._meta.proxy and modele._meta.managed
        ]
        tables += ["django_session"]
        with connection.cursor() as curseur:
            # Vérifie tout de suite les contraintes différées : TRUNCATE les refuse en attente.
            curseur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            curseur.execute(
                "TRUNCATE TABLE "
                + ", ".join(connection.ops.quote_name(t) for t in sorted(set(tables)))
                + " RESTART IDENTITY CASCADE"
            )
        get_user_model().objects.filter(is_superuser=False).delete()
        # Les preuves de livraison (signatures, photos) appartiennent aux livraisons effacées.
        preuves = Path(settings.MEDIA_ROOT) / "livraisons"
        if preuves.exists():
            shutil.rmtree(preuves)

    # ------------------------------------------------------------------ chargement
    def charger(self):
        Parametres.courants()
        self.comptes()
        self.catalogue()
        self.camions_et_chauffeurs()
        self.clients()
        self.commandes()
        self.devis()
        self.factures_et_creances()
        self.encaissements()
        self.stock()
        self.inventaire()
        fixer_sequence("CMD", 16)
        fixer_sequence("DEV", 9)
        fixer_sequence("FAC", 100)
        self.journal()

    def comptes(self):
        Utilisateur = get_user_model()
        self.u = {}
        for identifiant, prenom, nom, role, actif, intitule, connexion in EQUIPE:
            utilisateur = Utilisateur(
                username=identifiant,
                first_name=prenom,
                last_name=nom,
                is_active=actif,
                intitule=intitule,
                last_login=instant(connexion),
                desactive_le=None if actif else instant("2026-09-30 17:00"),
            )
            utilisateur.set_password(self.mot_de_passe)
            utilisateur.save()
            utilisateur.groups.add(Group.objects.get_or_create(name=role)[0])
            self.u[identifiant] = utilisateur

    def catalogue(self):
        self.p = {}
        for code, designation, categorie, unite, palette, prix, (dès, prix_palier), seuil in CATALOGUE:
            produit = Produit.objects.create(
                code=code,
                designation=designation,
                categorie=categorie,
                unite=unite,
                qte_par_palette=palette,
                prix=prix,
                seuil_min=seuil,
            )
            PrixPalier.objects.create(produit=produit, qte_min=dès, prix=prix_palier)
            self.p[code] = produit

    def camions_et_chauffeurs(self):
        self.camion = {
            "AB-1234-CI": Camion.objects.create(immatriculation="AB-1234-CI", capacite=12),
            "AB-5678-CI": Camion.objects.create(
                immatriculation="AB-5678-CI",
                capacite=12,
                disponible=False,
                indisponible_jusqu_au=instant("2026-11-05 17:00"),
                motif_indisponibilite="Vidange",
            ),
        }
        self.chauffeur = {
            "i.kone": Chauffeur.objects.create(
                nom="Koné Ibrahim", utilisateur=self.u["i.kone"], camion=self.camion["AB-1234-CI"]
            ),
            "m.traore": Chauffeur.objects.create(
                nom="Traoré Moussa", utilisateur=self.u["m.traore"], camion=self.camion["AB-5678-CI"]
            ),
            "y.kouame": Chauffeur.objects.create(nom="Kouamé Yao", utilisateur=self.u["y.kouame"]),
        }

    def clients(self):
        Utilisateur = get_user_model()
        lancement = instant("2026-09-01 08:00")
        donnees = [
            # clé, nom, type, contact, adresse, plafond, remise, différé, validé, créé le,
            # compte portail (identifiant, prénom, nom, dernière connexion)
            (
                "ebene",
                "Ébène Construction",
                TypeClient.SOCIETE,
                "M. Traoré, 07 08 12 34 56",
                "Chantier route de Bingerville, PK 12",
                2_000_000,
                0,
                True,
                True,
                instant("2026-03-02 09:00"),
                None,
            ),
            (
                "riviera",
                "Promotion Riviera Sud",
                TypeClient.SOCIETE,
                "M. Bamba, 07 01 22 33 44",
                "Chantier Les Flamboyants, Riviera 3",
                3_000_000,
                4,
                True,
                True,
                lancement,
                ("riviera.sud", "", "Bamba", None),
            ),
            (
                "kouadio",
                "Kouadio Bâtiment",
                TypeClient.SOCIETE,
                "Jean-Marc Kouadio · siège Cocody Riviera 2",
                "Chantier Angré Château, villa 14",
                1_500_000,
                0,
                True,
                True,
                lancement,
                ("kouadio.batiment", "Jean-Marc", "Kouadio", "2026-11-05 09:55"),
            ),
            (
                "lagune",
                "Groupe Lagune BTP",
                TypeClient.SOCIETE,
                "Yao Konan, chef de chantier, 07 58 44 21 09",
                "Chantier Riviera Faya, Cocody",
                1_500_000,
                0,
                True,
                True,
                lancement,
                ("lagune.btp", "", "", None),
            ),
            ("yao", "M. Yao Konan", TypeClient.PARTICULIER, "", "", 0, 0, False, True, lancement, None),
            (
                "koffi",
                "Mme Aya Koffi",
                TypeClient.PARTICULIER,
                "",
                "Yopougon Maroc",
                0,
                0,
                False,
                True,
                lancement,
                ("aya.koffi", "Aya", "Koffi", "2026-11-04 16:00"),
            ),
            (
                "palmiers",
                "SCI Les Palmiers",
                TypeClient.SOCIETE,
                "Aminata Sangaré",
                "Les Palmiers, Angré 8e tranche",
                0,
                0,
                False,
                False,
                instant("2026-11-05 09:31"),
                ("sci.palmiers", "Aminata", "Sangaré", "2026-11-05 09:31"),
            ),
        ]
        self.c = {}
        for cle, nom, type_, contact, adresse, plafond, remise, differe, valide, cree, compte in donnees:
            utilisateur = None
            if compte:
                identifiant, prenom, nom_famille, connexion = compte
                utilisateur = Utilisateur(
                    username=identifiant,
                    first_name=prenom,
                    last_name=nom_famille,
                    last_login=instant(connexion) if connexion else None,
                )
                utilisateur.set_password(self.mot_de_passe)
                utilisateur.save()
                utilisateur.groups.add(Group.objects.get_or_create(name=CLIENT)[0])
            self.c[cle] = Client.objects.create(
                nom_raison=nom,
                type=type_,
                contact=contact,
                adresse_livraison=adresse,
                plafond_credit=plafond,
                remise=remise,
                paiement_differe_autorise=differe,
                compte_valide=valide,
                cree_le=cree,
                utilisateur=utilisateur,
                consentement_le=cree if utilisateur else None,
            )
        # SCI Les Palmiers a créé son compte à 09:31 avec le lien envoyé par Marie Kouassi (F-04).
        Invitation.objects.create(
            destinataire="SCI Les Palmiers, Aminata Sangaré",
            cree_par=self.u["m.kouassi"],
            cree_le=instant("2026-11-04 17:00"),
            expire_le=instant("2026-11-11 17:00"),
            utilisee_le=instant("2026-11-05 09:31"),
            client=self.c["palmiers"],
        )

    def commandes(self):
        D, L = ModeReglement.DIFFERE, ModeReglement.A_LA_LIVRAISON
        S = StatutCommande
        E, W, OM = CanalPaiement.ESPECES, CanalPaiement.WAVE, CanalPaiement.ORANGE_MONEY
        B, P, WA, EM = CanalCommande.BUREAU, CanalCommande.PORTAIL, CanalCommande.WHATSAPP, CanalCommande.EMAIL
        donnees = [
            # numéro, reçue le, client, canal, lignes, règlement, moyen prévu, statut, remise forcée
            ("CMD-0001", "2026-09-03 10:15", "yao", B, [("BR-PL", 500)], L, E, S.CLOTUREE, None),
            ("CMD-0002", "2026-09-05 09:00", "ebene", WA, [("BR-20", 1500)], L, W, S.CLOTUREE, None),
            ("CMD-0003", "2026-09-07 09:00", "kouadio", B, [("BR-15", 2000)], L, OM, S.CLOTUREE, None),
            # Remise de 4 % appliquée : 4 000 BR-15 à 288 et 250 BR-20 à 384 = 1 248 000 FCFA (Q2, choix du 04/12).
            ("CMD-0004", "2026-09-09 09:00", "riviera", B, [("BR-15", 4000), ("BR-20", 250)], D, "", S.CLOTUREE, None),
            ("CMD-0005", "2026-09-15 09:00", "koffi", B, [("BR-PL", 300)], L, E, S.CLOTUREE, None),
            ("CMD-0006", "2026-09-17 09:00", "kouadio", P, [("BR-20", 2500)], D, "", S.CLOTUREE, None),
            ("CMD-0007", "2026-09-25 09:00", "lagune", EM, [("BR-20", 1000)], D, "", S.CLOTUREE, None),
            ("CMD-0008", "2026-10-16 09:00", "ebene", WA, [("BR-PL", 1000), ("BR-20", 500)], D, "", S.CLOTUREE, None),
            ("CMD-0009", "2026-10-30 09:00", "yao", B, [("BR-PL", 1000)], L, E, S.LIVREE, None),
            ("CMD-0010", "2026-10-31 14:12", "kouadio", P, [("BR-20", 800)], D, "", S.EN_PREPARATION, None),
            ("CMD-0011", "2026-11-02 09:00", "riviera", B, [("PV-HX", 40)], D, "", S.LIVREE, None),
            ("CMD-0012", "2026-11-03 11:30", "lagune", EM, [("BR-15", 2500)], L, W, S.EN_LIVRAISON, None),
            ("CMD-0013", "2026-11-04 16:05", "koffi", P, [("BR-PL", 450)], L, E, S.VALIDEE, None),
            ("CMD-0014", "2026-11-05 08:47", "ebene", WA, [("BR-20", 3000), ("PV-AB", 120)], D, "", S.EN_ATTENTE, None),
            ("CMD-0015", "2026-11-05 09:21", "yao", B, [("BR-20", 240)], L, "", S.EN_ATTENTE, None),
            ("CMD-0016", "2026-11-05 09:58", "kouadio", P, [("BR-20", 600), ("BR-PL", 400)], L, "", S.EN_ATTENTE, None),
        ]
        self.cmd = {}
        for numero, recue, cle_client, canal, lignes, reglement, moyen, statut, remise_forcee in donnees:
            client = self.c[cle_client]
            commande = Commande.objects.create(
                numero=numero,
                date=instant(recue),
                client=client,
                canal=canal,
                mode_reglement=reglement,
                canal_paiement_prevu=moyen,
                statut=statut,
                adresse_livraison=client.adresse_livraison,
            )
            remise = client.remise if remise_forcee is None else remise_forcee
            total = 0
            for code, quantite in lignes:
                prix = detail_prix(self.p[code], quantite, remise)
                LigneCommande.objects.create(
                    commande=commande,
                    produit=self.p[code],
                    quantite=quantite,
                    prix_unitaire=prix.prix_unitaire,
                    prix_palier=prix.prix_palier,
                    remise=prix.remise,
                    prix_applique=prix.prix_applique,
                )
                total += prix.montant(quantite)
            commande.total = total
            commande.save(update_fields=["total"])
            self.cmd[numero] = commande

        # Maquette Commande-CMD-0014 : saisie par Marie Kouassi, accord demandé à 08:52, souhaitée samedi 7 matin.
        cmd14 = self.cmd["CMD-0014"]
        cmd14.saisie_par, cmd14.accord_demande_le = self.u["m.kouassi"], instant("2026-11-05 08:52")
        cmd14.date_souhaitee, cmd14.precision_souhaitee = jour("2026-11-07"), "matin"
        cmd14.save(update_fields=["saisie_par", "accord_demande_le", "date_souhaitee", "precision_souhaitee"])
        for numero in ("CMD-0001", "CMD-0004", "CMD-0009", "CMD-0011", "CMD-0012", "CMD-0015"):
            self.cmd[numero].saisie_par = self.u["m.kouassi"]
            self.cmd[numero].save(update_fields=["saisie_par"])
        cmd13 = self.cmd["CMD-0013"]
        cmd13.validee_le, cmd13.validee_par = instant("2026-11-04 16:30"), self.u["m.kouassi"]
        cmd13.save(update_fields=["validee_le", "validee_par"])
        cmd10 = self.cmd["CMD-0010"]
        cmd10.validee_le, cmd10.validee_par = instant("2026-10-31 16:05"), self.u["m.kouassi"]
        cmd10.save(update_fields=["validee_le", "validee_par"])
        cmd16 = self.cmd["CMD-0016"]
        cmd16.date_souhaitee, cmd16.precision_souhaitee = jour("2026-11-10"), "matin"
        cmd16.save(update_fields=["date_souhaitee", "precision_souhaitee"])

        # Livraisons : numéro, date, chauffeur, camion, statut, chargée à, livrée à, réceptionnaire, heure prévue
        kone, kouame = "i.kone", "y.kouame"
        livraisons = [
            ("CMD-0001", "2026-09-05", kouame, "AB-5678-CI", "LIVREE", "07:30", "10:00", "M. Yao Konan", None),
            ("CMD-0002", "2026-09-08", kouame, "AB-5678-CI", "LIVREE", "07:30", "10:30", "M. Traoré", None),
            ("CMD-0003", "2026-09-10", kouame, "AB-5678-CI", "LIVREE", "07:30", "11:00", "Jean-Marc Kouadio", None),
            ("CMD-0004", "2026-09-12", kouame, "AB-5678-CI", "LIVREE", "07:30", "10:15", "M. Bamba", None),
            ("CMD-0005", "2026-09-17", kouame, "AB-5678-CI", "LIVREE", "07:30", "09:45", "Mme Aya Koffi", None),
            ("CMD-0006", "2026-09-20", kouame, "AB-5678-CI", "LIVREE", "07:30", "10:40", "Jean-Marc Kouadio", None),
            ("CMD-0007", "2026-09-28", kouame, "AB-5678-CI", "LIVREE", "07:30", "11:20", "Yao Konan", None),
            ("CMD-0008", "2026-10-19", kone, "AB-1234-CI", "LIVREE", "07:30", "10:05", "M. Traoré", None),
            ("CMD-0009", "2026-11-04", kone, "AB-1234-CI", "LIVREE", "07:30", "09:50", "M. Yao Konan", None),
            ("CMD-0011", "2026-11-05", kone, "AB-1234-CI", "LIVREE", "07:10", "08:40", "M. Bamba", None),
            ("CMD-0012", "2026-11-05", kone, "AB-1234-CI", "EN_COURS", "07:45", None, "", None),
            ("CMD-0013", "2026-11-05", kone, "AB-1234-CI", "PLANIFIEE", None, None, "", "13:30"),
            ("CMD-0010", "2026-11-06", kone, "AB-1234-CI", "PLANIFIEE", None, None, "", None),
        ]
        self.livraison = {}
        self.sorties = []
        for numero, le, chauffeur, camion, statut, charge, livre, receptionnaire, heure in livraisons:
            commande = self.cmd[numero]
            livraison = Livraison.objects.create(
                commande=commande,
                date=jour(le),
                chauffeur=self.chauffeur[chauffeur],
                camion=self.camion[camion],
                statut=StatutLivraison[statut],
                heure_prevue=time.fromisoformat(heure) if heure else None,
                chargee_le=instant(f"{le} {charge}") if charge else None,
                confirmee_le=instant(f"{le} {livre}") if livre else None,
                nom_receptionnaire=receptionnaire,
            )
            if livre:
                # Preuve de réception (RG-12, Q57) : une signature tracée pour chaque livraison déjà faite.
                livraison.signature.save(
                    f"{livraison.uuid_client}.png", ContentFile(signature_dessinee(receptionnaire)), save=True
                )
            for ligne in commande.lignes.all():
                LigneLivraison.objects.create(
                    livraison=livraison,
                    ligne_commande=ligne,
                    qte_chargee=ligne.quantite,
                    qte_livree=ligne.quantite if livre else None,
                )
                if charge:
                    self.sorties.append((ligne.produit.code, -ligne.quantite, f"{le} {charge}", commande))
            self.livraison[numero] = livraison

    def devis(self):
        donnees = [
            (
                "DEV-0007",
                "lagune",
                "2026-10-10",
                "2026-10-25",
                StatutDevis.EXPIRE,
                [("BR-15", 2500), ("BR-20", 1250)],
                None,
            ),
            (
                "DEV-0008",
                "riviera",
                "2026-10-28",
                "2026-11-12",
                StatutDevis.ENVOYE,
                [("BR-20", 5000), ("PV-AB", 150), ("BR-PL", 1000)],
                None,
            ),
            ("DEV-0009", "yao", "2026-11-05", "2026-11-20", StatutDevis.TRANSFORME, [("BR-20", 240)], "CMD-0015"),
        ]
        for numero, cle_client, emis, valable, statut, lignes, commande in donnees:
            client = self.c[cle_client]
            devis = Devis.objects.create(
                numero=numero,
                client=client,
                date=jour(emis),
                date_validite=jour(valable),
                statut=statut,
                commande=self.cmd[commande] if commande else None,
            )
            total = 0
            for code, quantite in lignes:
                prix = detail_prix(self.p[code], quantite, client.remise)
                LigneDevis.objects.create(
                    devis=devis,
                    produit=self.p[code],
                    quantite=quantite,
                    prix_unitaire=prix.prix_unitaire,
                    prix_palier=prix.prix_palier,
                    remise=prix.remise,
                    prix=prix.prix_applique,
                )
                total += prix.montant(quantite)
            devis.total = total
            devis.save(update_fields=["total"])

    def factures_et_creances(self):
        donnees = [
            # numéro, commande, client, émise, montant, statut, échéance, reste dû, suivi
            ("FAC-0068", None, "kouadio", "2026-07-10", 1_180_000, StatutFacture.PAYEE, "2026-08-09", 0, ""),
            ("FAC-0076", None, "kouadio", "2026-08-05", 640_000, StatutFacture.PAYEE, "2026-09-04", 0, ""),
            (
                "FAC-0087",
                "CMD-0004",
                "riviera",
                "2026-09-12",
                1_248_000,
                StatutFacture.IMPAYEE,
                "2026-10-12",
                1_248_000,
                "Relance WhatsApp le 28/10 ; paiement promis le samedi 7/11",
            ),
            (
                "FAC-0091",
                "CMD-0006",
                "kouadio",
                "2026-09-20",
                1_000_000,
                StatutFacture.PARTIELLE,
                "2026-10-20",
                750_000,
                "Relance par appel le 30/10",
            ),
            ("FAC-0094", "CMD-0007", "lagune", "2026-09-28", 400_000, StatutFacture.IMPAYEE, "2026-10-28", 400_000, ""),
            ("FAC-0098", "CMD-0008", "ebene", "2026-10-19", 650_000, StatutFacture.IMPAYEE, "2026-11-18", 650_000, ""),
            ("FAC-0099", "CMD-0009", "yao", "2026-11-04", 450_000, StatutFacture.PAYEE, None, 0, ""),
            (
                "FAC-0100",
                "CMD-0011",
                "riviera",
                "2026-11-05",
                268_800,
                StatutFacture.IMPAYEE,
                "2026-12-05",
                268_800,
                "",
            ),
        ]
        self.facture = {}
        for numero, commande, cle_client, emise, montant, statut, echeance, reste, suivi in donnees:
            facture = Facture.objects.create(
                numero=numero,
                commande=self.cmd[commande] if commande else None,
                client=self.c[cle_client],
                date=jour(emise),
                montant=montant,
                statut=statut,
                echeance=jour(echeance) if echeance else None,
            )
            if commande:
                assert self.cmd[commande].total == montant, f"{numero} : montant différent de {commande}"
            if reste:
                creance = Creance.objects.create(
                    facture=facture,
                    client=self.c[cle_client],
                    montant_du=reste,
                    echeance=facture.echeance,
                    note_suivi=suivi,
                )
                # Relances de la maquette Creances (F-46).
                for le, canal, note in RELANCES.get(numero, []):
                    Relance.objects.create(
                        creance=creance, date=instant(le), canal=canal, note=note, auteur=self.u["m.kouassi"]
                    )
            self.facture[numero] = facture

    def encaissements(self):
        mk = self.u["m.kouassi"]
        # À la livraison : commande, montant déclaré, canal, remis au bureau, confirmé le
        a_la_livraison = [
            ("CMD-0001", 225_000, CanalPaiement.ESPECES, 225_000, "2026-09-05 17:00"),
            ("CMD-0002", 600_000, CanalPaiement.WAVE, 600_000, "2026-09-08 17:00"),
            ("CMD-0003", 600_000, CanalPaiement.ORANGE_MONEY, 600_000, "2026-09-10 17:00"),
            ("CMD-0005", 135_000, CanalPaiement.ESPECES, 135_000, "2026-09-17 17:00"),
            # Écart de caisse : 450 000 déclarés, 400 000 remis (RG-16), non résolu.
            ("CMD-0009", 450_000, CanalPaiement.ESPECES, 400_000, "2026-11-04 17:30"),
        ]
        for numero, montant, canal, remis, confirme in a_la_livraison:
            livraison = self.livraison[numero]
            Encaissement.objects.create(
                montant=montant,
                canal=canal,
                date=livraison.confirmee_le,
                livraison=livraison,
                facture=getattr(self.cmd[numero], "facture", None),
                chauffeur=livraison.chauffeur,
                confirme=True,
                confirme_par=mk,
                confirme_le=instant(confirme),
                montant_remis=remis,
            )
        # Paiements de factures (canal non précisé dans le jeu de données).
        for numero, montant, le in [
            ("FAC-0068", 1_180_000, "2026-07-24 10:00"),
            ("FAC-0076", 640_000, "2026-08-27 10:00"),
            ("FAC-0091", 250_000, "2026-10-22 10:00"),
        ]:
            Encaissement.objects.create(
                montant=montant,
                date=instant(le),
                facture=self.facture[numero],
                confirme=True,
                confirme_par=mk,
                confirme_le=instant(le),
                montant_remis=montant,
            )

    def stock(self):
        magasinier = self.u["p.nguessan"]
        mouvements = [
            (code, qte, le, cmd, TypeMouvement.SORTIE, "Sortie au chargement") for code, qte, le, cmd in self.sorties
        ]
        mouvements += [
            ("BR-15", 1170, "2026-11-05 06:30", None, TypeMouvement.PRODUCTION, "1 200 produites, 30 cassées"),
            ("PV-AB", 150, "2026-11-03 14:00", None, TypeMouvement.PRODUCTION, "Production"),
        ]
        casses = [
            # code, type, quantité, date, motif, avec sortie de stock (RG-06)
            # Motifs et heures de la maquette Production-casse.
            ("BR-15", TypeCasse.STOCKAGE, 60, "2026-11-02 16:40", "Palette renversée par le chariot", True),
            ("BR-15", TypeCasse.PRODUCTION, 30, "2026-11-05 06:30", "Démoulage", False),
            ("BR-PL", TypeCasse.PRODUCTION, 55, "2026-11-03 09:05", "Séchage trop rapide", False),
            ("BR-20", TypeCasse.CHARGEMENT, 30, "2026-11-04 15:20", "Palette mal sanglée", True),
        ]
        net = {code: 0 for code in STOCK_PHYSIQUE_10H42}
        for code, qte, *_ in mouvements:
            net[code] += qte
        for code, _type, qte, _le, _motif, sortie in casses:
            if sortie:
                net[code] -= qte

        for code, cible in STOCK_PHYSIQUE_10H42.items():
            reprise = cible - net[code]
            if reprise <= 0:
                raise CommandError(f"Stock de reprise négatif pour {code} : vérifiez le jeu de données.")
            MouvementStock.objects.create(
                produit=self.p[code],
                type=TypeMouvement.AJUSTEMENT,
                quantite=reprise,
                date=instant("2026-09-01 07:00"),
                auteur=magasinier,
                motif="Stock de reprise au lancement de l'application (inventaire d'ouverture)",
            )
        for code, qte, le, commande, type_, motif in mouvements:
            MouvementStock.objects.create(
                produit=self.p[code],
                type=type_,
                quantite=qte,
                date=instant(le),
                auteur=magasinier,
                commande=commande,
                motif=f"{motif} {commande.numero}" if commande else motif,
            )
        for code, type_, qte, le, motif, sortie in casses:
            mouvement = None
            if sortie:
                mouvement = MouvementStock.objects.create(
                    produit=self.p[code],
                    type=TypeMouvement.SORTIE,
                    quantite=-qte,
                    date=instant(le),
                    auteur=magasinier,
                    motif=f"Casse {TypeCasse(type_).label.lower()} : {motif}",
                )
            Casse.objects.create(
                produit=self.p[code],
                type=type_,
                quantite=qte,
                date=instant(le),
                motif=motif,
                auteur=magasinier,
                mouvement=mouvement,
            )

    def inventaire(self):
        compte_le, valide_le = instant("2026-11-05 08:15"), instant("2026-11-05 08:20")
        for code, theorique, compte, justification, commentaire, valide in [
            ("BR-15", 5380, 5380, "", "", True),
            ("BR-20", 6400, 6400, "", "", True),
            # Maquette Inventaire : comptage saisi, pas encore validé.
            ("BR-PL", 2300, 2260, "Casse non déclarée", "Palette abîmée au fond de l'aire B", False),
        ]:
            Inventaire.objects.create(
                produit=self.p[code],
                date=compte_le,
                qte_theorique=theorique,
                qte_comptee=compte,
                ecart=compte - theorique,
                justification=justification,
                commentaire=commentaire,
                utilisateur=self.u["p.nguessan"],
                valide=valide,
                valide_le=valide_le if valide else None,
            )

    def journal(self):
        admin = self.u["a.coulibaly"]
        for code, designation, _c, _u, _p, prix, (dès, prix_palier), _s in CATALOGUE:
            paliers = "" if code == "PV-AB" else f" ; paliers : {prix_palier:,} dès {dès:,}"
            JournalAction.objects.create(
                utilisateur=admin,
                action=Action.MODIFICATION_CATALOGUE,
                objet=code,
                date=instant("2026-09-01 08:00"),
                detail=f"Nouveau produit {designation}, prix catalogue {prix:,} FCFA{paliers}".replace(",", " "),
            )
        JournalAction.objects.create(
            utilisateur=admin,
            action=Action.MODIFICATION_CATALOGUE,
            objet="PV-AB",
            date=instant("2026-10-15 11:20"),
            detail="paliers : aucun → 6 250 dès 100",
        )
        # Maquette Devis-DEV-0008 et jeu de données : devis établis, DEV-0009 transformé en CMD-0015.
        for numero, le, detail in [
            (
                "DEV-0007",
                "2026-10-10 09:40",
                "Groupe Lagune BTP : 2 500 BR-15, 1 250 BR-20, 1 250 000 FCFA, valable jusqu'au 25/10",
            ),
            (
                "DEV-0008",
                "2026-10-28 10:15",
                "Promotion Riviera Sud : 5 000 BR-20, 150 PV-AB, 1 000 BR-PL, 3 132 000 FCFA, "
                "valable jusqu'au 12/11, remise client de 4 % appliquée",
            ),
            ("DEV-0009", "2026-11-05 09:15", "M. Yao Konan : 240 BR-20, 96 000 FCFA, valable jusqu'au 20/11"),
        ]:
            JournalAction.objects.create(
                utilisateur=self.u["m.kouassi"],
                action=Action.SAISIE_DEVIS,
                objet=numero,
                date=instant(le),
                detail=detail,
            )
        JournalAction.objects.create(
            utilisateur=self.u["m.kouassi"],
            action=Action.TRANSFORMATION_DEVIS,
            objet="DEV-0009",
            date=instant("2026-11-05 09:21"),
            detail="Transformé en CMD-0015",
        )
        # Maquette Commande-CMD-0014 : saisie à 08:52, plafond dépassé, accord demandé au gérant.
        JournalAction.objects.create(
            utilisateur=self.u["m.kouassi"],
            action=Action.SAISIE_COMMANDE,
            objet="CMD-0014",
            date=instant("2026-11-05 08:52"),
            detail="Ébène Construction, WhatsApp : 3 000 BR-20, 120 PV-AB, 1 950 000 FCFA",
        )
        JournalAction.objects.create(
            utilisateur=self.u["m.kouassi"],
            action=Action.DEMANDE_ACCORD,
            objet="CMD-0014",
            date=instant("2026-11-05 08:52"),
            detail="Encours porté à 2 600 000 FCFA, plafond 2 000 000 FCFA",
        )
        JournalAction.objects.create(
            utilisateur=self.u["m.kouassi"],
            action=Action.INVITATION_CLIENT,
            objet="SCI Les Palmiers, Aminata Sangaré",
            date=instant("2026-11-04 17:00"),
            detail="Valable jusqu'au 11/11 à 17:00",
        )
        JournalAction.objects.create(
            utilisateur=self.c["palmiers"].utilisateur,
            action=Action.INSCRIPTION_CLIENT,
            objet="SCI Les Palmiers",
            date=instant("2026-11-05 09:31"),
            detail="Compte créé depuis le lien de Marie Kouassi, en attente de validation",
        )
        JournalAction.objects.create(
            utilisateur=self.u["a.coulibaly"],
            action=Action.DESACTIVATION_COMPTE,
            objet="y.kouame",
            date=instant("2026-09-30 17:00"),
            detail="Compte de Kouamé Yao désactivé, historique conservé",
        )
        JournalAction.objects.create(
            utilisateur=self.u["m.kouassi"],
            action=Action.VALIDATION,
            objet="CMD-0010",
            date=instant("2026-10-31 16:05"),
            detail="Commande validée, 800 BR-20 réservées",
        )
        journaliser(
            None,
            Action.DEMONSTRATION,
            objet="seed_demo",
            detail="Jeu de démonstration du jeudi 5 novembre 2026 à 10:42",
        )
