# Plan de développement détaillé — AYKAN SARL-U

2026-11-21 · Rédigé par Davyna Nekpadro

> Plan technique de réalisation de l'application, basé sur le **Cahier des charges v2.1** et le **PRD**. Stack retenue : **Django + PostgreSQL**, front templates + HTMX, mode hors ligne en PWA. Entreprise AYKAN SARL-U — distribution de briques et pavés, Abidjan.

## 1. Principes d'architecture

L'application est un **monolithe Django modulaire** : une seule base de code découpée en applications Django, déployée en un bloc. C'est le bon choix pour la taille du projet et le délai ; les microservices ajouteraient de la complexité sans bénéfice ici.

**Principes directeurs** **:**

- **Logique métier dans une couche «**** services ****»**, pas dans les vues ni les templates. Les règles de gestion (RG-01 à RG-23) y sont centralisées et testées unitairement.
- **Traçabilité par conception** : aucune suppression physique des mouvements de stock ni des encaissements ; toute correction est un mouvement d'ajustement justifié (RG-07).
- **Séparation des tâches par les permissions** : chaque action sensible est gardée par une permission de rôle (RG-22, RG-09).
- **Stock disponible calculé** (physique − réservé), jamais stocké en dur pour éviter la désynchronisation (RG-01).
- **Mobile-first et léger** : pages rapides et simples, adaptées au terrain et aux utilisateurs peu habitués (NF-03, NF-05).
- **Idempotence des écritures terrain** pour le mode hors ligne (NF-06).

**Rappel de la stack** **:**

- Back-end : Django (Python), couche services pour le métier.
- Base de données : PostgreSQL (transactions ACID indispensables pour stock et paiements).
- Front : templates Django + HTMX (interactivité sans SPA lourd).
- Hors ligne : PWA (service worker + file d'attente locale).
- Documents : WeasyPrint pour les PDF.
- Tests : pytest ; Versionnement : GitHub.

**Versions figées** (à ne pas changer pendant le projet) :

- Python 3.12
- Django 5.2 LTS (support de sécurité jusqu'en avril 2028)
- PostgreSQL 16
- HTMX 2.0
- Les autres dépendances (Django REST Framework, WeasyPrint, pytest, pytest-django) sont épinglées à la version exacte dans `requirements.txt` dès le premier commit, généré avec `pip-compile` (pip-tools).

## 2. Architecture applicative

L'application est organisée en couches, de la présentation à la base. La règle d'or : **la logique métier vit dans la couche services**, jamais dans les vues ni les templates.

1. **Présentation** — templates Django + HTMX pour l'interactivité (fragments rechargés sans rechargement complet). Le portail client utilise les mêmes briques, avec des vues et permissions dédiées.
2. **Vues (contrôleurs)** — fines : elles reçoivent la requête, appellent un service, rendent un template. Aucune règle métier ici.
3. **Services métier** — le cœur : validation de commande, réservation, calcul de prix, inventaire, rapprochement, retours. Les règles RG-01 à RG-23 y sont implémentées et testées.
4. **Modèles / ORM** — entités, relations, contraintes et migrations Django.
5. **Base de données** — PostgreSQL.

**Services transversaux** : authentification et permissions, journal d'audit (écriture sur chaque action sensible), tâches planifiées (sauvegardes, calcul des alertes, créances échues).

**Espace interne vs portail client.** Les deux vivent dans la même application, séparés par les rôles et les URL. Pour le mode hors ligne du chauffeur et du magasinier, on expose quelques **endpoints JSON** (via Django REST Framework) que la PWA appelle pour synchroniser les saisies ; le reste reste en pages classiques.

## 3. Modèle de données détaillé

Ce dictionnaire précise les entités de la section 9 du cahier des charges avec leurs champs typés et leurs relations. Il sert de base au diagramme de classes (livrable UML) et aux migrations Django.

### 3.1 Dictionnaire des entités

| Entité | Champs principaux (type) | Relations principales |
| --- | --- | --- |
| Utilisateur | identifiant, mot_de_passe (haché), actif (bool), téléphone | rôle via Groups Django |
| Rôle | nom, permissions | Groups/Permissions Django |
| Produit | code (unique), désignation, catégorie (enum), dimensions, unité (enum pièce/m²), qte_par_palette (int), prix (entier FCFA), seuil_min (int), actif (bool) | 1–N PrixPalier, 1–N MouvementStock |
| PrixPalier | qte_min (int), prix (entier FCFA) | N–1 Produit |
| MatièrePremière | désignation, unité, seuil_min, stock (décimal) | N–N Fournisseur |
| Fournisseur | nom, contact, adresse | N–N MatièrePremière |
| Client | nom_raison, type (enum), contact, adresse_livraison, plafond_credit (entier FCFA), remise (décimal %), compte_valide (bool), paiement_differe_autorise (bool), delai_paiement_jours (int, 30 par défaut) | 1–1 Utilisateur (option), 1–N Commande |
| Commande | numero (unique), date, statut (enum), mode_reception (enum), mode_reglement (enum à la livraison/différé), total (entier FCFA) | N–1 Client, 1–N LigneCommande, 1–N Livraison, 1–1 Facture, 0..1 Devis d'origine |
| LigneCommande | quantite (int), prix_unitaire (catalogue), prix_palier, remise (%), prix_applique (entiers FCFA : détail du calcul tracé, RG-21) | N–1 Commande, N–1 Produit |
| Devis | numero (unique), date, date_validite, statut (enum), total (entier FCFA) | N–1 Client, 1–N LigneDevis, 0..1 Commande |
| LigneDevis | quantite (int), prix (entier FCFA) | N–1 Devis, N–1 Produit |
| MouvementStock | type (enum production/sortie/retour/ajustement), quantite (int signé), date, motif | N–1 Produit, N–1 Utilisateur, N–1 Commande (option) |
| Casse | type (enum production/stockage/chargement/transport), quantite (int), motif | N–1 Produit, N–1 Utilisateur, N–1 Livraison (option) |
| Inventaire | date, qte_comptee (int), qte_theorique (int), ecart (int), justification | N–1 Produit, N–1 Utilisateur |
| Camion | immatriculation (unique), capacite (palettes), disponible (bool) | 1–N Livraison |
| Chauffeur | nom, contact | 1–1 Utilisateur, N–1 Camion (option) |
| Livraison | uuid_client (UUID unique), date, statut (enum), nom_receptionnaire, signature (image), preuve (image) | N–1 Commande, N–1 Camion, N–1 Chauffeur, 1–N LigneLivraison, 1–N Encaissement |
| LigneLivraison | qte_chargee (int), qte_livree (int), ecart (int), motif_ecart | N–1 Livraison, N–1 LigneCommande |
| Encaissement | uuid_client (UUID unique), montant (entier FCFA), canal (enum espèces/Wave/Orange Money), reference, confirme (bool), date | N–1 Livraison, N–1 Chauffeur, N–1 Utilisateur (confirmateur) |
| Facture | numero (unique, suite sans trou, RG-23), montant (entier FCFA), statut (enum payée/partielle/impayée), date | 1–1 Commande, 1–N Créance |
| Créance | montant_du (entier FCFA), echeance (date), retard (int jours) | N–1 Client, N–1 Facture |
| JournalAction | action, objet, date, detail | N–1 Utilisateur |
| Paramètres | validite_devis_jours (15), seuil_ecart_inventaire (1 %), capacite_camion_palettes (12) | enregistrement unique, modifiable par l'administrateur |

### 3.2 Machine à états de la commande

- **En attente** → Validée (validation commercial, réserve le stock) ou Annulée.
- **Validée** → En préparation ou Annulée (avant préparation, libère le stock).
- **En préparation** → En livraison (sortie de stock au chargement).
- **En livraison** → Livrée (confirmation + preuve) ou Livrée partiellement (retour/refus partiel).
- **Livrée / Livrée partiellement** → Clôturée (encaissement réglé ou créance enregistrée).

Une commande ne revient jamais à un statut antérieur, sauf annulation avant préparation (RG-11). Chaque transition est gardée par le rôle autorisé.

### 3.3 Contraintes et index clés

- Unicité : code produit, numéro de commande, numéro de facture, immatriculation.
- **Stock disponible = Σ mouvements signés − quantités réservées** : calculé, jamais stocké en dur.
- MouvementStock et Encaissement : **pas de suppression** (contrôle applicatif, renforcé au besoin par la base).
- Index sur (produit, date) pour les mouvements, sur client pour les créances, sur statut pour les commandes.

## 4. Découpage en applications Django

Chaque domaine métier devient une application Django autonome, avec ses modèles, services, vues et tests. Cela garde le code lisible et trace chaque app sur les besoins F-xx.

| Application | Responsabilité | Besoins couverts |
| --- | --- | --- |
| core | Socle : templates de base, permissions, journal d'audit, recherche, utilitaires | F-05, F-13 (transversal) |
| accounts | Utilisateurs, rôles, authentification, comptes clients et validation | F-01 à F-04, F-06 |
| catalog | Produits, prix par palier, matières premières, fournisseurs | F-07, F-09, F-10, F-12 |
| clients | Clients, plafonds de crédit, remises, historique | F-08 |
| stock | Production, casse, mouvements, inventaire, matières premières | F-14 à F-20 |
| orders | Commandes, devis, validation/réservation, calcul de prix, PDF | F-21 à F-28 |
| deliveries | Camions, chauffeurs, planification, livraisons, retours, bons | F-11, F-36 à F-41 |
| payments | Encaissements, rapprochement, paiements différés, créances | F-42 à F-46 |
| portal | Portail client : catalogue, commande, suivi, factures, profil | F-29 à F-35 |
| dashboard | Tableau de bord, alertes, rapports, statistiques | F-47 à F-50 |

Les dépendances entre apps vont dans un seul sens (par exemple orders dépend de stock, catalog et clients), ce qui limite les couplages et facilite les tests.

## 5. Environnements, configuration et outils

Trois environnements : **développement** (poste local), **staging** (recette, données fictives) et **production**. Les trois partagent le même code ; seules les variables d'environnement changent.

**Configuration**

- Settings séparés : `base.py`, `dev.py`, `prod.py`.
- Secrets hors du code, chargés depuis des variables d'environnement (`django-environ`) : `SECRET_KEY`, identifiants PostgreSQL, clés.
- PostgreSQL dans tous les environnements (éviter SQLite en dev pour rester fidèle à la prod).

**Dépendances clés**

| Paquet | Rôle |
| --- | --- |
| Django | Framework principal |
| psycopg | Connecteur PostgreSQL |
| djangorestframework | Endpoints JSON pour la synchronisation hors ligne |
| django-htmx | Intégration HTMX côté serveur |
| WeasyPrint | Génération des PDF (bons, factures) |
| pytest-django | Tests |
| gunicorn + whitenoise | Service web et fichiers statiques en production |

**Mise en route** : créer l'environnement virtuel, installer les dépendances, configurer le `.env`, lancer PostgreSQL (Docker Compose optionnel : services `web` + `db`), appliquer les migrations, charger les fixtures de démonstration, démarrer le serveur.

## 6. Plan de sprints

Le développement est itératif : chaque sprint se termine par quelque chose de **démontrable**, et les Must passent avant les Should. Le découpage s'aligne sur le planning du cahier des charges (4 semaines de développement encadrées par le cadrage, la modélisation, la conception, les tests et la présentation).

| Sprint | Contenu | Besoins | Sortie démontrable |
| --- | --- | --- | --- |
| **Sprint 0** — Setup (conception) | Projet Django, apps, PostgreSQL, auth de base, modèles, journal d'audit, squelette CI | F-01, F-05 | Se connecter, naviguer, voir le journal |
| **Sprint 1** — Fondations (sem. 1) | Rôles et permissions, catalogue, matières, clients, comptes clients | F-02 à F-04, F-07, F-08, F-10, F-13 | Gérer utilisateurs, produits et clients |
| **Sprint 2** — Stock et commandes (sem. 2) | Production, casse, mouvements, inventaire, commandes, validation/réservation, plafond de crédit | F-14 à F-19, F-21 à F-24 | Créer une commande, la valider, voir le stock bouger |
| **Sprint 3** — Livraisons et paiements (sem. 3) | Planification, livraisons, preuves, encaissements, rapprochement, créances, portail commande | F-29 à F-32, F-36 à F-38, F-42 à F-45 | Parcours complet commande → livraison → encaissement |
| **Sprint 4** — Pilotage et compléments (sem. 4) | Tableau de bord, alertes, PDF, mode hors ligne, puis Should (devis, remises, retours) | F-47, F-48, F-28, F-39 ; puis F-09, F-25 à F-27, F-46, F-49 | Tableau de bord vivant, livraison hors ligne, documents PDF |
| **Stabilisation** — Tests (sem. 5) | Tests des règles de gestion, corrections, jeu de démonstration | — | Application testée, prête à la soutenance |

Si le temps manque, on coupe dans les Should du Sprint 4 sans jamais toucher aux Must des sprints 1 à 3.

## 7. Stratégie de tests

Les tests ciblent en priorité la couche services, là où vivent les règles de gestion : c'est là qu'une erreur coûte le plus cher (stock faux, mauvais encaissement).

**Pyramide de tests**

- **Unitaires** — chaque service et chaque règle de gestion, isolés.
- **Intégration** — les parcours clés (commande → validation → livraison → encaissement).
- **Bout en bout léger** — quelques scénarios critiques via le client de test Django.

**Règles critiques à couvrir en priorité**

| Règle | Ce qu'on vérifie |
| --- | --- |
| RG-03, RG-04 | La validation réserve le stock et échoue si le disponible est insuffisant |
| RG-06 | La casse transport ne crée pas de seconde sortie de stock |
| RG-15 | Une commande différée au-delà du plafond est bloquée sans autorisation du gérant |
| RG-16 | Un écart de rapprochement déclenche une alerte |
| RG-08 | Un inventaire sans justification est refusé |
| RG-11 | Les transitions de statut interdites sont rejetées |
| RG-07 | Aucun mouvement ni encaissement ne peut être supprimé |
| RG-21 | Le prix appliqué suit l'ordre catalogue → palier → remise |

**Données et outils** : fixtures de démonstration (catalogue, clients, stock de départ), `factory_boy` pour générer les cas, `pytest-django` et `coverage`. Objectif : viser environ **80 % de couverture sur la couche services**, moins ailleurs.

## 8. Implémentation du mode hors ligne (PWA)

Le hors ligne est limité aux écrans où il est vital : la livraison et l'encaissement du **chauffeur**, et les saisies de sortie et de casse du **magasinier**. Le reste de l'application reste en pages classiques.

**Mécanique**

- **PWA** : un manifeste et un *service worker* mettent en cache l'app shell (HTML/CSS/JS) et la tournée du jour chargée à l'ouverture.
- **File d'attente locale** : hors ligne, chaque saisie (confirmation de livraison, encaissement, casse) est stockée dans **IndexedDB**, horodatée à sa création.
- **Synchronisation** : au retour du réseau, les saisies sont envoyées dans l'ordre aux **endpoints JSON** (DRF).
- **Idempotence** : chaque saisie porte un **identifiant unique côté client (UUID)** ; le serveur ignore un envoi en double, donc une reconnexion ne crée jamais de doublon.
- **Indicateur** : l'écran affiche l'état « en ligne / hors ligne » et le nombre de saisies en attente.

**Limites assumées** : on ne vise pas une navigation complète hors ligne. Les données de travail (tournée) sont celles chargées avant la coupure ; les nouvelles commandes n'apparaissent qu'une fois reconnecté. C'est suffisant pour le terrain et évite une complexité inutile pour l'examen.

## 9. Sécurité et conformité

La sécurité s'appuie sur les protections intégrées de Django, configurées correctement, plus un journal d'audit et les exigences de la loi n°2013-450.

**Authentification et accès** (NF-01)

- Mots de passe hachés (PBKDF2 par défaut), jamais en clair.
- HTTPS forcé en production, cookies de session sécurisés, déconnexion automatique après inactivité.
- **Permissions par rôle** via les Groups Django : chaque vue sensible est gardée, toute action interdite est bloquée et tracée (RG-22).
- Protections intégrées : CSRF, échappement automatique des templates (anti-XSS), en-têtes de sécurité.

**Traçabilité** (RG-07)

- Journal d'audit en écriture seule (append-only) : connexions, mouvements, validations, encaissements, corrections.
- Aucune suppression de mouvement de stock ni d'encaissement.

**Confidentialité** (NF-02) : `noindex`, `robots.txt` bloquant, accès par lien privé uniquement.

**Protection des données — loi n°2013-450** (NF-11)

- Information et consentement à la création du compte client.
- Minimisation : seules les données utiles à la commande et à la livraison.
- Conservation 5 ans (NF-09), puis archivage ou anonymisation.
- Droits d'accès, de rectification et de suppression, exercés via le commercial.

**Sauvegardes** (NF-08) : export quotidien de la base PostgreSQL, procédure de restauration documentée et testée au moins une fois.

## 10. Déploiement et exploitation

L'objectif est un déploiement simple et reproductible, avec HTTPS, confidentialité et sauvegardes.

- **Hébergement** : un VPS modeste ou un PaaS (Render, Railway). En production : `gunicorn` derrière un reverse proxy, `whitenoise` pour les fichiers statiques.
- **HTTPS et confidentialité** : certificat (Let's Encrypt ou fourni par le PaaS), `noindex` et `robots.txt` pour ne pas être référencé (NF-02).
- **Base de données** : PostgreSQL managée ou sur le même serveur ; accès restreint.
- **Migrations** : appliquées à chaque mise en production, jamais à la main sur la base.
- **Sauvegardes** (NF-08) : `pg_dump` quotidien planifié, conservation glissante, restauration testée une fois.
- **Journaux et supervision** : journaux applicatifs et d'erreurs (Sentry optionnel), une sonde de disponibilité simple.
- **Procédure de mise en production** : fusionner sur `main` → migrations → `collectstatic` → redémarrage du service.

Pour la soutenance, une version de démonstration avec données fictives est déployée et accessible par lien privé.

## 11. Qualité, conventions et workflow Git

Des conventions simples, tenues du début, évitent la dette et facilitent la correction du prof (code lisible = note de maintenabilité).

**Style de code** : PEP8, formaté avec `black`, imports triés avec `isort`, vérifié avec `flake8`.

**Workflow Git**

- Branches : `main` (stable, démontrable), `dev` (intégration), `feature/<nom>` par fonctionnalité.
- Commits clairs et petits (un commit = une intention) ; messages à l'impératif.
- Fusion via *pull request* avec relecture — même en solo, une relecture de sa propre PR force à relire.

**Definition of Done** — une fonctionnalité est « terminée » quand :

- le code est écrit et relu ;
- les tests passent et la migration existe ;
- la règle de gestion concernée est couverte par un test ;
- elle est démontrable dans l'application.

**Documentation** : un `README` (installation, lancement), des docstrings sur les services, et le guide d'utilisation par rôle (livrable du cahier des charges).

## 12. Estimation, planning et risques techniques

### 12.1 Effort indicatif par module

Tailles relatives (S = petit, M = moyen, L = lourd), pour répartir l'effort, pas pour promettre des dates.

| Module | Taille | Pourquoi |
| --- | --- | --- |
| core + accounts | M | Socle, rôles, audit |
| catalog + clients | M | CRUD, surtout Django Admin |
| stock | L | Cœur métier : mouvements, casse, inventaire |
| orders | L | Validation, réservation, prix, PDF |
| deliveries | M | Planification, preuves, retours |
| payments | M | Encaissements, rapprochement, créances |
| portal | M | Vues client, permissions |
| dashboard | M | Agrégations, alertes |
| hors ligne (PWA) | M | Technique, à risque |
| tests | M | Transversal, continu |

### 12.2 Alignement sur le planning

Cadrage et modélisation (2 sem.) → conception + Sprint 0 (1 sem.) → développement Sprints 1 à 4 (4 sem.) → stabilisation et tests (1 sem.) → préparation de la soutenance. Soit les 9 semaines du cahier des charges.

### 12.3 Risques techniques et parades

| Risque | Impact | Parade |
| --- | --- | --- |
| Mode hors ligne plus complexe que prévu | Retard | Le garder minimal, le faire en dernier ; les Must restent livrables sans lui |
| Règles de stock mal implémentées | Données fausses | Logique dans les services, couverte par des tests unitaires dès le Sprint 2 |
| Initialisation du stock de départ | Stock faux au lancement | Inventaire complet + script d'import au démarrage |
| Délai serré | V1 incomplète | MoSCoW strict, sprints démontrables, Must d'abord |
| Génération PDF capricieuse | Bons/factures KO | WeasyPrint éprouvé, gabarits simples, repli sur une page imprimable |

Ce plan reste un cadre : il s'ajuste à chaque fin de sprint selon ce qui est réellement livré.
