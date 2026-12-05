# Jeu de données de démonstration — AYKAN Gestion

Toutes les données sont **fictives** (le patron d'AYKAN ne partage ni ses chiffres ni ses clients). Ce fichier est la source unique du jeu de démonstration : la commande `python manage.py seed_demo` le reproduit à l'identique, et les maquettes (`maquettes/`) en sont l'illustration.

- **Instant de référence :** jeudi 5 novembre 2026 à 10:42, fuseau `Africa/Abidjan`. C'est l'état chargé par `seed_demo`.
- **Après 10:42**, la journée se joue en direct pendant la démonstration (voir la dernière section) : ces événements ne sont **pas** dans le seed.
- Montants en **FCFA entiers** (aucune décimale). Quantités en pièces, ou en m² entiers pour les pavés. Les nombres sont écrits sans séparateur pour être recopiés tels quels ; à l'écran, ils passent par les filtres `fcfa` et `milliers`.

## Paramètres (modifiables par l'administrateur)

| Paramètre | Valeur | Règle |
| --- | --- | --- |
| Délai de paiement différé | 30 jours après l'émission de la facture (par client, 30 par défaut) | RG-23 |
| Validité d'un devis | 15 jours | RG-20 |
| Seuil d'alerte d'écart d'inventaire | 1 % | RG-08 |
| Capacité d'un camion | 12 palettes | F-36 |
| Badge de retard | orange en dessous de 15 jours, rouge à partir de 15 jours | RG-17 |
| Numérotation | `CMD-0001` au lancement de l'application (début septembre 2026) ; factures à la suite du carnet papier ; devis `DEV-0001` | RG-23 |

Pendant la transition (septembre-octobre), le bureau a continué de facturer les ventes au comptoir sur le carnet papier, dans la même suite de numéros : les numéros de facture absents de l'application sont ces factures papier. La prochaine facture émise par l'application est `FAC-0101`.

## Équipe (comptes internes)

Mot de passe de démonstration commun, lu dans `.env` (`DEMO_PASSWORD`), jamais écrit dans le code.

| Identifiant | Nom | Rôle | Détail |
| --- | --- | --- | --- |
| s.aka | Serge Aka | Gérant | |
| a.coulibaly | Awa Coulibaly | Administrateur | |
| m.kouassi | Marie Kouassi | Commercial | |
| p.nguessan | Paul N'Guessan | Magasinier | |
| i.kone | Koné Ibrahim | Chauffeur | camion AB-1234-CI |
| m.traore | Traoré Moussa | Chauffeur | camion AB-5678-CI |
| y.kouame | Kouamé Yao | Chauffeur | **désactivé** le 30/09 (jamais supprimé, historique conservé) |

## Catalogue

| Code | Désignation | Catégorie | Unité | Par palette | Prix | Palier | Seuil min. |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BR-15 | Brique creuse de 15 | Brique | pièce | 1250 | 300 | 275 dès 5000 pièces | 5000 |
| BR-20 | Brique creuse de 20 | Brique | pièce | 1000 | 400 | 375 dès 5000 pièces | 5000 |
| BR-PL | Brique pleine | Brique | pièce | 500 | 450 | 425 dès 5000 pièces | 2000 |
| PV-AB | Pavé autobloquant | Pavé | m² | 12 | 6500 | 6250 dès 100 m² | 300 |
| PV-HX | Pavé hexagonal | Pavé | m² | 10 | 7000 | 6750 dès 100 m² | 200 |

Ordre de calcul d'un prix (RG-21) : prix catalogue → palier de quantité → remise du client. Exemple : 150 m² de PV-AB pour Promotion Riviera Sud = 6500 → 6250 → 6000 (remise 4 %), soit 900000.

## Stock à 10:42

| Produit | Physique | Réservé | Disponible | Mouvements récents |
| --- | --- | --- | --- | --- |
| BR-15 | 5380 | 0 | 5380 | 02/11 casse stockage −60 ; 05/11 06:30 production +1170 (1200 produites, 30 cassées) ; 05/11 07:45 sortie CMD-0012 −2500 |
| BR-20 | 6400 | 800 (CMD-0010) | 5600 | 31/10 réservation CMD-0010 ; 04/11 casse chargement −30 |
| BR-PL | 2300 | 450 (CMD-0013) | 1850, **sous le seuil** de 2000 | 03/11 casse production 55 ; 04/11 réservation CMD-0013 |
| PV-AB | 820 | 0 | 820 | 03/11 production +150 |
| PV-HX | 260 | 0 | 260 | 05/11 07:10 sortie CMD-0011 −40 |

Casse de la semaine du 2 au 5 novembre : 175 pièces en stock pour 1255 produites (13,9 %) ; pas de semaine précédente dans ces données. Hors stock : les 40 BR-15 cassées en transport sur CMD-0012 seront un écart de livraison (RG-06).

## Camions

| Immatriculation | Chauffeur | Capacité | État |
| --- | --- | --- | --- |
| AB-1234-CI | Koné Ibrahim | 12 palettes | tournée du jour : CMD-0011, CMD-0012, CMD-0013 (7 palettes) ; vendredi 6 : CMD-0010 |
| AB-5678-CI | Traoré Moussa | 12 palettes | indisponible jusqu'à 17:00 (vidange) |

## Clients

| Client | Type | Contact | Plafond | Remise | Paiement différé | Portail |
| --- | --- | --- | --- | --- | --- | --- |
| Ébène Construction | société, cliente depuis mars 2026 | M. Traoré, 07 08 12 34 56 ; chantier route de Bingerville, PK 12 | 2000000 | 0 % | oui | non |
| Promotion Riviera Sud | société | M. Bamba, 07 01 22 33 44 ; chantier Les Flamboyants, Riviera 3 | 3000000 | 4 % | oui | oui |
| Kouadio Bâtiment | société | Jean-Marc Kouadio ; chantier Angré Château villa 14 ; siège Cocody Riviera 2 | 1500000 | 0 % | oui | oui |
| Groupe Lagune BTP | société | chef de chantier Yao Konan, 07 58 44 21 09 ; chantier Riviera Faya, Cocody | 1500000 | 0 % | oui | oui |
| M. Yao Konan | particulier | | — | 0 % | non | non |
| Mme Aya Koffi | particulier | Yopougon Maroc | — | 0 % | non | oui |
| SCI Les Palmiers | société | Aminata Sangaré ; Les Palmiers, Angré 8e tranche | à fixer | 0 % | à décider | **en attente de validation** (compte créé le 05/11 à 09:31) |

Ébène Construction a un historique de 12 commandes depuis mars, dont la plupart sur papier avant l'application.

## Commandes

| N° | Reçue le | Client | Canal | Lignes | Montant | Paiement | Statut à 10:42 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CMD-0004 | 09/09 | Promotion Riviera Sud | bureau | 4000 BR-15 à 288 et 250 BR-20 à 384 (remise 4 %) | 1248000 | différé | clôturée, livrée le 12/09 |
| CMD-0006 | 17/09 | Kouadio Bâtiment | portail | à libre choix | 1000000 | différé | clôturée, livrée le 20/09 |
| CMD-0007 | 25/09 | Groupe Lagune BTP | email | à libre choix | 400000 | différé | clôturée, livrée le 28/09 |
| CMD-0008 | 16/10 | Ébène Construction | WhatsApp | à libre choix | 650000 | différé | clôturée, livrée le 19/10 |
| CMD-0009 | 30/10 | M. Yao Konan | bureau | 1000 BR-PL | 450000 | à la livraison, espèces | livrée le 04/11 (écart d'encaissement, voir plus bas) |
| CMD-0010 | 31/10 14:12 | Kouadio Bâtiment | portail | 800 BR-20 | 320000 | différé | en préparation (validée le 31/10 à 16:05), livraison vendredi 6 |
| CMD-0011 | 02/11 | Promotion Riviera Sud | bureau | 40 m² PV-HX à 6720 (7000 − 4 %) | 268800 | différé | livrée le 05/11 à 08:40 |
| CMD-0012 | 03/11 11:30 | Groupe Lagune BTP | email | 2500 BR-15 | 750000 | à la livraison, Wave | en livraison (chargée à 07:45) |
| CMD-0013 | 04/11 16:05 | Mme Aya Koffi | portail | 450 BR-PL | 202500 | à la livraison, espèces | validée, livraison vers 13:30 |
| CMD-0014 | 05/11 08:47 | Ébène Construction | WhatsApp | 3000 BR-20 à 400 + 120 m² PV-AB à 6250 (palier) | 1950000 | différé | en attente : plafond dépassé (650000 + 1950000 = 2600000 > 2000000), accord du gérant requis |
| CMD-0015 | 05/11 09:21 | M. Yao Konan | bureau | 240 BR-20 | 96000 | à la livraison | en attente (issue du devis DEV-0009) |
| CMD-0016 | 05/11 09:58 | Kouadio Bâtiment | portail | 600 BR-20 + 400 BR-PL | 420000 | à la livraison | en attente ; date souhaitée mardi 10 novembre, matin |

`CMD-0001` à `CMD-0003` et `CMD-0005` : commandes livrées et soldées de septembre, contenu libre. Total : 16 commandes, dont 10 livrées ou clôturées et 6 en cours (montant des 6 en cours : 3738500).

## Factures et créances

| Facture | Commande | Client | Émise | Montant | Réglé | Échéance | Statut à 10:42 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FAC-0068 | (papier, juillet) | Kouadio Bâtiment | 10/07 | 1180000 | 1180000 le 24/07 | 09/08 | payée |
| FAC-0076 | (papier, août) | Kouadio Bâtiment | 05/08 | 640000 | 640000 le 27/08 | 04/09 | payée |
| FAC-0087 | CMD-0004 | Promotion Riviera Sud | 12/09 | 1248000 | 0 | 12/10 | impayée, 24 jours de retard ; relance WhatsApp le 28/10, paiement promis le samedi 7/11 |
| FAC-0091 | CMD-0006 | Kouadio Bâtiment | 20/09 | 1000000 | 250000 le 22/10 | 20/10 | partiellement payée, 16 jours de retard ; relance par appel le 30/10 |
| FAC-0094 | CMD-0007 | Groupe Lagune BTP | 28/09 | 400000 | 0 | 28/10 | impayée, 8 jours de retard |
| FAC-0098 | CMD-0008 | Ébène Construction | 19/10 | 650000 | 0 | 18/11 | impayée, à échoir |
| FAC-0099 | CMD-0009 | M. Yao Konan | 04/11 | 450000 | 450000 (client) | — | payée par le client ; écart de caisse interne en examen |
| FAC-0100 | CMD-0011 | Promotion Riviera Sud | 05/11 | 268800 | 0 | 05/12 | impayée, à échoir |

Totaux attendus : échu 2398000 (3 sociétés) ; à échoir 918800 ; encours total 3316800. Encours de Promotion Riviera Sud : 1516800.

## Encaissements

| Commande | Chauffeur | Déclaré | Remis au bureau | État |
| --- | --- | --- | --- | --- |
| CMD-0009 | Koné Ibrahim | 450000 espèces (04/11) | 400000 | écart de 50000 : alerte au gérant (RG-16), non résolue |

## Devis

| Devis | Client | Émis | Valable jusqu'au | Montant | État |
| --- | --- | --- | --- | --- | --- |
| DEV-0007 | Groupe Lagune BTP | 10/10 | 25/10 | 1250000 | expiré : à rééditer au prix courant (RG-20) |
| DEV-0008 | Promotion Riviera Sud | 28/10 | 12/11 | 3132000 | envoyé ; lignes : 5000 BR-20 à 360, 150 m² PV-AB à 6000, 1000 BR-PL à 432 (catalogue 3425000, paliers −162500, remise −130500) |
| DEV-0009 | M. Yao Konan | 05/11 | 20/11 | 96000 | transformé en CMD-0015 le 05/11 |

## Inventaire en cours

Inventaire tournant du 05/11 : BR-15 et BR-20 comptés sans écart ; BR-PL à valider (théorique 2300, compté 2260, écart −40 soit −1,7 %, justification « Casse non déclarée » : au-delà du seuil de 1 %, le gérant est alerté) ; PV-AB et PV-HX à compter.

## Alertes du tableau de bord à 10:42

1. Écart d'encaissement CMD-0009 (450000 déclarés, 400000 remis).
2. Accord de crédit demandé pour CMD-0014 (encours d'Ébène porté à 2600000, plafond 2000000).
3. Stock minimal atteint : BR-PL, 1850 disponibles pour un seuil de 2000.

Les indicateurs du tableau de bord (ventes du jour, casse, créances) sont **calculés** par l'application à partir de ces données ; les valeurs des maquettes sont indicatives.

## Après 10:42 : à jouer en démonstration

1. **11:05, hors ligne** — Koné Ibrahim livre CMD-0012 : 2460 BR-15 livrées sur 2500, 40 cassées en transport (écart de livraison, RG-06), signé par Yao Konan ; encaissement Wave 738000, référence WV-58A21K. Au retour du réseau : synchronisation, facture FAC-0101.
2. **13:40** — livraison de CMD-0013 à Mme Aya Koffi, encaissement 202500 en espèces ; facture FAC-0102.
3. **Fin de journée** — Marie Kouassi confirme les encaissements du jour (940500).
4. **À tout moment** — le gérant décide sur CMD-0014 ; Marie Kouassi valide le compte de SCI Les Palmiers ; Paul N'Guessan valide l'inventaire de BR-PL.
