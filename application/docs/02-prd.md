# PRD — Application de gestion AYKAN SARL-U

2026-11-21 · Rédigé par Davyna Nekpadro

> Document d'exigences produit (Product Requirements Document). Il traduit le **Cahier des charges v2.1** en vision produit, user stories priorisées et critères d'acceptation, pour piloter le développement de la V1. Entreprise AYKAN SARL-U — distribution de briques et pavés, Abidjan.

## 1. Résumé exécutif

**En une phrase.** AYKAN Gestion est une application privée qui centralise la production, le stock, les commandes, les livraisons et les encaissements d'AYKAN SARL-U, et offre à ses clients un portail pour commander et suivre leurs commandes.

**Le problème.** L'activité est gérée à la main (WhatsApp, email, papier, cahier). Le stock n'est pas tracé, les encaissements à la livraison et les créances des sociétés sont difficiles à contrôler. Il en résulte des écarts de stock inexpliqués, des pertes, des commandes oubliées et une dépendance forte à une seule personne.

**La solution.** Un espace interne par rôle (gérant, commercial, magasinier, chauffeur) et un portail client, avec traçabilité complète des mouvements de stock, réservation automatique à la validation, contrôle des encaissements par rapprochement quotidien et suivi des créances.

**La proposition de valeur.** Moins d'écarts et de pertes, des commandes centralisées et tracées, une visibilité en temps réel pour le gérant, et une meilleure expérience pour les clients.

**Périmètre de la V1.** Les besoins prioritaires (Must) : authentification et rôles, catalogue, production et stock, commandes (interne et portail), livraisons, enregistrement des paiements et tableau de bord. Hors V1 : paiement en ligne, multi-dépôt, application mobile native et notifications automatiques.

## 2. Problème et opportunité

Le fonctionnement manuel actuel coûte à AYKAN de l'argent (pertes de stock, impayés), du temps (ressaisies, relances) et de la fiabilité (informations éparpillées, dépendance à une personne). Chaque douleur ci-dessous est reprise du cahier des charges et rattachée à qui la subit.

| Douleur | Qui la subit | Conséquence | Réf. |
| --- | --- | --- | --- |
| Stock non tracé | Magasinier, gérant | Écarts inexpliqués, impossible de situer une perte | P-01, P-05 |
| Commandes sur papier et multi-canal | Commercial | Commandes perdues, doublons, rien de centralisé | P-02, P-03 |
| Pas de visibilité pour le client | Clients | Attente, relances, dépendance au commercial | P-04 |
| Paiements et créances mal suivis | Commercial, gérant | Créances oubliées, impayés | P-06 |
| Encaissements à la livraison non contrôlés | Gérant | Écart entre encaissé et remis | P-07 |
| Pas de tableau de bord | Gérant | Pilotage à l'aveugle | P-08 |
| Information concentrée sur une personne | Entreprise | Activité bloquée en cas d'absence | P-09 |

**Coût du statu quo.** Les pertes de stock et les impayés réduisent directement la marge ; le temps passé en ressaisies et relances n'est pas consacré à vendre ; une seule absence peut arrêter la prise de commande.

**Pourquoi maintenant.** La demande en matériaux est soutenue à Abidjan : structurer l'activité maintenant permet d'absorber la croissance sans multiplier les erreurs, et de professionnaliser la relation client face à la concurrence.

## 3. Objectifs produit et indicateurs de succès

Le succès se mesure à la fiabilité retrouvée et au contrôle repris sur le stock, la caisse et les créances. Chaque objectif a une métrique, une cible et un moyen de mesure déjà présent dans l'application.

| Objectif | Métrique | Cible | Comment mesurer |
| --- | --- | --- | --- |
| Tracer le stock | Part des mouvements enregistrés ; écart d'inventaire | 100 % des mouvements ; écart < 2 % | Journal des mouvements, rapports d'inventaire |
| Accélérer le traitement | Délai réception → validation d'une commande | < 1 h (heures ouvrées) | Horodatage des commandes |
| Contrôler la caisse | Écart d'encaissement non justifié | 0 écart non expliqué | Rapprochement quotidien (RG-16) |
| Maîtriser les créances | Part des créances échues ; délai moyen de recouvrement | Créances échues < 10 % ; délai en baisse | Suivi des créances (F-45) |
| Réduire les pertes | Casse non enregistrée | Proche de 0 (toute casse déclarée) | Déclarations de casse vs inventaire |
| Développer le portail | Part des commandes passées via le portail | > 40 % à 3 mois | Source de la commande |
| Fiabilité technique | Disponibilité | 99 % | Supervision de l'hébergeur |
| Réduire la dépendance | Personnes capables de traiter une commande | ≥ 3 | Rôles actifs |

Les cibles chiffrées sont des repères à ajuster avec le gérant après le premier mois d'exploitation.

## 4. Personas et utilisateurs cibles

Sept profils utilisent l'application, aux besoins et aux contraintes très différents — du gérant qui pilote au chauffeur sur la route avec un réseau faible.

| Persona | Rôle | Besoin principal | Frustration actuelle | Contexte d'usage |
| --- | --- | --- | --- | --- |
| Le gérant | Direction | Vision temps réel, détecter les écarts | Aucune visibilité fiable | Bureau et mobile, consultation |
| L'administrateur | Configuration | Paramétrer comptes, prix, seuils, plafonds | Rien n'est centralisé | Poste bureau |
| Le commercial | Prise de commande | Saisir et suivre sans rien perdre | Tout sur papier, relances | Bureau, toute la journée |
| Le magasinier | Stock | Enregistrer vite production, sorties, casse | Comptage manuel, stock faux | Dépôt, tablette, réseau faible |
| Le chauffeur | Livraison | Voir sa tournée, confirmer, encaisser | Tout à l'oral | Smartphone, en route, coupures réseau |
| Client particulier | Achat ponctuel | Commander simplement, savoir quand c'est prêt | Dépend d'appels | Smartphone, occasionnel |
| Client société BTP | Achat récurrent à crédit | Commander en volume, suivre factures et crédit | Pas de visibilité sur l'encours | Bureau du client, régulier |

Les deux personas les plus contraignants pour la conception sont le **chauffeur** (mobilité, réseau faible → mode hors ligne) et le **client société** (crédit et créances → règles de plafond).

## 5. Parcours utilisateurs clés

### 5.1 Parcours principal — de la commande à l'encaissement

1. **Client / Commercial** — le client passe commande sur le portail, ou le commercial la saisit (bureau, WhatsApp, email).
2. **Commercial** — valide la commande ; le stock est réservé et, en paiement différé, le plafond de crédit est contrôlé (RG-15).
3. **Commercial** — planifie la livraison : camion + chauffeur + date.
4. **Magasinier** — enregistre la sortie de stock au chargement du camion.
5. **Chauffeur** — livre, fait confirmer la réception (signature ou photo), enregistre l'encaissement éventuel, consigne un éventuel refus.
6. **Commercial** — confirme la remise des fonds (rapprochement quotidien) ; un écart alerte le gérant.
7. **Sociétés** — règlent à l'échéance ; la facture passe à payée, le solde restant devient une créance.

### 5.2 Parcours production et stock (Magasinier)

Enregistrer une production (unités conformes en stock, unités cassées en casse) → déclarer la casse au fil de l'eau → consulter à tout moment le stock disponible par produit.

### 5.3 Parcours inventaire (Magasinier / Gérant)

Saisir les quantités comptées → l'application calcule l'écart avec le stock théorique → justification obligatoire → au-delà d'un seuil, alerte au gérant (RG-08).

### 5.4 Parcours retour / refus à la livraison (Chauffeur / Commercial)

Le chauffeur enregistre un refus ou retour (total ou partiel) avec motif → les unités conformes sont ré-entrées en stock, les unités endommagées déclarées en casse transport → la commande passe au statut correspondant (RG-13).

### 5.5 Parcours relance de créance (Commercial / Gérant)

Consulter la liste des créances échues → relancer la société → enregistrer le paiement différé (total ou partiel) → le statut de la facture et l'encours se mettent à jour (F-44, F-46).

## 6. Périmètre et priorisation (MoSCoW)

La V1 livrée pour l'examen couvre tous les **Must**. Les **Should** suivent si le temps le permet, les **Could** sont des bonus, les **Won't** sont explicitement hors de cette version.

| Priorité | Besoins | Intention |
| --- | --- | --- |
| **Must** (V1) | F-01 à F-05, F-07, F-08, F-14 à F-19, F-21 à F-24, F-29 à F-32, F-36 à F-38, F-42 à F-45, F-47, F-48 | Le cœur opérationnel : se connecter, gérer stock et commandes, livrer, encaisser, piloter. |
| **Should** (V1.1) | F-06, F-09, F-10, F-11, F-13, F-20, F-25, F-26, F-27, F-28, F-39, F-40, F-41, F-46, F-49 | Confort et complétude : devis, remises/paliers, retours, documents PDF, rapports. |
| **Could** (plus tard) | F-12, F-33, F-34, F-35, F-50 | Agréments : fournisseurs, profil client enrichi, statistiques. |
| **Won't** (cette version) | Paiement en ligne, intégration API Wave/OM, multi-dépôt, app mobile native, géolocalisation, notifications SMS/WhatsApp automatiques | Hors périmètre ; candidats pour une V2. |

La frontière qui compte pour réussir l'examen est **Must = terminable et démontrable**. Tout Should non fini ne doit jamais bloquer une démonstration des Must.

## 7. User stories et critères d'acceptation

Les user stories couvrent d'abord les Must. Chacune renvoie aux besoins (F-xx) et règles (RG-xx) du cahier des charges, et porte des critères d'acceptation vérifiables en démonstration.

### Épopée A — Authentification et rôles

**US-A1 (F-01, NF-01).** En tant qu'utilisateur, je veux me connecter par identifiant et mot de passe afin d'accéder aux fonctions de mon rôle.

- Connexion en HTTPS, mot de passe haché en base.
- Déconnexion automatique après inactivité.
- Un compte désactivé ne peut plus se connecter.

**US-A2 (F-03, RG-22).** En tant qu'administrateur, je veux attribuer un rôle à chaque compte afin que chacun n'accède qu'à ce qui le concerne.

- Cinq rôles disponibles avec droits différenciés.
- Une action non autorisée est bloquée et tracée.

**US-A3 (F-04, RG-18).** En tant que commercial, je veux valider le compte d'un nouveau client avant sa première commande.

- Compte créé via le lien, statut « en attente » jusqu'à validation.
- Un client non validé ne peut pas commander.

**US-A4 (F-05, RG-07).** En tant que gérant, je veux un journal des actions sensibles afin de pouvoir auditer.

- Connexions, mouvements de stock, validations, encaissements et corrections tracés avec auteur et date.
- Aucune entrée du journal n'est modifiable ou supprimable.

### Épopée B — Catalogue, clients et tarification

**US-B1 (F-07).** En tant qu'administrateur, je veux gérer le catalogue produits afin de tenir à jour l'offre et les seuils.

- Code, désignation, catégorie, unité, quantité par palette, prix, seuil minimal.
- Un produit peut être désactivé sans être supprimé.

**US-B2 (F-08).** En tant que commercial, je veux gérer les clients afin de connaître leur plafond, leur remise et leur historique.

- Type (particulier/société), contact, adresse, plafond de crédit, remise.

**US-B3 (F-09, F-27, RG-21).** En tant que commercial, je veux que le prix se calcule automatiquement afin d'éviter les erreurs.

- Prix = catalogue, puis palier de quantité, puis remise client, dans cet ordre.
- Le détail du calcul est visible sur la ligne de commande.

### Épopée C — Production et stock

**US-C1 (F-14, RG-05).** En tant que magasinier, je veux enregistrer une production afin d'alimenter le stock.

- Unités conformes en stock, unités cassées en casse de production.
- Mouvement horodaté avec auteur.

**US-C2 (F-15, RG-06).** En tant que magasinier, je veux déclarer une casse selon son type afin de garder un stock juste.

- Casse production/stockage/chargement = sortie de stock.
- Casse transport = écart de livraison, sans nouvelle sortie de stock.

**US-C3 (F-16, F-17, RG-10).** En tant que magasinier, je veux enregistrer les sorties au chargement et voir le stock en temps réel.

- Sortie rattachée à une commande validée, sans dépasser les quantités commandées.
- Stock physique, réservé et disponible affichés en pièces, convertis en palettes.

**US-C4 (F-18, RG-08).** En tant que magasinier, je veux réaliser un inventaire afin de corriger les écarts de façon justifiée.

- Écart calculé automatiquement, justification obligatoire.
- Au-delà d'un seuil, alerte au gérant.

### Épopée D — Commandes et devis

**US-D1 (F-21, F-22).** En tant que commercial, je veux recevoir et saisir les commandes afin de tout centraliser.

- Commandes du portail et commandes saisies au bureau dans la même liste.

**US-D2 (F-23, RG-03, RG-04, RG-15).** En tant que commercial, je veux valider une commande afin de réserver le stock en sécurité.

- Validation refusée si le stock disponible est insuffisant.
- En paiement différé, commande bloquée si l'encours dépasse le plafond, sauf autorisation préalable du gérant.
- La validation réserve les quantités ; le refus les libère.

**US-D3 (F-24, RG-11).** En tant qu'utilisateur, je veux suivre le statut d'une commande afin de savoir où elle en est.

- Statuts dans l'ordre défini, sans retour arrière sauf annulation avant préparation.

**US-D4 (F-26, RG-20).** En tant que commercial, je veux établir un devis valide un temps donné afin de le transformer en commande.

- Devis avec date de validité ; au-delà, réédition au prix courant.

### Épopée E — Portail client

**US-E1 (F-29, F-30).** En tant que client, je veux consulter le catalogue et passer commande afin de ne plus dépendre d'un appel.

- Prix et disponibilité visibles ; choix produits, quantités, mode de réception, adresse, date.

**US-E2 (F-31, RG-14).** En tant que client, je veux choisir mon mode de paiement afin de régler comme convenu.

- À la livraison pour tous ; différé uniquement pour les sociétés autorisées.

**US-E3 (F-32, F-33).** En tant que client, je veux suivre mes commandes et télécharger mes factures.

- État en temps réel, historique, factures PDF téléchargeables.

### Épopée F — Livraisons

**US-F1 (F-36).** En tant que commercial, je veux planifier une livraison afin d'affecter les moyens.

- Camion, chauffeur et date rattachés à la commande.

**US-F2 (F-37, NF-06).** En tant que chauffeur, je veux voir ma tournée du jour afin de livrer sans papier.

- Adresse, contact, produits, quantités, montant à encaisser.
- Écran utilisable hors ligne, saisies synchronisées au retour du réseau.

**US-F3 (F-38, RG-12).** En tant que chauffeur, je veux confirmer la livraison avec preuve afin de clore la commande.

- Quantité livrée + signature ou photo ; statut « Livrée » seulement après cette confirmation.

**US-F4 (F-39, RG-13).** En tant que chauffeur, je veux enregistrer un refus ou retour afin d'ajuster stock et commande.

- Unités conformes ré-entrées en stock, unités endommagées en casse transport.

### Épopée G — Paiements et créances

**US-G1 (F-42).** En tant que chauffeur, je veux enregistrer un encaissement à la livraison.

- Montant, mode (espèces, Wave, Orange Money), référence ; saisie possible hors ligne.

**US-G2 (F-43, RG-16).** En tant que commercial, je veux confirmer la remise des fonds afin de contrôler la caisse.

- Rapprochement quotidien ; tout écart déclenche une alerte au gérant.

**US-G3 (F-44, F-45, RG-17).** En tant que commercial, je veux suivre les créances afin de limiter les impayés.

- Paiement différé (total ou partiel) mettant à jour le statut de la facture et l'encours.
- Créances suivies par montant dû, échéance et retard.

### Épopée H — Pilotage

**US-H1 (F-47).** En tant que gérant, je veux un tableau de bord afin de piloter en temps réel.

- Ventes du jour et du mois, commandes en cours, stock disponible, créances, casse.

**US-H2 (F-48, RG-19).** En tant que gérant, je veux des alertes afin de réagir vite.

- Stock minimal atteint, écart d'inventaire, écart d'encaissement, créance échue, casse anormale.

## 8. Règles métier et exigences non fonctionnelles de référence

Ce PRD s'appuie sur les règles RG-01 à RG-23 et les exigences NF-01 à NF-11 du cahier des charges v2.1. Les plus structurantes pour l'acceptation des user stories :

- **Réservation et disponibilité** (RG-01, RG-03, RG-04) — conditionnent la validation d'une commande.
- **Casse transport = écart de livraison** (RG-06) — évite le double décompte du stock.
- **Traçabilité non suppressible** (RG-07) — toute correction passe par un ajustement justifié.
- **Séparation des tâches** (RG-09, RG-22) — qui a le droit de faire quoi.
- **Plafond de crédit à la validation** (RG-15) — contrôle de l'encours avant d'engager le stock.
- **Rapprochement des encaissements** (RG-16) — contrôle de la caisse.
- **NF structurants** — sécurité (NF-01), mode hors ligne (NF-06), ergonomie pour utilisateurs peu habitués (NF-03), protection des données (NF-11).

## 9. Dépendances, hypothèses et contraintes

**Hypothèses** (à confirmer ; si fausses, le périmètre change) :

- Un seul dépôt est géré (mono-dépôt).
- Les paiements restent manuels (espèces, Wave, Orange Money) ; l'application les enregistre, ne les encaisse pas.
- Les chauffeurs disposent d'un smartphone.
- Le réseau est intermittent sur le terrain (d'où le mode hors ligne).
- Les démonstrations utilisent des données fictives.

**Dépendances** :

- Hébergement web avec certificat HTTPS et blocage du référencement.
- Stack technique : Django, PostgreSQL, front HTML/CSS/JS.
- Figma (maquettes), GitHub (code et livrables).

**Contraintes** :

- Délai limité d'un projet d'examen.
- Équipe réduite.
- Confidentialité des données réelles de l'entreprise.

## 10. Risques produit et mitigations

| Risque | Impact | Probabilité | Mitigation |
| --- | --- | --- | --- |
| Faible adoption par l'équipe | Outil contourné, retour au papier | Moyenne | Interface simple, formation au lancement, implication du gérant |
| Réseau faible sur le terrain | Saisies perdues | Élevée | Mode hors ligne avec file d'attente et synchronisation (NF-06) |
| Entente ou fraude interne | Pertes masquées | Moyenne | Séparation des tâches, rapprochement quotidien, inventaires surprises |
| Périmètre trop large | V1 non terminée | Moyenne | MoSCoW strict, Must livrables et démontrables d'abord |
| Données de départ fausses | Stock initial inexact | Élevée | Inventaire complet le jour du lancement |
| Erreur de prix avec remises/paliers | Litiges de facturation | Faible | Ordre de calcul défini et tracé (RG-21) |

## 11. Plan de versions (roadmap produit)

La V1 est l'objectif de l'examen : complète sur les Must et démontrable. Les versions suivantes sont une trajectoire, pas un engagement de délai.

| Version | Contenu | Objectif |
| --- | --- | --- |
| **V1 — MVP** | Tous les Must : authentification/rôles, catalogue, production/stock, commandes (interne + portail), livraisons, encaissements, tableau de bord et alertes | Cœur opérationnel fiable, démontrable à la soutenance |
| **V1.1** | Should : devis, remises et prix par palier, retours livraison, bons et factures PDF, rapports exportables | Confort et complétude de gestion |
| **V2 — post-examen** | Could + évolutions : notifications WhatsApp/SMS automatiques, multi-dépôt, passerelle de paiement en ligne, application mobile, statistiques avancées | Passage à l'échelle et ouverture |

**Piste entrepreneuriale (hors périmètre examen).** Le besoin résolu — traçabilité stock, commandes et créances — est commun à beaucoup de distributeurs de matériaux à Abidjan. En neutralisant le branding et en paramétrant le catalogue, la V2 pourrait devenir un produit réplicable (SaaS) vendu à d'autres distributeurs BTP. À explorer après validation du premier déploiement chez AYKAN.

## 12. Questions ouvertes à trancher

Ces décisions n'ont pas besoin d'être tranchées pour démarrer la V1, mais elles orientent la suite. Chacune est à arbitrer avec le gérant.

| Question | Pourquoi ça compte | Impact si on change plus tard |
| --- | --- | --- |
| Faut-il une passerelle de paiement en ligne ? | Change le périmètre et les exigences de sécurité | Modéré : ajout d'un module, pas de refonte |
| Y aura-t-il plusieurs dépôts à terme ? | Le mono-dépôt simplifie le modèle de données | Fort : le stock devient lié à un dépôt, à prévoir tôt |
| Des notifications WhatsApp/SMS automatiques ? | Coût d'API et dépendance externe | Faible : module optionnel |
| Qui fixe les remises et leurs plafonds ? | Évite des remises incohérentes | Faible : paramétrage |
| Le retrait au dépôt suit-il le même circuit que la livraison ? | Affecte le parcours et les bons | Faible : variante du parcours |

Une fois ces points arbitrés, ils redescendent dans le cahier des charges et le plan de développement.
