# Scénario de démonstration : la journée du jeudi 5 novembre 2026

Ce scénario sert à la soutenance. Il part de l'état de 10:42 du jeu de démonstration (`donnees/jeu-de-demonstration.md`) et joue la suite de la journée en direct. Chaque chiffre annoncé ici est vérifié par le test `apps/dashboard/tests/test_scenario_demonstration.py`, qui joue la même journée dans le même ordre. La livraison hors ligne est vérifiée dans Chrome par `apps/deliveries/tests/test_e2e_hors_ligne.py`.

Durée : 20 à 25 minutes, questions comprises.

## Préparation (la veille, puis 10 minutes avant)

1. Vérifier `.env` : `AYKAN_INSTANT_DEMO=2026-11-05T10:42` et `DEMO_PASSWORD` renseigné.
2. Recharger les données et lancer le serveur **sans rechargement automatique** :

```bash
source .venv/bin/activate
```

```bash
python manage.py seed_demo
```

```bash
python manage.py runserver --noreload
```

L'horloge de démonstration démarre à 10:42 au lancement du serveur, puis avance normalement. Un redémarrage la remet à 10:42 alors que les saisies déjà faites gardent leur heure. C'est pourquoi on lance le serveur avec `--noreload`, et on ne le relance pas pendant la démonstration. Pour recommencer : `seed_demo`, puis relancer le serveur.

3. Ouvrir Chrome sur `http://localhost:8000` (le service worker n'est actif qu'en HTTPS ou sur `localhost`) :
   - une fenêtre « bureau » en 1 440 px ;
   - une fenêtre « terrain » en 390 px (outils de développement, mode appareil), pour le chauffeur, le magasinier et le portail.
   - ou un onglet par rôle, connecté une fois pour toutes : `http://gerant.localhost:8000`, `http://commerciale.localhost:8000`, `http://chauffeur.localhost:8000`, `http://client.localhost:8000`… Chaque nom garde sa propre session, car les cookies dépendent du nom et non du port ; Chrome traite ces noms comme `localhost`, et le service worker y fonctionne. On passe d'un rôle à l'autre sans se déconnecter.
   - ou un vrai téléphone, sur le même Wi-Fi : lancer `python manage.py servir_https` au lieu de `runserver` (voir le README, « Essayer sur un vrai téléphone »), puis ouvrir l'adresse `https://…:8443` affichée, sur le téléphone comme dans la fenêtre bureau. Le téléphone doit avoir installé l'autorité locale la veille ; à 11:05, on coupe le réseau en mode avion.
4. Dans la fenêtre terrain, se connecter en `i.kone` et ouvrir la **Tournée du jour** une première fois, réseau actif : le service worker garde la tournée et les pages de confirmation pour la coupure de 11:05.
5. La veille, lancer toute la suite de tests : `pytest` (900 tests, environ six minutes). Pendant la démonstration, si on vous le demande, lancer seulement le test qui rejoue toute cette journée et vérifie ses chiffres, en quelques secondes : `pytest apps/dashboard/tests/test_scenario_demonstration.py`.

Tous les comptes ont le mot de passe `DEMO_PASSWORD`. Il suffit de se déconnecter et de se reconnecter avec l'identifiant suivant, ou d'ouvrir chaque rôle dans son onglet (point 3) ; chaque rôle arrive sur son propre écran.

| Qui | Identifiant | Fenêtre |
| --- | --- | --- |
| Serge Aka, gérant | `s.aka` | bureau |
| Awa Coulibaly, administratrice | `a.coulibaly` | bureau |
| Marie Kouassi, commerciale | `m.kouassi` | bureau |
| Paul N'Guessan, magasinier | `p.nguessan` | terrain (inventaire) et bureau (sorties) |
| Koné Ibrahim, chauffeur | `i.kone` | terrain |
| Kouadio Bâtiment, client | `kouadio.batiment` | terrain (portail) |

## Déroulé

### 1. 10:42, le gérant ouvre sa journée (3 minutes)

`s.aka` → **Tableau de bord**.

- Quatre alertes « À traiter » : l'écart d'encaissement de CMD-0009 (450 000 déclarés, 400 000 remis), l'accord de crédit demandé pour CMD-0014 (encours d'Ébène porté à 2 600 000 pour un plafond de 2 000 000), les créances échues (2 398 000 chez 3 sociétés, 24 jours de retard chez Promotion Riviera Sud), le stock minimal de BR-PL (1 850 disponibles pour un seuil de 2 000).
- **Créances** : 2 398 000 échus chez 3 sociétés, 918 800 à échoir. FAC-0087 est la plus ancienne (24 jours de retard).
- **Stock** : physique, réservé et disponible par produit. Le disponible n'est jamais saisi : il est calculé à partir des mouvements (RG-01).

À dire : le gérant voit l'essentiel sans rien saisir ; chaque alerte mène à l'écran où l'on agit.

### 2. Le calcul d'un prix (2 minutes)

`m.kouassi` → **Devis** → DEV-0008 (Promotion Riviera Sud).

- Le détail montre l'ordre de calcul de RG-21 : prix catalogue, puis palier de quantité, puis remise du client. Pour DEV-0008 : 3 425 000 au catalogue, −162 500 de paliers, −130 500 de remise, soit 3 132 000.
- Facultatif : **Commandes** → **Nouvelle commande** pour Promotion Riviera Sud, 150 m² de PV-AB. L'aperçu se met à jour pendant la saisie (6 500 → 6 250 → 6 000, soit 900 000). Quitter sans enregistrer pour garder les numéros du scénario.

### 3. 11:05, livraison de CMD-0012 sans réseau (4 minutes)

Fenêtre terrain, `i.kone` → **Tournée du jour**.

1. Couper le réseau : outils de développement → onglet Réseau → « Offline ». L'indicateur passe à « Hors ligne ».
2. Ouvrir CMD-0012 (Groupe Lagune BTP, 2 500 BR-15). La page vient du cache.
3. Saisir 2 460 livrées et le motif « Casse pendant le transport » ; réceptionnaire « Yao Konan » ; signer dans le cadre ; encaissement Wave de 738 000 (calculé), référence `WV-58A21K`.
4. **Confirmer la livraison** : retour à la tournée, la livraison porte « Saisie gardée sur le téléphone, en attente d'envoi », l'indicateur affiche 1 saisie en attente.
5. Rétablir le réseau. La saisie part toute seule ; l'indicateur passe à « Synchronisé ».

Ce qu'on montre ensuite, côté bureau (`m.kouassi`) :

- **Commandes** → CMD-0012 : livrée partiellement, réceptionnée par Yao Konan, signature, facture **FAC-0101** de 738 000.
- La livraison porte l'heure de la saisie, pas celle du retour du réseau.
- **Stock** : BR-15 reste à 5 380. Les 40 briques cassées en transport sont un écart de livraison, pas une sortie (RG-06).

À dire : la saisie porte un identifiant créé sur le téléphone (`uuid_client`). Si l'envoi est coupé et recommencé, le serveur reconnaît la saisie et ne crée ni deuxième encaissement ni deuxième facture.

### 4. 11:15, l'inventaire de BR-PL (2 minutes)

Fenêtre terrain, `p.nguessan` → **Inventaire tournant**.

- BR-15 et BR-20 sont déjà comptés sans écart. BR-PL a été compté à 08:15 : 2 260 pour 2 300 théoriques, justification « Casse non déclarée ».
- **Valider le comptage** : écart de −40, soit −1,7 %. Un ajustement de stock est créé ; au-delà du seuil de 1 %, le gérant reçoit une alerte « Écart d'inventaire » (RG-08).

L'écart se mesure sur le stock à l'heure du comptage : si CMD-0013 était chargée avant la validation, l'écart resterait −40 (décision Q50).

### 5. 11:30, l'accord de crédit de CMD-0014 (3 minutes)

1. `s.aka` → **Accords de crédit** → CMD-0014 (Ébène Construction, 1 950 000). L'écran montre l'encours (650 000), la commande et le plafond (2 000 000) : l'encours passerait à 2 600 000, soit 600 000 au-delà. **Accorder le dépassement**, avec un motif court.
2. `m.kouassi` → **Commandes** → CMD-0014 → **Valider la commande**. Le stock est réservé : 3 000 BR-20 et 120 m² de PV-AB.
3. **Stock** : BR-20 passe à 2 600 disponibles, sous son seuil de 5 000 : nouvelle alerte de stock minimal.
4. (Facultatif, 2 minutes) `m.kouassi` → **Livraisons** : CMD-0014 annonce « 13 palettes : plus qu'un camion ». **Planifier** : « Quantités de ce tour » propose 120 m² PV-AB et 2 000 BR-20 (12 palettes). Garder samedi 7 et AB-1234-CI proposés → **Planifier**. La commande reste avec « Reste à planifier : 1 000 BR-20 » ; **Planifier** à nouveau : le tour suivant est proposé sur AB-5678-CI, avec Traoré Moussa → **Planifier**. Au planning, les deux livraisons portent « tour 1 » et « tour 2 ».

À dire : seul le gérant peut accorder un dépassement (RG-15, RG-22). Le commercial ne voit pas le bouton, et un lien direct vers l'action est refusé et noté au journal.

### 6. 11:40, le compte de SCI Les Palmiers (1 minute)

`m.kouassi` → **Clients** → SCI Les Palmiers (« À valider », compte créé à 09:31 par le lien d'invitation) → **Valider le compte**. Le client peut désormais commander sur le portail (RG-18). Le plafond et le paiement différé restent à fixer par l'administratrice dans **Clients et crédit**.

### 7. 13:00 puis 13:40, CMD-0013 (3 minutes)

1. `p.nguessan` (bureau) → **Sorties** → CMD-0013 : 450 BR-PL → **Enregistrer la sortie**. La commande passe « En livraison » et la réservation est libérée.
2. `i.kone` (terrain, réseau actif) → **Tournée du jour** → CMD-0013 → 450 livrées, réceptionnaire « Aya Koffi », signature, 202 500 en espèces → **Confirmer la livraison**. Facture **FAC-0102**.
3. **Stock** : BR-PL à 1 810 (2 300 − 40 − 450), toujours sous le seuil.

### 8. Fin de journée, le rapprochement (2 minutes)

`m.kouassi` → **Encaissements**.

- Koné Ibrahim : 738 000 en Wave et 202 500 en espèces, soit **940 500**.
- Saisir le montant remis pour chaque ligne → **Confirmer**. Sans écart, les factures FAC-0101 et FAC-0102 passent « Payée » et CMD-0013 est clôturée.
- Pour montrer RG-16 (facultatif, à faire en dernier) : un montant remis inférieur au déclaré crée un écart, et le gérant est alerté.

### 9. Le gérant résout l'écart de CMD-0009 (1 minute)

`s.aka` → **Tableau de bord** → alerte « Écart d'encaissement » → saisir l'explication → **Marquer l'écart comme résolu**. L'alerte disparaît ; l'explication reste au journal.

État du tableau de bord en fin de scénario :

| Indicateur | Valeur |
| --- | --- |
| Ventes du jour | 1 209 300 (FAC-0100, FAC-0101, FAC-0102) |
| Alertes | écart d'inventaire BR-PL, stock minimal BR-PL (1 810), stock minimal BR-20 (2 600) |
| Créances | inchangées : 2 398 000 échus, 918 800 à échoir (CMD-0012 et CMD-0013 sont payées à la livraison) |

### 10. Les documents (2 minutes)

- CMD-0012 → **Documents** : bon de commande, facture FAC-0101 et bon de livraison en PDF.
- **Devis** → DEV-0008 → **Télécharger le PDF**.
- `s.aka` → **Rapports** → octobre 2026 → **Télécharger le PDF** (ventes par produit et par client, encaissements par canal, casse, évolution sur 6 mois), ou **Exporter en CSV**.

Les PDF reprennent la typographie de l'écran : espaces fines dans les montants, références insécables, police Inter.

### 11. Le portail client (2 minutes)

Fenêtre terrain, `kouadio.batiment`.

- **Catalogue** : prix et disponibilité ; ajout au panier.
- **Suivi** : CMD-0010 en préparation, livraison vendredi 6 ; CMD-0016 en attente.
- **Factures** : FAC-0091, partiellement payée (250 000 réglés sur 1 000 000), en PDF.

À dire : le portail est privé (`noindex`, accès sur invitation signée et limitée dans le temps). Un client ne voit que ses propres commandes et factures.

### 12. Sécurité et traçabilité (2 minutes)

- `s.aka` → **Journal des actions** : chaque geste de la démonstration y figure (qui, quoi, objet, heure). Filtrer par action ou par utilisateur.
- Un chauffeur qui tape `/tableau-de-bord/` reçoit un refus, et ce refus est noté au journal (RG-22).
- `y.kouame` ne peut plus se connecter : son compte est désactivé, pas supprimé, et son historique reste.
- Rien ne s'efface : mouvements de stock, encaissements, factures et journal sont en lecture seule, y compris dans l'administration Django (RG-07).

### Compléments, si le jury le demande

- **Retrait au dépôt (Q70).** `m.kouassi` → **Nouvelle commande** : un client, « Retrait au dépôt », 500 BR-20 → **Valider**. `p.nguessan` → **Sorties** → la commande → **Enregistrer la sortie**, puis « À remettre au client » → **Remettre** → nom, signature → **Remettre au client** : la commande est livrée et facturée. `m.kouassi` → fiche de la commande → **Paiement au bureau** → **Enregistrer le paiement** → **Clôturer la commande**.
- **Fournisseurs (F-12).** `a.coulibaly` → **Catalogue et prix** → **Matières premières** → **Nouvelle matière** (Ciment, sac de 50 kg, seuil 40), puis **Fournisseurs** → **Nouveau fournisseur** : le changement apparaît au **Journal** du gérant.
- **Profil du client (F-34).** Sur le portail, **Mon compte** → **Modifier mon contact et mon adresse**.
- **Magasinier sur téléphone (Q56).** Ouvrir **Stock** en `p.nguessan` dans une fenêtre de 390 px : la barre du bas remplace le menu.

## Si quelque chose ne se passe pas comme prévu

| Situation | Que faire |
| --- | --- |
| La tournée ne s'ouvre pas hors ligne | La page n'a pas été ouverte une première fois avec le réseau. Rétablir le réseau, recharger la tournée, recommencer l'étape 3. |
| La saisie hors ligne reste « en attente » | Vérifier que le réseau est rétabli (onglet Réseau sur « No throttling »). Recharger la tournée : l'envoi repart. |
| « Réseau instable · en attente » | Le navigateur a du réseau mais le serveur ne répond pas (`runserver` arrêté ?). Le relancer : la saisie part seule dans les 15 secondes. |
| « Reconnectez-vous pour envoyer » | La session a expiré (30 minutes d'inactivité). Se reconnecter en `i.kone` : la file part à l'ouverture de la tournée. |
| L'heure affichée repart à 10:42 | Le serveur a redémarré. Pour une démonstration propre : `seed_demo`, puis `runserver --noreload`. |
| Le jury veut voir le hors ligne sans manipulation | Lancer l'essai automatique dans Chrome : `pytest -m e2e -o addopts="--reuse-db" apps/deliveries/tests/test_e2e_hors_ligne.py`. Pour le réseau faible (serveur injoignable, réponse perdue) : `apps/deliveries/tests/test_e2e_reseau_faible.py`. |

## Questions probables

- **Pourquoi le stock disponible n'est-il pas une colonne ?** Il est recalculé à partir des mouvements et des commandes validées (RG-01) : il ne peut pas diverger de l'historique.
- **Que se passe-t-il si deux personnes valident en même temps ?** Validation, sortie et numérotation se font sous verrou de ligne en base, dans une transaction. Les numéros de facture n'ont ni trou ni doublon (RG-23).
- **Pourquoi Django REST Framework pour le hors ligne seulement ?** Le reste est rendu par le serveur avec HTMX ; seules les saisies du terrain ont besoin d'une API JSON rejouable.
- **Comment sait-on qu'une règle est testée ?** `docs/TRACABILITE.md` relie chaque règle, besoin et exigence à ses écrans et à ses tests. On le régénère avec `python manage.py tracabilite`.
- **Et les sauvegardes ?** `python manage.py sauvegarder` chaque nuit (launchd ou cron), rotation sur 30 copies, `python manage.py restaurer` vers une base de contrôle (NF-08).
