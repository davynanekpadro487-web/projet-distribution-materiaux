# 🧱 Gestion de la distribution de matériaux de construction — AYKAN SARL-U

> Projet d'examen — Génie Logiciel, Institut Ivoirien de Technologie (IIT)
> Sujet n°18 : Distribution de matériaux de construction
> Encadré par : M. Sedrick KOUAGNI

---

## 🏢 Présentation de la société

- **Nom :** AYKAN SARL-U
- **Origine :** Entreprise turque implantée à Abidjan
- **Activité :** Production et vente de briques et de pavés
- **Localisation :** Abidjan, Côte d'Ivoire
- **Clientèle :** Particuliers et sociétés (entreprises de BTP, promoteurs, revendeurs)
- **Logistique :** Livraison avec ses propres camions et chauffeurs
- **Fonctionnement actuel :** Commandes reçues par WhatsApp, email ou au bureau, notées sur papier et dans un cahier ; stock suivi sans outil dédié ; paiements par Wave, Orange Money ou espèces, et après livraison pour les sociétés

## 💡 Présentation du projet

**Problématique :** La gestion manuelle ne permet pas de suivre précisément le stock, les commandes, les livraisons et les paiements. Elle entraîne des écarts de stock non justifiés, des temps d'attente pour les clients et un suivi difficile des créances.

**Solution :** Une application web privée, non visible publiquement, composée de :

- **Un espace interne** pour l'équipe (Gérant, Administrateur, Commercial, Magasinier, Chauffeur) : production, stock, casse, inventaires, commandes, livraisons, encaissements, tableau de bord et alertes
- **Un portail client**, accessible uniquement par le lien transmis par l'entreprise : catalogue, disponibilité, commande et suivi en temps réel

> Les données utilisées dans ce projet sont fictives, par respect de la confidentialité de l'entreprise.

## 🔗 Liens utiles

- [ ] [Maquettes Figma](#)
- [ ] [Tableau Trello](#)

## 📋 Cadrage

- [x] [Cahier des charges v2.1 (PDF)](cadrage/Cahier_des_charges_Aykan.pdf) — exigences fonctionnelles, non fonctionnelles, règles de gestion, contraintes, planning
  - Version modifiable : [Cahier des charges v2.1 (Word)](cadrage/Cahier_des_charges_Aykan.docx)

## 📐 Modélisation

- [x] [Diagramme de cas d'utilisation](modelisation/Diagramme_cas_utilisation.png)
- [x] [Diagramme de classes](modelisation/Diagramme_classes.png)
- [x] Diagramme d'activité
  - [Processus principal, de la commande à l'encaissement](modelisation/Diagramme_activite_commande.png)
  - [Production et gestion de la casse](modelisation/Diagramme_activite_production.png)
  - [Traitement d'une créance](modelisation/Diagramme_activite_creance.png)
- [x] Diagramme de séquence
  - [Passer et valider une commande](modelisation/Diagramme_sequence_commande.png)
  - [Sortie, livraison hors ligne et encaissement](modelisation/Diagramme_sequence_livraison.png)
  - [Encaissement et rapprochement](modelisation/Diagramme_sequence_encaissement.png)
  - [Inventaire avec écart](modelisation/Diagramme_sequence_inventaire.png)
  - [Retour ou refus à la livraison](modelisation/Diagramme_sequence_retour.png)

## 🎨 Maquettes

- [x] [Maquettes des écrans](maquettes/) — 20 écrans, sur ordinateur (1440 px) et sur téléphone (390 px)
  - Espace interne : [Connexion](maquettes/Connexion.png) · [Tableau de bord](maquettes/Tableau-de-bord.png) · [Commandes](maquettes/Commandes.png) · [Commande CMD-0014](maquettes/Commande-CMD-0014.png) · [Devis DEV-0008](maquettes/Devis-DEV-0008.png) · [Stock](maquettes/Stock.png) · [Production et casse](maquettes/Production-casse.png) · [Planification des livraisons](maquettes/Planification.png) · [Créances](maquettes/Creances.png) · [Catalogue et prix](maquettes/Catalogue-prix.png) · [Comptes et rôles](maquettes/Comptes-roles.png)
  - Terrain, sur téléphone : [Tournée du jour](maquettes/Tournee.png) · [Confirmer la livraison CMD-0012](maquettes/Livraison-CMD-0012.png) · [Encaissements](maquettes/Encaissement.png) · [Inventaire](maquettes/Inventaire.png)
  - Portail client, sur téléphone : [Créer mon compte](maquettes/Portail-Compte.png) · [Catalogue](maquettes/Portail-Catalogue.png) · [Ma commande](maquettes/Portail-Commande.png) · [Suivi de mes commandes](maquettes/Portail-Suivi.png) · [Mes factures](maquettes/Portail-Factures.png)

---

## 👩‍💻 Auteur

**NEKPADRO Davyna Soletchi** — Génie Logiciel, IIT Abidjan
