# Cahier des charges v2.1 — Application de gestion AYKAN SARL-U

2026-11-21 · Rédigé par Davyna Nekpadro

> Projet d'examen — Institut Ivoirien de Technologie (IIT), Filière Génie Logiciel — Sujet n°18. Entreprise **AYKAN SARL-U** : production et distribution de briques et de pavés, Abidjan. Encadrant : M. Sedrick KOUAGNI.

## 0. Journal des révisions (v1.0 → v2.1)

Cette version 2.0 corrige trois incohérences relevées en revue, comble quatre manques fonctionnels et ouvre quatre angles non traités en v1. Le tableau récapitule chaque changement et sa justification ; le détail figure dans les sections concernées.

| # | Élément | Nature | Détail et justification |
| --- | --- | --- | --- |
| 1 | Casse en transport | Correction | En v1, RG-05 comptait toute casse comme une sortie de stock ; or au transport les unités sont déjà sorties au chargement (F-15), d'où un double décompte. En v2, la casse transport est un **écart de livraison** rattaché à la livraison, pas un nouveau mouvement de stock. |
| 2 | Unité pièce vs palette | Correction | En v1, unité de vente (pièce/m²), conditionnement (palette) et comptage du stock étaient mêlés. En v2, l'**unité de stock = la pièce** (ou le m² pour les pavés), la palette est un conditionnement, avec conversion affichée au magasinier. |
| 3 | Blocage du plafond de crédit | Correction | En v1, RG-13 ne disait pas *quand* le plafond bloque. En v2, le contrôle a lieu **à la validation de la commande** ; un dépassement n'est possible qu'avec autorisation préalable du gérant. |
| 4 | Remises et prix par palier | Ajout | Pratique courante en BTP, absente en v1 (prix unique par produit). Ajout de remises par client et de prix dégressifs par quantité. |
| 5 | Retour et refus à la livraison | Ajout | En v1, seule l'annulation *avant préparation* existait. En v2, le refus ou retour à la livraison est géré, avec ré-entrée de stock conditionnelle (unités conformes uniquement). |
| 6 | Expiration des devis | Ajout | En v1, un devis se transformait en commande sans limite. En v2, un devis a une **durée de validité** et son prix est regelé au-delà. |
| 7 | Statut de paiement de la facture | Ajout | En v1, le lien facture ↔ créance était implicite. En v2, la facture porte un statut explicite : payée, partiellement payée, impayée. |
| 8 | Modèle de données conceptuel | Angle nouveau | Nouvelle section 9 listant entités et relations : base directe des diagrammes UML (livrable §10). |
| 9 | Stratégie hors ligne | Angle nouveau | NF-06 précisé : file d'attente locale, synchronisation au retour du réseau, idempotence des envois. |
| 10 | Sécurité et protection des données | Angle nouveau | Loi ivoirienne n°2013-450 déclinée concrètement : consentement, durée de conservation, droits des personnes, journalisation. |
| 11 | Vision business / réplicabilité | Angle nouveau | Note de cadrage entrepreneurial : coûts d'hébergement et piste de produit réplicable pour d'autres distributeurs BTP (hors périmètre de l'examen). |

**Révision 2.1 (28 novembre 2026).** Ajout de RG-23 (émission et numérotation des factures), décidée pendant les maquettes du Lot 3. Conditionnement et prix par palier ajoutés au catalogue d'exemple (§11.1). Exemple de mouvements (§11.2) aligné sur le jeu de démonstration des maquettes.

## 1. Présentation du projet

### 1.1 Contexte

Le secteur de la construction connaît une forte activité à Abidjan, ce qui entretient une demande soutenue en matériaux, notamment en briques et en pavés.

AYKAN SARL-U produit et vend des briques et des pavés, et livre ses clients — particuliers comme entreprises du BTP — avec sa propre flotte de camions. Aujourd'hui, l'activité est gérée manuellement : les commandes arrivent par WhatsApp, par email ou au bureau, et sont notées sur papier et dans un cahier. Le stock est suivi sans outil dédié et les paiements, souvent effectués après livraison par les sociétés, sont difficiles à contrôler. Ce fonctionnement limite la traçabilité et entraîne des écarts de stock non justifiés.

Le présent projet, réalisé dans le cadre de l'examen de Génie Logiciel de l'IIT (sujet n°18 : distribution de matériaux de construction), vise à doter AYKAN SARL-U d'une application web adaptée à son activité.

### 1.2 Présentation de l'entreprise

| Élément | Description |
| --- | --- |
| Raison sociale | AYKAN SARL-U |
| Forme juridique | Société à responsabilité limitée unipersonnelle (SARL-U) |
| Activité | Production et vente de briques et de pavés |
| Localisation | Abidjan, Côte d'Ivoire |
| Clientèle | Particuliers et sociétés (entreprises de BTP, promoteurs, revendeurs) |
| Moyens logistiques | Flotte de camions propres et chauffeurs salariés |
| Canaux de commande | WhatsApp, email et présence au bureau |
| Modes de paiement | Wave, Orange Money et espèces ; paiement après livraison pour les sociétés |

### 1.3 Objectifs du projet

**Objectif général.** Concevoir une application web permettant à AYKAN SARL-U de gérer de façon fiable et traçable sa production, son stock, ses commandes, ses livraisons et ses encaissements, tout en offrant à ses clients un portail privé pour commander et suivre leurs commandes.

**Objectifs spécifiques** **:**

- Assurer la traçabilité complète des mouvements de stock (production, casse, ventes, inventaires).
- Réduire les écarts de stock non justifiés et les pertes.
- Centraliser les commandes reçues par les différents canaux.
- Réduire le temps d'attente des clients et leur donner de la visibilité sur leurs commandes.
- Organiser et contrôler les livraisons et les encaissements effectués à la livraison.
- Suivre les créances des sociétés clientes.
- Offrir au gérant une vision globale et en temps réel de l'activité.

### 1.4 Périmètre du projet

| Inclus dans le projet | Exclus du projet |
| --- | --- |
| Gestion des utilisateurs et des rôles | Paiement en ligne dans l'application |
| Catalogue produits et matières premières | Comptabilité générale et paie du personnel |
| Production, stock, casse et inventaires | Site vitrine public et présence sur les réseaux sociaux |
| Commandes, devis et portail client | Géolocalisation en temps réel des camions |
| Remises, prix par palier et retours livraison | Application mobile native (Android/iOS) |
| Livraisons et encaissements | Gestion multi-dépôt (un seul dépôt est géré) |
| Créances, tableau de bord et alertes | Intégration directe aux API Wave / Orange Money |

## 2. Analyse de l'existant (fonctionnement manuel)

Le fonctionnement actuel repose sur des supports manuels dispersés qui ne permettent ni de contrôler le stock, ni de suivre précisément les commandes, les livraisons et les encaissements.

### 2.1 Fonctionnement actuel

| Étape | Fonctionnement actuel | Support |
| --- | --- | --- |
| Production | Les briques et pavés sont produits puis rangés sur des palettes. Les unités cassées à la production sont repérées puis reprises. | Constat visuel |
| Réception des commandes | Les clients commandent par WhatsApp, email ou au bureau. | Téléphone, email, oral |
| Enregistrement | La secrétaire note les commandes sur papier et dans un cahier. | Papier, cahier |
| Suivi du stock | Aucun outil dédié. Un point est fait manuellement de façon périodique. | Comptage manuel |
| Livraison | Les commandes sont livrées avec les camions de l'entreprise par ses chauffeurs. | Oral, papier |
| Paiement | Paiement par Wave, Orange Money ou espèces. Les sociétés paient après la livraison. | Mobile Money, espèces |

### 2.2 Problèmes constatés

| Réf. | Problème | Conséquence |
| --- | --- | --- |
| P-01 | Absence de traçabilité des mouvements de stock. | Écarts de stock non justifiés ; impossible de savoir où, quand et par qui une perte s'est produite. |
| P-02 | Enregistrement manuel des commandes dans un cahier. | Erreurs de saisie, commandes perdues ou oubliées, informations difficiles à retrouver. |
| P-03 | Commandes reçues par plusieurs canaux sans centralisation. | Risque d'oubli et de doublon ; aucune vue d'ensemble des commandes. |
| P-04 | Le client dépend du traitement manuel de la secrétaire. | Temps d'attente, relances fréquentes, aucune visibilité sur l'avancement de la commande. |
| P-05 | La casse n'est pas enregistrée de façon systématique. | Pertes réelles inconnues ; stock théorique faux. |
| P-06 | Suivi difficile des paiements des sociétés après livraison. | Créances oubliées ou recouvrées en retard ; risque d'impayés. |
| P-07 | Encaissements à la livraison non contrôlés. | Risque d'écart entre l'argent encaissé et l'argent remis à l'entreprise. |
| P-08 | Absence de tableau de bord. | Le gérant ne dispose pas d'une vision fiable et rapide de l'activité. |
| P-09 | Concentration des informations chez une seule personne. | Dépendance forte ; activité bloquée en cas d'absence. |

### 2.3 Synthèse

Les écarts constatés ne peuvent pas être expliqués faute de traces. Une solution informatisée, centralisée et traçable est donc nécessaire ; chaque problème P-xx est adressé par un ou plusieurs besoins fonctionnels de la section 4 et encadré par les règles de gestion de la section 5.

## 3. Solution proposée et acteurs

La solution est une application web unique et privée, accessible depuis un ordinateur ou un smartphone, composée d'un espace interne (équipe AYKAN) et d'un portail client.

### 3.1 Description générale

- **Espace interne** : utilisé par l'équipe d'AYKAN pour gérer la production, le stock, les commandes, les livraisons, les encaissements et le pilotage de l'activité.
- **Portail client** : utilisé par les clients pour consulter les produits disponibles, passer commande et suivre leurs commandes.

Chaque utilisateur se connecte avec un identifiant et un mot de passe. Son rôle détermine les fonctionnalités auxquelles il a accès.

### 3.2 Accès privé et confidentiel

À la demande de la direction, l'entreprise ne souhaite pas être visible publiquement. La plateforme n'est ni référencée sur les moteurs de recherche, ni promue sur les réseaux sociaux. Lorsqu'un client contacte l'entreprise, un commercial lui transmet le lien d'accès au portail. Le client crée alors son compte, qui est validé par le commercial avant sa première commande.

### 3.3 Fonctionnement cible

Le processus principal, de l'accès client au pilotage, suit huit étapes :

1. **Accès client** — le client contacte l'entreprise ; un commercial lui envoie le lien du portail et valide son compte.
2. **Commande** — le client consulte la disponibilité et passe commande lui-même, ou le commercial saisit la commande reçue au bureau.
3. **Validation** — le commercial valide la commande ; le stock correspondant est automatiquement réservé.
4. **Planification** — le commercial planifie la livraison en affectant un camion et un chauffeur.
5. **Chargement** — le magasinier enregistre la sortie de stock au chargement du camion.
6. **Livraison** — le chauffeur livre, fait confirmer la réception par le client (signature ou photo) et enregistre l'encaissement éventuel ; un refus ou un retour éventuel est consigné.
7. **Encaissement** — le commercial confirme la remise des fonds ; les sociétés autorisées paient à l'échéance prévue.
8. **Pilotage** — le gérant suit en temps réel les ventes, le stock, les créances et les alertes.

### 3.4 Acteurs du système

| Acteur | Description |
| --- | --- |
| Gérant | Directeur de l'entreprise. Consulte le tableau de bord, les alertes, les rapports et le journal des actions. Valide les dépassements de crédit. |
| Administrateur | Configure la plateforme : comptes de l'équipe, rôles, catalogue, prix, seuils, camions, plafonds de crédit. |
| Commercial | Secrétaire ou agent commercial. Transmet le lien aux clients, valide les comptes et les commandes, planifie les livraisons, confirme les encaissements et suit les créances. |
| Magasinier | Enregistre la production, la casse, les entrées de matières premières, les sorties de stock et réalise les inventaires. |
| Chauffeur | Consulte ses livraisons, confirme les livraisons, enregistre les encaissements, signale les incidents et les refus. |
| Client | Particulier ou société. Accède au portail via le lien reçu, passe et suit ses commandes, consulte ses factures. |

## 4. Besoins fonctionnels

Les besoins sont groupés par domaine et priorités : **Haute** (indispensable, v1 de l'application), **Moyenne** (importante), **Basse** (souhaitable). Les besoins ajoutés ou précisés en v2 sont signalés par (v2).

### 4.1 Authentification et gestion des utilisateurs

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-01 | Connexion sécurisée par identifiant et mot de passe. | Haute |
| F-02 | Création, modification et désactivation des comptes internes par l'administrateur. | Haute |
| F-03 | Attribution de rôles (Gérant, Administrateur, Commercial, Magasinier, Chauffeur) avec droits différenciés. | Haute |
| F-04 | Création d'un compte client à partir du lien transmis par un commercial, puis validation du compte par le commercial. | Haute |
| F-05 | Journal des actions sensibles (connexions, mouvements de stock, validations, encaissements, corrections). | Haute |
| F-06 | Réinitialisation du mot de passe. | Moyenne |

### 4.2 Gestion des produits, clients et fournisseurs

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-07 | Gérer le catalogue produits : code, désignation, catégorie (brique, pavé), dimensions, unité de vente, quantité par palette, prix, seuil de stock minimal. | Haute |
| F-08 | Gérer les clients : nom ou raison sociale, type (particulier, société), contact, adresse de livraison, plafond de crédit, **remise accordée** (v2), historique des commandes. | Haute |
| F-09 | Gérer les **prix par palier de quantité** (prix dégressif) et les **remises par client** (v2). | Moyenne |
| F-10 | Gérer les matières premières (ciment, sable, gravier…) : désignation, unité, seuil minimal. | Moyenne |
| F-11 | Gérer les camions (immatriculation, capacité, disponibilité) et les chauffeurs associés. | Moyenne |
| F-12 | Gérer les fournisseurs de matières premières : coordonnées et produits fournis. | Basse |
| F-13 | Rechercher et filtrer produits, clients, commandes et fournisseurs. | Moyenne |

### 4.3 Gestion de la production et du stock

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-14 | Enregistrer une production : date, produit, quantité produite, nombre de palettes et quantité cassée. | Haute |
| F-15 | Déclarer une casse (production, stockage, chargement, transport) avec quantité, motif et auteur. | Haute |
| F-16 | Enregistrer les sorties de stock au chargement d'un camion, rattachées à une commande validée. | Haute |
| F-17 | Consulter en temps réel le stock physique, réservé et disponible par produit, **exprimé en pièces et converti en palettes à l'affichage** (v2). | Haute |
| F-18 | Réaliser un inventaire : saisie des quantités comptées, calcul automatique des écarts et justification obligatoire. | Haute |
| F-19 | Consulter l'historique complet des mouvements de stock par produit. | Haute |
| F-20 | Enregistrer les entrées et consommations de matières premières. | Moyenne |

### 4.4 Gestion des commandes et des devis

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-21 | Recevoir les commandes passées par les clients sur le portail. | Haute |
| F-22 | Saisir une commande pour un client qui commande au bureau, par WhatsApp ou par email. | Haute |
| F-23 | Valider ou refuser une commande avec motif ; la validation réserve le stock **et contrôle le plafond de crédit** (v2). | Haute |
| F-24 | Suivre le statut des commandes : En attente, Validée, En préparation, En livraison, Livrée, Clôturée, Annulée. | Haute |
| F-25 | Annuler une commande avant préparation, avec libération du stock réservé. | Moyenne |
| F-26 | Établir un devis avec une **durée de validité** et le transformer en commande tant qu'il est valide (v2). | Moyenne |
| F-27 | Appliquer automatiquement les remises et prix par palier au calcul d'une commande ou d'un devis (v2). | Moyenne |
| F-28 | Générer le bon de commande et la facture au format PDF. | Moyenne |

### 4.5 Portail client

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-29 | Consulter le catalogue avec les prix et la disponibilité des produits. | Haute |
| F-30 | Passer une commande : produits, quantités, mode de réception (livraison ou retrait), adresse et date souhaitée. | Haute |
| F-31 | Choisir le mode de paiement : à la livraison, ou différé pour les sociétés autorisées. | Haute |
| F-32 | Suivre l'état de ses commandes en temps réel. | Haute |
| F-33 | Consulter l'historique de ses commandes et télécharger ses factures. | Moyenne |
| F-34 | Gérer son profil (contact, adresses de livraison). | Basse |
| F-35 | Recevoir des notifications de changement de statut (SMS ou WhatsApp, évolution future). | Basse |

### 4.6 Gestion des livraisons

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-36 | Planifier une livraison : commande, camion, chauffeur et date. | Haute |
| F-37 | Permettre au chauffeur de consulter ses livraisons du jour : adresse, contact, produits, quantités et montant à encaisser. | Haute |
| F-38 | Confirmer la livraison avec la quantité livrée et une preuve (signature ou photo du client). | Haute |
| F-39 | Enregistrer un **refus ou un retour à la livraison** (total ou partiel) avec motif ; les unités conformes sont ré-entrées en stock, les unités endommagées déclarées en casse transport (v2). | Moyenne |
| F-40 | Signaler un incident : casse pendant le transport, client absent, retard. | Moyenne |
| F-41 | Générer le bon de livraison. | Moyenne |

### 4.7 Gestion des paiements et des créances

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-42 | Enregistrer un encaissement à la livraison : montant, mode (espèces, Wave, Orange Money) et référence de transaction. | Haute |
| F-43 | Confirmer la remise des fonds par le commercial (rapprochement quotidien). | Haute |
| F-44 | Enregistrer le paiement différé d'une société (total ou partiel) et **mettre à jour le statut de la facture** (v2). | Haute |
| F-45 | Suivre les créances par client : montant dû, échéance et retard. | Haute |
| F-46 | Afficher la liste des créances échues à relancer. | Moyenne |

### 4.8 Tableau de bord, alertes et rapports

| Réf. | Besoin | Priorité |
| --- | --- | --- |
| F-47 | Tableau de bord du gérant : ventes du jour et du mois, commandes en cours, stock disponible, créances, casse. | Haute |
| F-48 | Alertes : stock minimal atteint, écart d'inventaire, écart d'encaissement, créance échue, casse anormale. | Haute |
| F-49 | Rapports périodiques exportables (PDF ou Excel). | Moyenne |
| F-50 | Statistiques : produits les plus vendus, meilleurs clients, évolution des ventes. | Basse |

## 5. Règles de gestion

Les règles ci-dessous encadrent le comportement de l'application. Les corrections et ajouts de la v2 sont signalés.

- **RG-01 (stock disponible).** Le stock disponible d'un produit est égal au stock physique diminué des quantités réservées par les commandes validées.
- **RG-02 (unité de stock — v2).** Le stock est compté en pièces (ou en m² pour les pavés). La palette est un conditionnement : la quantité par palette sert à l'affichage et au chargement, jamais d'unité de comptage.
- **RG-03 (réservation).** La validation d'une commande réserve les quantités commandées. Le refus ou l'annulation libère ces quantités.
- **RG-04 (disponibilité).** Une commande ne peut être validée que si le stock disponible est suffisant pour chacune de ses lignes.
- **RG-05 (production).** Seules les unités conformes d'une production entrent en stock. Les unités cassées sont enregistrées comme casse de production.
- **RG-06 (casse et effet sur le stock — corrigée v2).** Toute casse est déclarée avec quantité, motif et auteur. La casse de production, de stockage ou de chargement constitue une sortie de stock. La casse en transport porte sur des unités **déjà sorties** au chargement : elle est enregistrée comme écart de livraison, sans nouveau mouvement de stock, pour éviter tout double décompte.
- **RG-07 (traçabilité).** Aucun mouvement de stock ni encaissement ne peut être supprimé. Toute correction passe par un mouvement d'ajustement justifié.
- **RG-08 (inventaire).** Tout écart entre le stock compté et le stock théorique doit être justifié. Au-delà d'un seuil paramétré, une alerte est envoyée au gérant.
- **RG-09 (séparation des tâches).** Le commercial ne peut pas modifier le stock. Le magasinier ne peut ni valider une commande ni confirmer un encaissement.
- **RG-10 (sortie de stock).** Toute sortie de stock pour vente est rattachée à une commande validée et ne peut pas dépasser les quantités commandées.
- **RG-11 (statuts de commande).** Une commande suit les statuts dans l'ordre défini et ne peut pas revenir à un statut antérieur, sauf annulation avant préparation.
- **RG-12 (livraison).** Une commande ne passe au statut « Livrée » qu'après confirmation du chauffeur avec preuve de réception du client.
- **RG-13 (retour / refus — v2).** Un refus ou retour à la livraison est tracé sur la commande. Les unités conformes retournées sont ré-entrées en stock par un mouvement de retour ; les unités endommagées sont déclarées en casse transport. La commande passe au statut correspondant (livrée partiellement ou annulée).
- **RG-14 (modes de paiement).** Aucun paiement n'est effectué en ligne. Le paiement se fait à la livraison (espèces, Wave, Orange Money) ou de façon différée pour les sociétés autorisées.
- **RG-15 (plafond de crédit — corrigée v2).** Le paiement différé est réservé aux sociétés autorisées par l'administrateur. À la validation d'une commande en paiement différé, l'encours (créances en cours + montant de la commande) est comparé au plafond de crédit ; s'il le dépasse, la commande est bloquée et ne peut être validée qu'avec autorisation préalable du gérant.
- **RG-16 (encaissement).** Tout encaissement enregistré par un chauffeur doit être confirmé par un commercial le jour même. Un écart déclenche une alerte au gérant.
- **RG-17 (facture et paiement — v2).** Une facture porte un statut : payée, partiellement payée ou impayée. Le solde impayé d'une société constitue une créance suivie jusqu'à son échéance.
- **RG-18 (compte client).** Un client ne peut commander qu'après validation de son compte par un commercial.
- **RG-19 (stock minimal).** Une alerte est émise lorsque le stock disponible d'un produit ou d'une matière première passe sous son seuil minimal.
- **RG-20 (devis — v2).** Un devis a une durée de validité. Au-delà, il ne peut plus être transformé en commande sans être réédité au prix courant.
- **RG-21 (remises et prix par palier — v2).** Le prix d'une ligne de commande résulte du prix catalogue, puis du palier de quantité, puis de la remise du client, selon cet ordre de calcul, et le détail est tracé.
- **RG-22 (droits).** Seuls les rôles autorisés peuvent valider une commande, ajuster un stock, confirmer un encaissement ou modifier un plafond de crédit.
- **RG-23 (émission et numérotation des factures — v2.1).** La facture est émise à la confirmation de la livraison qui solde la commande (la dernière, en cas de livraison partielle). En paiement à la livraison, elle passe à « payée » quand le commercial confirme l'encaissement (RG-16). En paiement différé, son échéance est fixée à 30 jours après l'émission, délai paramétrable par client. Les factures sont numérotées dans l'ordre, sans trou, à la suite du dernier numéro du carnet papier.

## 6. Besoins non fonctionnels

| Réf. | Catégorie | Exigence |
| --- | --- | --- |
| NF-01 | Sécurité | Mots de passe chiffrés, connexion en HTTPS, déconnexion automatique après inactivité, contrôle des droits sur chaque action. |
| NF-02 | Confidentialité | La plateforme n'est pas référencée par les moteurs de recherche et n'est accessible que par le lien transmis par l'entreprise. |
| NF-03 | Ergonomie | Interface simple, en français, avec peu de champs à remplir, adaptée à des utilisateurs peu habitués aux outils informatiques. |
| NF-04 | Compatibilité | Application responsive, utilisable sur ordinateur, tablette et smartphone (navigateurs récents). |
| NF-05 | Performance | Affichage des pages en moins de 3 secondes dans des conditions normales de connexion. |
| NF-06 | Réseau faible | Interface légère ; les saisies du chauffeur et du magasinier sont conservées en cas de coupure et envoyées au retour du réseau. |
| NF-07 | Disponibilité | Application accessible 7 jours sur 7, avec un objectif de disponibilité de 99 %. |
| NF-08 | Sauvegarde | Sauvegarde automatique quotidienne de la base de données et procédure de restauration documentée. |
| NF-09 | Traçabilité | Conservation de l'historique des actions et des mouvements pendant au moins 5 ans. |
| NF-10 | Maintenabilité | Code structuré et documenté, versionné sur GitHub, facilitant les évolutions futures. |
| NF-11 | Protection des données | Respect de la loi ivoirienne n°2013-450 relative à la protection des données à caractère personnel. |

### 6.1 Stratégie hors ligne (précision de NF-06)

Le terrain (dépôt, route) connaît des coupures réseau. Les écrans critiques du chauffeur (confirmation de livraison, encaissement, incident) et du magasinier (sortie de stock, casse) fonctionnent en mode dégradé :

- Quand le réseau est absent, les saisies sont placées dans une file d'attente locale (stockage du navigateur) et horodatées à leur création.
- Au retour du réseau, elles sont envoyées automatiquement, dans l'ordre.
- Chaque saisie porte un identifiant unique côté client : un renvoi après coupure ne crée jamais de doublon côté serveur (idempotence).
- Un indicateur affiche l'état « en ligne / hors ligne » et le nombre de saisies en attente.

### 6.2 Sécurité et protection des données (précision de NF-01 et NF-11)

En application de la loi n°2013-450 :

- **Information et consentement** : à la création de son compte, le client est informé des données collectées et de leur finalité.
- **Minimisation** : seules les données nécessaires à la commande et à la livraison sont collectées.
- **Conservation** : historique conservé 5 ans (NF-09), puis archivé ou anonymisé.
- **Droits des personnes** : accès, rectification et suppression sur demande, via le commercial.
- **Sécurité technique** : mots de passe hachés, HTTPS, droits par rôle, journal des accès (F-05).
- **Responsabilité** : le gérant est le responsable de traitement.

## 7. Limites, risques et solutions

| Limite ou risque | Impact | Solution retenue |
| --- | --- | --- |
| Faible connexion internet au dépôt ou sur la route | Saisies impossibles ou perdues | Interface légère et conservation des saisies hors ligne (NF-06, §6.1). |
| Personnel peu habitué aux outils numériques | Rejet ou mauvaise utilisation | Interface simplifiée, formation au lancement, guide d'utilisation. |
| Passage du cahier à l'application | Stock de départ inexact | Inventaire complet le jour du lancement pour initialiser le stock. |
| Entente entre deux employés pour dissimuler une perte | Écarts non détectés | Confirmation de la livraison par le client, inventaires surprises et journal des actions. |
| Diffusion du lien du portail à des inconnus | Commandes non sérieuses | Validation de chaque nouveau compte client par un commercial (RG-18). |
| Argent liquide encaissé à la livraison | Écart entre encaissé et remis | Rapprochement quotidien et alerte en cas d'écart (RG-16). |
| Impayés des sociétés | Pertes financières | Plafond de crédit contrôlé à la validation, suivi des échéances et liste de relance (RG-15, F-45, F-46). |
| Double décompte de la casse en transport (v2) | Stock théorique faussé | Casse transport traitée comme écart de livraison, jamais comme nouvelle sortie de stock (RG-06). |
| Erreur de prix avec remises et paliers (v2) | Factures incorrectes, litiges | Ordre de calcul défini et tracé (RG-21), prix recalculé à chaque devis/commande. |
| Périmètre trop large pour le temps imparti | Projet non terminé | Priorisation des besoins : les besoins « Haute » constituent la première version. |

## 8. Contraintes et choix techniques

### 8.1 Contraintes

- Projet réalisé dans le cadre d'un examen, avec un délai limité.
- Données de l'entreprise confidentielles : utilisation de données fictives pour les démonstrations.
- Les paiements se font manuellement (espèces, Wave ou Orange Money), au chauffeur à la livraison ou au bureau. L'application sert uniquement à les enregistrer et à les suivre.
- Plateforme privée, non visible publiquement.

### 8.2 Choix techniques proposés

| Élément | Choix proposé |
| --- | --- |
| Type d'application | Application web responsive (espace interne et portail client) |
| Back-end | Python avec le framework Django |
| Base de données | PostgreSQL |
| Front-end | HTML, CSS, JavaScript (interface responsive) |
| Génération de documents | Bons de commande, bons de livraison et factures au format PDF |
| Hébergement | Serveur web avec certificat HTTPS et blocage du référencement |

### 8.3 Outils de gestion de projet

| Outil | Usage |
| --- | --- |
| GitHub | Versionnement du code et dépôt des livrables |
| Trello | Planification et suivi des tâches |
| Figma | Conception des maquettes de l'interface |
| StarUML / draw.io | Réalisation des diagrammes UML |

## 9. Modèle de données conceptuel

Cette section identifie les entités principales et leurs relations. Elle sert de base aux diagrammes UML (livrable §10) ; le modèle détaillé — cardinalités, clés et types — figure dans le plan de développement.

### 9.1 Entités principales

| Entité | Rôle | Attributs clés |
| --- | --- | --- |
| Utilisateur | Compte interne ou client | identifiant, mot de passe (haché), rôle, actif |
| Rôle | Droits d'accès | nom, permissions |
| Produit | Article vendu | code, désignation, catégorie, unité, qté/palette, prix, seuil min. |
| MatièrePremière | Intrant de production | désignation, unité, seuil min. |
| Fournisseur | Source de matières premières | nom, coordonnées |
| Client | Particulier ou société | nom/raison sociale, type, contact, plafond de crédit, remise |
| Commande | Demande d'un client | numéro, date, statut, mode de réception, mode de paiement |
| LigneCommande | Ligne d'une commande | produit, quantité, prix appliqué |
| Devis | Proposition chiffrée | numéro, date, validité, statut |
| MouvementStock | Mouvement d'un produit | type (production, sortie, retour, ajustement), quantité, date, auteur |
| Casse | Unités perdues | type (production/stockage/chargement/transport), quantité, motif, auteur |
| Inventaire | Comptage réel | date, quantité comptée, écart, justification |
| Camion | Véhicule de livraison | immatriculation, capacité, disponibilité |
| Chauffeur | Conducteur | nom, contact, camion associé |
| Livraison | Exécution d'une commande | date, statut, preuve, quantité livrée |
| Encaissement | Paiement reçu | montant, mode, référence, confirmé |
| Facture | Document de paiement | numéro, montant, statut (payée/partielle/impayée) |
| Créance | Solde dû par une société | montant, échéance, retard |
| JournalAction | Trace des actions sensibles | utilisateur, action, date, détail |

### 9.2 Relations clés

- Un **Client** passe plusieurs **Commandes** ; une Commande appartient à un Client.
- Une **Commande** contient plusieurs **LigneCommande**, chacune liée à un **Produit**.
- Un **Devis** peut être transformé en **Commande**.
- Une **Commande** donne lieu à une ou plusieurs **Livraisons** (livraison partielle) et à une **Facture**.
- Une **Livraison** est affectée à un **Camion** et un **Chauffeur**, et peut générer un ou plusieurs **Encaissements**.
- Un **Produit** possède plusieurs **MouvementStock** ; la **Casse** et l'**Inventaire** produisent des mouvements (sauf casse transport, qui est un écart de livraison).
- Une **MatièrePremière** provient de **Fournisseurs** et a ses propres mouvements (entrée, consommation).
- Une **Facture** impayée génère une **Créance** rattachée au Client.
- Un **Utilisateur** a un **Rôle** ; chaque action sensible crée une entrée **JournalAction**.

## 10. Livrables et planning

### 10.1 Livrables

| Livrable | Contenu |
| --- | --- |
| Cahier des charges | Le présent document (v2.1) |
| Modélisation UML | Diagramme de cas d'utilisation, diagramme de classes, diagramme d'activité |
| Maquettes | Écrans principaux de l'espace interne et du portail client (Figma) |
| Application | Code source sur GitHub et version de démonstration avec données fictives |
| Documentation | Guide d'utilisation par rôle |

### 10.2 Planning prévisionnel

| Phase | Activités | Durée |
| --- | --- | --- |
| 1. Cadrage | Analyse de l'existant, rédaction du cahier des charges | 1 semaine |
| 2. Modélisation | Diagrammes de cas d'utilisation, de classes et d'activité | 1 semaine |
| 3. Conception | Maquettes Figma, conception de la base de données | 1 semaine |
| 4. Développement | Réalisation des fonctionnalités de priorité Haute, puis Moyenne | 4 semaines |
| 5. Tests | Tests des fonctionnalités et des règles de gestion, corrections | 1 semaine |
| 6. Présentation | Préparation de la démonstration et soutenance | Fin de projet |

## 11. Données illustratives (fictives)

> **Note de confidentialité.** Par respect de la confidentialité de l'entreprise, les données chiffrées présentées ici (quantités, prix, stocks, clients) sont fictives et servent uniquement aux tests et à la démonstration.

### 11.1 Catalogue produits (exemple)

| Code | Désignation | Unité | Par palette | Prix (FCFA) | Prix par palier (FCFA) | Seuil min. |
| --- | --- | --- | --- | --- | --- | --- |
| BR-15 | Brique creuse de 15 | Pièce | 1 250 | 300 | 275 dès 5 000 pièces | 5 000 |
| BR-20 | Brique creuse de 20 | Pièce | 1 000 | 400 | 375 dès 5 000 pièces | 5 000 |
| BR-PL | Brique pleine | Pièce | 500 | 450 | 425 dès 5 000 pièces | 2 000 |
| PV-AB | Pavé autobloquant | m² | 12 m² | 6 500 | 6 250 dès 100 m² | 300 m² |
| PV-HX | Pavé hexagonal | m² | 10 m² | 7 000 | 6 750 dès 100 m² | 200 m² |

### 11.2 Exemple de mouvements de stock (Brique creuse de 15)

| Date | Type de mouvement | Quantité | Auteur | Stock après |
| --- | --- | --- | --- | --- |
| 02/11 | Stock de début de semaine | — | — | 6 770 |
| 02/11 | Casse au stockage (palette renversée) | − 60 | P. N'Guessan | 6 710 |
| 05/11 | Production : 1 200 produites, dont 30 cassées (RG-05) | + 1 170 | P. N'Guessan | 7 880 |
| 05/11 | Sortie au chargement (CMD-0012) | − 2 500 | P. N'Guessan | 5 380 |

À la livraison de CMD-0012, 40 pièces cassées en transport sont enregistrées comme écart de livraison, sans nouveau mouvement de stock (RG-06) : le stock reste à 5 380, comme sur le tableau de bord.

## 12. Glossaire

| Terme | Définition |
| --- | --- |
| Palette | Support sur lequel les briques ou pavés sont rangés et transportés ; conditionnement, pas unité de comptage. |
| Casse | Unités endommagées, inutilisables à la vente, retirées du stock. |
| Stock physique | Quantité réellement présente dans le dépôt. |
| Stock réservé | Quantité bloquée pour des commandes validées mais pas encore sorties. |
| Stock disponible | Quantité pouvant encore être vendue (stock physique − stock réservé). |
| Inventaire | Comptage réel du stock, comparé au stock enregistré dans l'application. |
| Créance | Montant restant dû par un client après livraison. |
| Plafond de crédit | Montant maximal qu'une société peut devoir à l'entreprise. |
| Rapprochement | Vérification que l'argent encaissé par les chauffeurs correspond à l'argent remis. |
| Portail client | Espace privé de l'application réservé aux clients de l'entreprise. |
| Remise | Réduction accordée à un client sur le prix catalogue. |
| Prix par palier | Prix dégressif appliqué selon la quantité commandée. |
| Retour | Marchandise renvoyée à la livraison ; les unités conformes sont ré-entrées en stock. |
| Écart de livraison | Différence entre la quantité chargée et la quantité livrée (ex. casse transport). |
| Facture | Document de paiement rattaché à une commande, avec un statut payée / partielle / impayée. |
| Idempotence | Propriété garantissant qu'une saisie renvoyée après coupure réseau ne crée pas de doublon. |
