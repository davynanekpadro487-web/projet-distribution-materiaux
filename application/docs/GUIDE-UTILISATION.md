# Guide d'utilisation par rôle

AYKAN Gestion sert à suivre la production, le stock, les commandes, les livraisons et les paiements d'AYKAN, ainsi que le portail des clients. Ce guide explique, pour chaque rôle, les gestes du quotidien : où cliquer, quoi saisir, ce qui se passe ensuite.

Chaque personne a **un seul rôle** et ne voit que ses écrans. Un écran qui n'apparaît pas dans votre menu n'est pas pour vous : en tapant son adresse, vous obtenez un refus, et ce refus est noté au journal.

Les exemples reprennent le jeu de démonstration (journée du jeudi 5 novembre 2026).

## Pour tout le monde

### Se connecter

1. Ouvrir l'adresse de l'application donnée par AYKAN.
2. Saisir votre identifiant (par exemple `m.kouassi`) et votre mot de passe, puis **Se connecter**.
3. Vous arrivez directement sur votre écran principal : Tableau de bord pour le gérant, Commandes pour le commercial, Tournée du jour pour le chauffeur, etc.

À la première connexion, ou après un mot de passe provisoire, l'application demande de **choisir votre mot de passe** avant d'aller plus loin.

Après **5 essais manqués en 15 minutes**, l'identifiant est bloqué pendant 15 minutes, même avec le bon mot de passe : l'écran affiche « Trop de tentatives de connexion ». Attendez, ou demandez un mot de passe provisoire. C'est une protection contre les essais de mots de passe à la chaîne.

### Mot de passe oublié

L'application n'envoie pas d'email. Membre de l'équipe : demandez un **mot de passe provisoire** à l'administratrice. Client : demandez-le à votre commercial. Vous le changerez à la connexion suivante.

### Déconnexion automatique

Après **30 minutes** sans activité, la session se ferme et il faut se reconnecter. C'est une protection si un poste reste ouvert au bureau. Sur le terrain, une saisie faite hors ligne n'est pas perdue : elle part après la reconnexion.

### Rechercher

Au bureau, la barre de recherche en haut de l'écran (raccourci **Ctrl K**) trouve une commande, un client, un produit, un camion, un compte ou une matière première par son nom ou son numéro. Elle ne montre que ce que votre rôle peut voir.

### Lire les écrans

- Les montants sont en FCFA, sans décimale : `1 950 000 FCFA`.
- Les quantités sont en pièces pour les briques et en m² pour les pavés. Le nombre de palettes est donné en plus, pour le chargement.
- Les numéros `CMD-0014`, `DEV-0008`, `FAC-0101` se suivent sans trou ni doublon.
- Rien ne s'efface : une erreur se corrige par un nouveau mouvement justifié, jamais en supprimant.

## Gérant

Écrans : Tableau de bord, Accords de crédit, Rapports, Journal des actions, et en lecture : Commandes, Livraisons, Créances, Stock.

Le gérant décide et contrôle ; il ne saisit ni commande, ni mouvement de stock, ni encaissement.

### Commencer la journée : le tableau de bord

- **Indicateurs** : ventes, commandes en cours, créances échues et casse, pour le jour, la semaine ou le mois (boutons en haut). Les ventes sont comparées à la période précédente.
- **À traiter** : les alertes qui demandent une décision. Chaque alerte a un bouton qui mène à l'écran où agir :
  - écart d'encaissement (un chauffeur a remis moins que ce qu'il a déclaré) → **Examiner** ;
  - accord de crédit demandé → **Décider** (fiche de la commande) ;
  - créances échues (montant, nombre de sociétés, plus ancien retard) → **Voir les créances** ;
  - livrée, non encaissée (commande payable à la livraison, livrée la veille ou avant, ni encaissée ni passée en créance) → **Voir la commande** ; la commerciale l'encaisse avec le chauffeur ou la passe en créance ;
  - écart d'inventaire au-delà du seuil (1 % par défaut) → **Voir l'historique** ;
  - stock minimal atteint → **Voir le stock** ;
  - sans bouton : encaissement d'un jour précédent pas encore confirmé, matière première sous son seuil, casse de la semaine anormale par rapport à la précédente.

### Accorder ou refuser un dépassement de plafond

Quand une commande en paiement différé ferait dépasser le plafond du client, le commercial demande votre accord.

1. **Accords de crédit**, ou **Décider** depuis le tableau de bord.
2. Lire la jauge : encours actuel, montant de la commande, plafond. L'encours compte les créances du client et ses autres commandes en paiement différé déjà validées, pas encore livrées ; une ligne le détaille quand c'est le cas. Exemple : CMD-0014 porterait l'encours d'Ébène Construction à 2 600 000 pour un plafond de 2 000 000.
3. **Accorder le dépassement**, ou **Refuser** avec un motif. Le motif est obligatoire en cas de refus : le commercial le transmet au client.

Le commercial valide ensuite la commande. Vous seul pouvez accorder un dépassement (RG-15).

### Résoudre un écart d'encaissement

1. Depuis l'alerte, **Examiner** : l'écran montre ce que le chauffeur a déclaré, ce qui a été remis au bureau, et la facture.
2. Après vérification, saisir l'explication et **Marquer l'écart comme résolu**.

L'alerte disparaît. L'explication reste au journal. Une commande avec un écart ouvert ne peut pas être clôturée.

### Rapports

**Rapports** → choisir le mois (**Mois précédent** pour remonter). Le rapport montre les ventes facturées par produit et par client, les encaissements par canal, la casse et l'évolution des ventes sur 6 mois. **Télécharger le PDF** pour l'imprimer ou l'archiver, **Exporter en CSV** pour un tableur.

### Journal des actions

**Journal des actions** : qui a fait quoi, sur quel objet et quand (connexions, validations, mouvements de stock, encaissements, refus d'accès…). Filtrer par utilisateur, par action ou par période. Le journal ne se modifie pas.

## Administratrice

Écrans : Comptes et rôles, Catalogue et prix, Clients et crédit, Camions, Seuils et alertes, Journal des actions.

### Créer un compte pour un membre de l'équipe

1. **Comptes et rôles** → remplir le formulaire (prénom et nom, identifiant, rôle, téléphone, intitulé affiché) → **Créer le compte**.
2. L'écran affiche un **mot de passe provisoire**. **Copier** et le transmettre à la personne de vive voix ou par message. Il ne sera plus affiché.
3. À sa première connexion, la personne choisit son propre mot de passe.

Chaque personne a un seul rôle. Le tableau des droits, en bas de l'écran, rappelle ce que chaque rôle peut faire.

### Désactiver un compte

**Comptes et rôles** → **Désactiver**. La personne ne peut plus se connecter, mais son historique reste (exemple : Kouamé Yao, désactivé le 30/09). **Réactiver** la rend active à nouveau. Un compte n'est jamais supprimé.

### Mot de passe provisoire

**Comptes et rôles** → **Mot de passe provisoire** sur la ligne de la personne. Même déroulement qu'à la création.

### Catalogue et prix

1. **Catalogue et prix** → choisir un produit, ou en créer un.
2. Renseigner la désignation, la catégorie (brique ou pavé), les dimensions, l'unité (pièce ou m²), la quantité par palette, le prix catalogue et le seuil d'alerte.
3. **Paliers** : un prix plus bas à partir d'une quantité. Exemple : BR-15 à 300, puis 275 dès 5 000 pièces. Chaque palier doit être moins cher que le précédent.

L'unité ne peut plus changer dès qu'un produit a des mouvements de stock. Un produit qui ne se vend plus est **retiré de la vente** (désactivé), jamais supprimé. Chaque changement de prix est noté au journal.

Les **matières premières** (ciment, sable, gravier…) se déclarent sur le même écran : désignation, unité, seuil d'alerte. Leur stock bouge par les saisies du magasinier.

Les **fournisseurs** ont leur onglet sur le même écran : **Fournisseurs** → **Nouveau fournisseur** (ou **Modifier**) → nom, contact, adresse, et les matières qu'il livre (cases à cocher) → **Enregistrer le fournisseur**. Chaque changement est noté au journal.

### Clients et crédit

**Clients et crédit** → choisir un client → régler :

- le **plafond** de crédit ;
- la **remise** (en %), appliquée après le palier ;
- le **paiement différé** (oui ou non) et son **délai** (30 jours par défaut).

**Enregistrer le crédit**. Un client sans paiement différé paie toujours à la livraison.

### Camions

**Camions** → immatriculation (`AB-1234-CI`), capacité en palettes (12 par défaut), disponibilité. Un camion indisponible (vidange, panne) reçoit une date de retour et un motif : la planification le refuse d'ici là.

### Seuils et alertes

**Seuils et alertes** : validité des devis (15 jours), seuil d'écart d'inventaire (1 %), capacité proposée pour un nouveau camion (12 palettes), délai de paiement proposé pour un nouveau client (30 jours), retard à partir duquel une créance passe en rouge (15 jours), validité d'un lien d'invitation au portail (7 jours, de 1 à 30 ; les liens déjà envoyés gardent leur durée). **Enregistrer les paramètres**.

## Commerciale

Écrans : Commandes, Devis, Clients, Livraisons, Encaissements, Créances.

### Clients

- **Clients** → **Nouveau client** : nom ou raison sociale, type (particulier ou société), contact, adresse de chantier → **Créer le client**.
- **Inviter sur le portail** (depuis la fiche, ou **Clients** → **Inviter un client**) → **Créer le lien** → **Copier le lien**, puis l'envoyer au client par WhatsApp ou email. Le lien est personnel et expire.
- Quand le client a créé son compte, il apparaît « À valider ». Ouvrir sa fiche → **Valider le compte**. Avant cela, il voit le catalogue mais ne peut pas commander.
- Un client a oublié son mot de passe : fiche → **Donner un mot de passe provisoire**.

### Saisir une commande (bureau, WhatsApp, email, téléphone)

1. **Commandes** → **Nouvelle commande**.
2. Choisir le client, le canal, les produits et les quantités. Le prix se calcule pendant la saisie : prix catalogue, puis palier, puis remise du client. Le détail s'affiche sous chaque ligne.
3. Choisir la réception (livraison ou retrait au dépôt), la date souhaitée et le paiement (à la livraison, ou différé si le client y a droit). Pour un retrait au dépôt, « à la livraison » veut dire au retrait, au bureau : la fiche l'affiche ainsi.
4. **Enregistrer la commande** : elle est « En attente ».

Les commandes passées par les clients sur le portail arrivent dans la même liste, « En attente ».

### Valider, refuser, annuler

Sur la fiche d'une commande en attente, l'application contrôle le stock disponible et, en paiement différé, le plafond du client :

- tout va bien → **Valider la commande** : le stock est réservé ;
- le plafond serait dépassé → **Demander l'accord du gérant**, ou **Ou passer en paiement à la livraison et valider** si le client accepte de payer à la livraison. L'encours compte aussi les commandes différées déjà validées, pas encore livrées : plusieurs petites commandes ne passent pas l'une après l'autre sous le plafond ;
- la commande ne peut pas être servie → **Refuser la commande** avec un motif.

Une commande validée peut être **annulée** tant que rien n'est chargé (avant « En préparation ») : la réservation est libérée. Une commande livrée et réglée se **clôture**.

Étapes d'une commande : En attente → Validée → En préparation → En livraison → Livrée (ou Livrée partiellement) → Clôturée. Ou bien : Annulée.

### Devis

1. **Devis** → **Établir un devis** : client et produits, aux prix du jour → **Établir le devis**.
2. **Télécharger le PDF** pour l'envoyer au client.
3. Le client accepte avant la fin de la validité (15 jours) → **Transformer en commande** : la commande reprend les prix du devis.
4. Le devis a expiré → **Rééditer au prix courant** : un nouveau devis est établi aux prix du jour. Un devis peut être réédité plusieurs fois (**Rééditer à nouveau**) ; sa fiche liste les devis déjà établis à partir de lui.

### Planifier une livraison

1. **Livraisons** → section « À planifier » → **Planifier** sur la commande.
2. Choisir le jour, l'heure prévue, le camion et le chauffeur → **Planifier**.

L'écran « Camions et tournées » montre la charge de chaque camion en palettes. Un camion plein ou indisponible est refusé.

Une commande déjà chargée par le magasinier, en tout ou partie, se planifie aussi : la livraison porte toujours toute la commande. Si tout est déjà chargé, la livraison part directement « En cours ».

**Commande plus grosse qu'un camion (plusieurs tours).** La liste l'annonce : « 13 palettes : plus qu'un camion. Il faudra deux camions ou deux tours. » Sur **Planifier**, l'encadré « Quantités de ce tour » est pré-rempli pour remplir le camion en palettes pleines (CMD-0014 : 120 m² PV-AB et 2 000 BR-20). Ajuster si besoin → **Planifier**. La commande reste dans « À planifier » avec « Reste à planifier : 1 000 BR-20 » : planifier le tour suivant de la même façon, sur un autre camion ou un autre jour. **Répartir en plusieurs tours** ouvre la même saisie pour n'importe quelle commande. La facture et le paiement à la livraison suivent le dernier tour, pour toute la commande.

### Paiement d'un retrait au dépôt

Une commande « Retrait au dépôt » est remise au client par le magasinier, qui fait signer. La facture est alors émise. Si le client paie au retrait, sur la fiche de la commande : **Paiement au bureau** → montant, moyen (espèces, Wave, Orange Money ou virement), référence pour Wave et Orange Money → **Enregistrer le paiement**. Une fois la facture payée, **Clôturer la commande**. En paiement différé, la facture suit les **Créances**, comme une livraison.

### Rapprocher les encaissements (fin de journée)

1. **Encaissements** : pour chaque chauffeur, la liste de ce qu'il a déclaré encaisser (espèces, Wave, Orange Money).
2. Pour chaque ligne, saisir le **montant remis** au bureau, puis **Confirmer**.
3. Sans écart, la facture passe « Payée » et la commande payée à la livraison est clôturée. Avec un écart, il est enregistré et le gérant est alerté.
4. Si le client n'a payé qu'une partie à la livraison, le reste devient une créance, à échéance le jour de la livraison. Elle s'affiche dans **Créances**, où le reste s'enregistre comme un paiement. La commande se clôture alors avec **Clôturer la commande**.
5. **Livrées, non encaissées** : les commandes payables à la livraison, livrées un jour précédent, pour lesquelles le chauffeur n'a rien saisi. Si le client a payé, le chauffeur saisit l'encaissement depuis son téléphone (pendant 7 jours). S'il n'a pas payé, **Passer en créance** : le dû rejoint les **Créances**, à relancer, et le chauffeur ne peut plus l'encaisser.

Exemple du 5 novembre : Koné Ibrahim a déclaré 738 000 en Wave et 202 500 en espèces, soit 940 500.

### Créances et relances

- **Créances** : le total échu et à échoir, puis la **liste de relance**, triée par retard (orange avant 15 jours, rouge au-delà).
- Choisir un client : sa chronologie (livraisons, relances, paiements) et ses factures ouvertes.
- **Enregistrer un paiement** : facture, montant reçu (total ou partiel), moyen et référence → **Enregistrer le paiement**. Le reste dû se met à jour.
- **Noter une relance** : facture, canal (WhatsApp, appel, SMS, visite) et résultat → **Noter la relance**.
- **Exporter la liste de relance** au format CSV, pour un tableur.

## Magasinier

Écrans : Stock, Production et casse, Inventaire tournant, Sorties. Seul le magasinier modifie le stock.

### Lire le stock

**Stock** : pour chaque produit, le **physique** (ce qui est dans le dépôt), le **réservé** (promis aux commandes validées) et le **disponible** (physique moins réservé). Un produit sous son seuil est signalé. Cliquer sur un produit pour voir l'historique de ses mouvements.

### Enregistrer une production

**Production et casse** → « Enregistrer une production » : produit, quantité produite, dont cassées (avec le motif) → **Enregistrer la production**. Seules les pièces conformes entrent en stock ; les cassées sont notées comme casse de production.

### Déclarer une casse

**Production et casse** → « Déclarer une casse hors production » : lieu (stockage ou chargement), produit, quantité, motif → **Déclarer la casse**. Elle sort du stock.

La casse pendant le transport ne se déclare pas ici : le chauffeur la note à la livraison.

### Matières premières

**Production et casse** → « Matières premières » : matière, mouvement (entrée à la livraison d'un fournisseur, ou consommation), quantité, motif → **Enregistrer le mouvement**. Une alerte part quand une matière passe sous son seuil.

### Sortie au chargement

1. **Sorties** → « Commandes à charger » : choisir la commande.
2. Saisir les quantités réellement chargées → **Enregistrer la sortie**.

On ne charge jamais plus que commandé. Quand tout est chargé, la commande passe « En livraison » et le chauffeur peut la confirmer. Un chargement partiel laisse la commande « En préparation ». Une commande chargée avant d'être planifiée reste à planifier par la commerciale : sa livraison emportera tout ce qui est chargé.

Commande livrée en plusieurs tours : l'écran l'indique (« chargez celui du vendredi 6 sur AB-5678-CI ») et pré-remplit les quantités de ce tour. Le camion du tour peut partir dès que ses quantités sont sorties.

### Remettre un retrait au client

1. **Sorties** → « À remettre au client » : les commandes en retrait au dépôt entièrement sorties du stock → **Remettre**.
2. Nom de la personne qui emporte la commande, puis signature au doigt (ou photo du bon signé) → **Remettre au client**.

La commande passe « Livrée » et la facture est émise. Le paiement se règle au bureau, auprès de la commerciale.

### Sur le téléphone

Sur un téléphone, la barre du bas (Stock, Inventaire, Production, Sorties) remplace le menu de gauche.

### Inventaire tournant (sur le téléphone)

1. **Inventaire tournant** : l'écran propose le prochain produit à compter et affiche le stock théorique.
2. Saisir la quantité comptée. S'il y a un écart, choisir une justification (casse non déclarée, erreur de saisie…) et ajouter un commentaire si besoin.
3. **Valider le comptage** : un ajustement de stock est créé. Au-delà du seuil (1 %), le gérant est alerté.

Exemple : BR-PL compté 2 260 pour 2 300 théoriques, écart de −40 (−1,7 %). Un comptage garde son heure : une sortie faite entre le comptage et sa validation ne fausse pas l'écart.

### Sans réseau

Les sorties et les casses se saisissent aussi sans réseau, depuis le téléphone (voir « Travailler sans réseau » plus bas).

## Chauffeur

Écrans (sur le téléphone) : Tournée du jour, Encaissements, Profil.

### Avant de partir

Ouvrir la **Tournée du jour** au dépôt, avec le réseau. Le téléphone garde alors la tournée et les pages de confirmation pour la route.

La tournée liste les livraisons dans l'ordre : client, adresse, contact, produits, palettes, montant à encaisser.

### Confirmer une livraison

1. Sur la livraison : **Arrivé, confirmer la livraison**.
2. **Quantité livrée** : elle est pré-remplie avec la quantité chargée. Si la quantité livrée est différente, l'ajuster avec − et +, puis choisir le motif de l'écart : « Casse pendant le transport » ou « Refusé par le client, retour au dépôt ».
3. **Preuve de réception** : nom de la personne qui réceptionne (120 caractères au plus), puis signature au doigt dans le cadre (**Effacer** pour recommencer), ou photo du bon signé. La photo est réduite sur le téléphone avant l'envoi ; seule une vraie photo (JPEG ou PNG) est acceptée.
4. **Encaissement** (commande payée à la livraison) : le montant est calculé sur les quantités livrées. Choisir espèces, Wave ou Orange Money. Pour Wave et Orange Money, la référence de la transaction est obligatoire. Le montant ne peut pas dépasser le dû : si le client donne plus, rendez la monnaie. S'il paie moins, saisissez ce qu'il a donné ; le bureau suivra le reste.
5. **Confirmer la livraison**. La facture est émise automatiquement.

Commande livrée en plusieurs tours : un tour qui n'est pas le dernier n'encaisse rien (« le paiement se fait à la dernière »). Le dernier tour encaisse toute la commande, y compris ce que les tours précédents ont livré ; l'écran l'indique sous le montant.

Exemple : CMD-0012, 2 460 BR-15 livrées sur 2 500 (40 cassées en transport), signé par Yao Konan, 738 000 en Wave, référence `WV-58A21K`.

### Signaler un incident

Sur la livraison : **Signaler un incident** → client absent, retard, chantier inaccessible, ou autre (à décrire) → **Signaler l'incident**. La livraison reste ouverte ; le bureau voit l'incident sur la commande et au planning.

### Encaissements du jour

**Encaissements** : ce que vous avez encaissé aujourd'hui, dont les espèces à remettre au bureau. Si un encaissement n'a pas été saisi à la livraison, le choisir ici et **Enregistrer l'encaissement**, de préférence le jour même. Une livraison oubliée reste proposée 7 jours (« Livrée le 05/11 »), sauf si la commerciale a passé le dû en créance. Une livraison s'encaisse une seule fois, par son chauffeur. Les espèces sont confirmées par la commerciale en fin de journée.

### Profil

**Profil** : votre camion, **Changer mon mot de passe**, **Se déconnecter**.

## Travailler sans réseau (chauffeur et magasinier)

L'indicateur en haut de l'écran donne l'état du réseau :

| Indicateur | Signification |
| --- | --- |
| Synchronisé | Tout est envoyé. |
| Hors ligne | Pas de réseau. Les saisies sont gardées sur le téléphone. |
| Hors ligne · en attente (avec un nombre) | Saisies gardées, en attente du réseau. |
| Réseau instable · en attente (avec un nombre) | Le téléphone a du réseau, mais le serveur ne répond pas (Wi-Fi sans Internet, réseau très faible). Les saisies sont gardées et repartent seules, toutes les 15 secondes environ. |
| Synchronisation… | Envoi en cours. |
| Reconnectez-vous pour envoyer | La session a expiré : se reconnecter, les saisies partent ensuite. |

Ce qui se fait sans réseau : confirmer une livraison, encaisser, signaler un incident (chauffeur) ; sortie au chargement et casse (magasinier).

- Sans réseau, faites la saisie normalement : elle est gardée sur le téléphone avec son heure.
- Au retour du réseau, les saisies partent toutes seules, dans l'ordre. Une saisie envoyée deux fois n'est enregistrée qu'une fois.
- Avec un réseau faible, le téléphone se croit en ligne : la saisie part, et si le serveur ne répond pas dans les 30 secondes, elle est gardée comme sans réseau. Elle ne sera jamais enregistrée deux fois, même si le serveur l'avait déjà reçue.
- Si une saisie est refusée par une règle (par exemple une sortie plus grande que ce qui reste à charger, ou un nom trop long), un message l'indique à la prochaine ouverture : il faut la refaire, corrigée.
- Si le serveur échoue trois fois sur la même saisie, elle est mise de côté, gardée sur le téléphone, dans l'encadré « Saisie à revoir avec le bureau » ; les saisies suivantes partent quand même. Une fois le problème réglé par le bureau, **Réessayer** la renvoie. **Retirer** l'efface du téléphone, après confirmation.
- En ligne, si le serveur répond par une erreur, la page l'indique (« la saisie n'est pas enregistrée ») et le formulaire reste rempli : réessayez un peu plus tard.
- Ne videz pas les données du navigateur tant que l'indicateur n'affiche pas « Synchronisé ».

## Client (portail)

Le portail s'ouvre sur le téléphone ou l'ordinateur. Il est privé : on n'y accède que par le lien envoyé par AYKAN.

### Créer son compte

1. Ouvrir le lien reçu de votre commercial. S'il a expiré, demandez-en un nouveau.
2. Remplir le formulaire, choisir un mot de passe, et accepter le traitement de vos données (loi ivoirienne n° 2013-450) → **Créer mon compte**.
3. Votre commercial valide le compte. En attendant, vous pouvez consulter le catalogue, mais pas commander.

### Commander

1. **Catalogue** : prix et disponibilité de chaque produit. Choisir la quantité avec − et + ; le prix par palier s'applique tout seul.
2. **Voir ma commande** : vérifier les produits.
3. **Réception** : livraison (adresse du chantier) ou retrait au dépôt, et date souhaitée. AYKAN confirme la date en planifiant la livraison.
4. **Paiement** : à la livraison (espèces, Wave ou Orange Money, remis au chauffeur), ou différé si votre société y a droit.
5. **Envoyer ma commande**. Elle est « En attente » jusqu'à sa validation par AYKAN.

### Suivre ses commandes

**Suivi** : l'étape de chaque commande (en attente, validée, en préparation, en livraison, livrée), la date de livraison prévue ou le chauffeur en route, et les commandes déjà livrées.

### Factures

**Factures** : chaque facture avec son montant, ce qui est réglé, le reste dû et l'échéance. **Télécharger le PDF**. Le portail ne prend aucun paiement en ligne : la rubrique « Comment régler » rappelle comment payer (Wave ou Orange Money avec le numéro de facture en motif, ou espèces au bureau).

### Mon compte

**Mon compte** : vos coordonnées, votre adresse de livraison, votre mode de paiement, et ce qu'AYKAN conserve sur vous (nom, contacts, adresses, pendant 5 ans). **Modifier mon contact et mon adresse** pour les corriger vous-même → **Enregistrer**. Pour changer le nom du compte, ou faire supprimer vos données, demandez à votre commercial. **Changer mon mot de passe**, **Se déconnecter**.

## Problèmes fréquents

| Problème | Solution |
| --- | --- |
| « Accès refusé » sur un écran | L'écran n'est pas dans votre rôle. Si vous en avez besoin, voyez l'administratrice. |
| La commande ne se valide pas : stock insuffisant | Le disponible ne couvre pas la commande. Attendre une production, ou ajuster les quantités avec le client. |
| La commande ne se valide pas : plafond dépassé | Demander l'accord du gérant, ou passer la commande en paiement à la livraison. |
| Le chauffeur ne peut pas confirmer la livraison | La commande n'a pas encore été chargée : le magasinier doit enregistrer la sortie. |
| Wave ou Orange Money refusé à la livraison | La référence de la transaction manque. |
| Un écart d'inventaire est refusé | Choisir une justification : un écart doit toujours être expliqué. |
| Une saisie hors ligne reste « en attente » | Vérifier le réseau, puis rouvrir la tournée. Si l'indicateur demande de se reconnecter, le faire. |
| « Réseau instable · en attente » | Rien à refaire : la saisie est gardée. Elle part seule dès que le serveur répond. Ne pas la ressaisir. |
| Le lien d'invitation « ne fonctionne plus » | Il a expiré ou a déjà servi. Le commercial en crée un nouveau. |
