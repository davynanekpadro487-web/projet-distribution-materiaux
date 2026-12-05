"""Génère docs/TRACABILITE.md : chaque besoin et chaque règle du cahier des charges, son écran et ses tests.

Un test est rattaché à une référence quand son nom, sa docstring ou la docstring de son fichier la cite
(``test_rg15_…``, « (F-23, RG-04) », « F-14 à F-19 »). Relancer après chaque lot :
    python manage.py tracabilite
"""

import ast
import re
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

# Le soulignement compte comme une lettre pour \b : « test_rg15_ » demande des lookarounds.
REFERENCE = re.compile(r"(?<![a-z0-9])(rg|nf|f)[-_]?(\d{2})(?![0-9])", re.IGNORECASE)
INTERVALLE = re.compile(r"\b(RG|NF|F)-(\d{2}) à (?:\1-)?(\d{2})\b")

# Où voir chaque besoin dans l'application (écran du menu ou document), et son état s'il n'est pas complet.
ECRANS = {
    "F-01": "Connexion",
    "F-02": "Comptes et rôles",
    "F-03": "Comptes et rôles",
    "F-04": "Clients > Inviter, fiche client",
    "F-05": "Journal des actions",
    "F-06": "Mot de passe provisoire (comptes, fiche client)",
    "F-07": "Catalogue et prix",
    "F-08": "Clients, Clients et crédit",
    "F-09": "Catalogue et prix, Clients et crédit",
    "F-10": "Catalogue et prix > Matières premières",
    "F-11": "Camions",
    "F-12": "Catalogue et prix > Fournisseurs",
    "F-13": "Recherche de l'en-tête, filtres des listes",
    "F-14": "Production et casse",
    "F-15": "Production et casse",
    "F-16": "Sorties, Sorties > Remettre (retrait au dépôt)",
    "F-17": "Stock",
    "F-18": "Inventaire tournant (mobile)",
    "F-19": "Stock > historique d'un produit",
    "F-20": "Production et casse > Matières premières",
    "F-21": "Portail > Ma commande, Commandes",
    "F-22": "Commandes > Nouvelle commande",
    "F-23": "Commande > Valider ou Refuser",
    "F-24": "Commandes, étapes de la commande",
    "F-25": "Commande > Annuler",
    "F-26": "Devis",
    "F-27": "Saisie de commande et de devis (détail du prix)",
    "F-28": "PDF : bon de commande, facture, devis",
    "F-29": "Portail > Catalogue",
    "F-30": "Portail > Ma commande",
    "F-31": "Portail > Ma commande",
    "F-32": "Portail > Suivi",
    "F-33": "Portail > Factures",
    "F-34": "Portail > Mon compte (contact et adresse ; une seule adresse)",
    "F-35": "Hors périmètre (Won't)",
    "F-36": "Livraisons (planification, en plusieurs tours)",
    "F-37": "Tournée du jour (mobile)",
    "F-38": "Tournée > Confirmer la livraison",
    "F-39": "Confirmer la livraison > écart « Refusé par le client »",
    "F-40": "Tournée > Signaler un incident",
    "F-41": "PDF : bon de livraison",
    "F-42": "Confirmer la livraison, Encaissements (chauffeur)",
    "F-43": "Encaissements (rapprochement)",
    "F-44": "Créances > Enregistrer un paiement, Commande > Paiement au bureau",
    "F-45": "Créances",
    "F-46": "Créances > liste de relance, export CSV",
    "F-47": "Tableau de bord",
    "F-48": "Tableau de bord > À traiter",
    "F-49": "Rapports (PDF, CSV)",
    "F-50": "Rapports > produits, clients, évolution sur 6 mois",
}
NON_FONCTIONNELS = {
    "NF-01": "Mots de passe hachés, CSRF, session expirée après 30 minutes, HTTPS et en-têtes en production, "
    "rôle vérifié à chaque vue",
    "NF-02": "noindex (balise et en-tête X-Robots-Tag), robots.txt bloquant, portail sur lien d'invitation signé",
    "NF-03": "Écrans en français, peu de champs, libellés concrets (design system AYKAN)",
    "NF-04": "Pages fluides de 390 à 1 440 px ; terrain et portail pensés pour le mobile",
    "NF-05": "Pages mesurées entre 5 et 35 ms sur le jeu de démonstration, PDF en 180 ms",
    "NF-06": (
        "Service worker, file IndexedDB, API idempotente par uuid_client, repli sur la file "
        "si le serveur ne répond pas, essais dans Chrome, Safari et Android"
    ),
    "NF-07": "Dépend de l'hébergement (hors du code)",
    "NF-08": "python manage.py sauvegarder / restaurer, planification launchd ou cron, restauration essayée",
    "NF-09": "Rien ne s'efface : mouvements, encaissements, factures et journal inaltérables (RG-07)",
    "NF-10": "Monolithe Django modulaire, services documentés, tests, dépôt Git",
    "NF-11": "Consentement enregistré à l'inscription, information sur les données (loi n° 2013-450)",
}


def lire_cahier(chemin):
    """Besoins, règles et exigences tels qu'écrits dans le cahier des charges."""
    texte = chemin.read_text(encoding="utf-8")
    besoins = {
        m.group(1): (m.group(2).strip(), m.group(3).strip())
        for m in re.finditer(r"^\| (F-\d{2}) \| (.+?) \| (Haute|Moyenne|Basse) \|$", texte, re.M)
    }
    regles = {
        m.group(1): m.group(2).strip()
        for m in re.finditer(r"^- \*\*(RG-\d{2}) \(([^)]+?)(?: — [^)]*)?\)\.\*\*", texte, re.M)
    }
    exigences = {
        m.group(1): m.group(2).strip() for m in re.finditer(r"^\| (NF-\d{2}) \| (.+?) \| .+? \|$", texte, re.M)
    }
    return besoins, regles, exigences


def references(texte):
    """Références citées dans un texte, intervalles « F-14 à F-19 » compris."""
    trouvees = {f"{p.upper()}-{n}" for p, n in REFERENCE.findall(texte)}
    for prefixe, debut, fin in INTERVALLE.findall(texte):
        trouvees |= {f"{prefixe}-{n:02d}" for n in range(int(debut), int(fin) + 1)}
    return trouvees


def tests_par_reference(racine):
    """{référence: [(fichier, test, cité_par_le_test)]} pour tous les tests des applications."""
    trouves = defaultdict(list)
    for fichier in sorted(racine.glob("apps/*/tests/test_*.py")):
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        du_fichier = references(ast.get_docstring(arbre) or "")
        chemin = str(fichier.relative_to(racine))
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.FunctionDef) and noeud.name.startswith("test_"):
                propres = references(noeud.name + " " + (ast.get_docstring(noeud) or ""))
                for ref in propres | du_fichier:
                    trouves[ref].append((chemin, noeud.name, ref in propres))
    return trouves


def _court(texte, limite=80):
    """Première phrase du besoin, coupée sur un mot."""
    texte = texte.rstrip(".")
    return texte if len(texte) <= limite else texte[:limite].rsplit(" ", 1)[0] + "…"


def _fichiers(liste):
    return ", ".join(sorted({f"`{Path(c).name}`" for c, _, _ in liste})) or "—"


class Command(BaseCommand):
    help = "Écrit docs/TRACABILITE.md (besoins, règles et exigences du cahier des charges → écrans et tests)."

    def handle(self, *args, **options):
        racine = Path(settings.BASE_DIR)
        besoins, regles, exigences = lire_cahier(racine / "docs" / "01-cahier-des-charges.md")
        tests = tests_par_reference(racine)
        lignes = [
            "# Traçabilité : cahier des charges → application → tests",
            "",
            "Document généré par `python manage.py tracabilite` à partir du cahier des charges et des tests. "
            "Un test est rattaché à une référence quand son nom, sa docstring ou la docstring de son fichier la cite. "
            "La colonne « nommés » compte les tests qui la citent eux-mêmes (`test_rg15_…`).",
            "",
            "## Règles de gestion",
            "",
            "| Règle | Objet | Tests | Nommés | Fichiers de tests |",
            "| --- | --- | --- | --- | --- |",
        ]
        for ref, objet in regles.items():
            liste = tests.get(ref, [])
            lignes.append(f"| {ref} | {objet} | {len(liste)} | {sum(1 for *_, n in liste if n)} | {_fichiers(liste)} |")
        lignes += [
            "",
            "## Besoins fonctionnels",
            "",
            "| Besoin | Priorité | Où le voir | Tests |",
            "| --- | --- | --- | --- |",
        ]
        for ref, (texte, priorite) in besoins.items():
            lignes.append(
                f"| {ref} {_court(texte)} | {priorite} | {ECRANS.get(ref, '—')} | {len(tests.get(ref, []))} |"
            )
        lignes += [
            "",
            "## Exigences non fonctionnelles",
            "",
            "| Exigence | Catégorie | Mise en œuvre | Tests |",
            "| --- | --- | --- | --- |",
        ]
        for ref, categorie in exigences.items():
            lignes.append(f"| {ref} | {categorie} | {NON_FONCTIONNELS.get(ref, '—')} | {len(tests.get(ref, []))} |")
        sans_test = [r for r in regles if not tests.get(r)]
        lignes += [
            "",
            f"Règles sans test : {', '.join(sans_test) if sans_test else 'aucune'}.",
            "",
            "## Tests qui citent une règle dans leur nom",
            "",
        ]
        for ref in regles:
            nommes = [t for c, t, n in tests.get(ref, []) if n]
            if nommes:
                lignes.append(f"- **{ref}** : " + ", ".join(f"`{t}`" for t in nommes))
        lignes.append("")
        (racine / "docs" / "TRACABILITE.md").write_text("\n".join(lignes), encoding="utf-8")
        self.stdout.write(
            self.style.SUCCESS(
                f"docs/TRACABILITE.md écrit : {len(regles)} règles, {len(besoins)} besoins, "
                f"{len(exigences)} exigences ; "
                f"règles sans test : {', '.join(sans_test) or 'aucune'}."
            )
        )
