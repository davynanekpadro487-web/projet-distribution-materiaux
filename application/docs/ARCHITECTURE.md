# Architecture technique — AYKAN Gestion

Ce document décrit l'application telle qu'elle est construite (décembre 2026). Il complète le [plan de développement](03-plan-developpement.md), écrit avant le code : là où les deux diffèrent, ce document dit ce qui a été fait, et pourquoi.

## 1. Vue d'ensemble

AYKAN Gestion est un **monolithe Django modulaire**, rendu côté serveur. Trois publics utilisent la même application :

| Public | Appareil | Écrans |
| --- | --- | --- |
| Bureau : gérant, administratrice, commerciale | Ordinateur (1 440 px) | Tableau de bord, commandes, devis, clients, stock, livraisons, encaissements, créances, réglages |
| Terrain : chauffeur, magasinier | Téléphone (390 px), réseau incertain | Tournée du jour, confirmation de livraison, encaissements, sorties, casse, inventaire |
| Clients | Téléphone d'abord | Portail privé : catalogue, commande, suivi, factures, compte |

```text
 Navigateur (bureau, terrain, portail)
   │  HTML rendu par Django, fragments HTMX
   │  Terrain : service worker (app shell) + file IndexedDB ──► API JSON /api/terrain/ (DRF)
   ▼
 Django : vues (gardes de rôle) ──► services.py (règles métier, transactions) ──► modèles
   │                                        │
   │                                        └─► journal d'audit, numérotation sous verrou
   ▼
 PostgreSQL 16          WeasyPrint (PDF)          media/ (preuves de livraison, servies par l'application)
```

### Pile technique

| Élément | Choix | Rôle |
| --- | --- | --- |
| Langage, framework | Python 3.12, Django 5.2 LTS | Application, gabarits, administration |
| Base de données | PostgreSQL 16, aussi en développement | Données, verrous de ligne (`select_for_update`) |
| Interface | Gabarits Django, HTMX 2.0 copié dans `static/vendor/` | Rendu serveur, mises à jour partielles, aucun CDN |
| API | Django REST Framework | Uniquement la synchronisation hors ligne du terrain |
| PDF | WeasyPrint | Bons de commande, bons de livraison, factures, devis, rapport mensuel |
| Images | Pillow | Photos des bons signés, signatures |
| Production | gunicorn, whitenoise | Serveur d'application, fichiers statiques avec empreinte |
| Configuration | django-environ | Fichier `.env`, aucun secret dans le code |
| Dépendances | pip-tools | `requirements.in` → `requirements.txt`, versions exactes |

Aucune bibliothèque d'interface (ni React, ni Vue, ni Bootstrap, ni jQuery), aucune police ni aucun script externe. La police Inter est auto-hébergée.

## 2. Organisation du code

| Dossier | Contenu |
| --- | --- |
| `config/` | Réglages (`settings/base.py`, `dev.py`, `prod.py`), routes, WSGI |
| `apps/` | Les 10 applications Django |
| `templates/` | Gabarits ; `documents/` pour les PDF ; `sw.js` (service worker) |
| `static/aykan/` | Design System (`tokens.css`, `aykan.css`), styles propres (`app.css`, `utilitaires.css`, `documents.css`), scripts (`js/`), police Inter |
| `static/vendor/` | HTMX |
| `exploitation/` | Planification de la nuit : cron (serveur) et launchd (Mac) |
| `docs/`, `uml/`, `design/`, `maquettes/`, `donnees/` | Documents, diagrammes, Design System, maquettes, jeu de démonstration |

### Les 10 applications

| App | Rôle | Besoins |
| --- | --- | --- |
| `core` | Gabarits de base, rôles et permissions, journal d'audit, recherche, horloge métier, typographie, paramètres, numérotation, hors ligne, sauvegardes | F-05, F-13, NF-06, NF-08 |
| `accounts` | Utilisateurs, rôles, connexion limitée, mots de passe provisoires | F-01 à F-03, F-06 |
| `catalog` | Produits, prix par palier, matières premières, fournisseurs | F-07, F-09, F-10, F-12, F-20 |
| `clients` | Clients, plafonds, remises, délais, invitations et validation des comptes | F-04, F-08 |
| `stock` | Mouvements, production, casse, sorties, inventaire | F-14 à F-19 |
| `orders` | Commandes, devis, calcul des prix, validation et réservation, accord de crédit, PDF | F-21 à F-28 |
| `deliveries` | Camions, chauffeurs, planification, tournées, livraisons par ligne, retours, incidents, remise au dépôt | F-11, F-36 à F-41 |
| `payments` | Encaissements, rapprochement, factures, créances, relances, paiement au bureau | F-42 à F-46 |
| `portal` | Portail client, mobile d'abord | F-29 à F-35 |
| `dashboard` | Tableau de bord, alertes, rapports, jeu de démonstration (`seed_demo`) | F-47 à F-50 |

Chaque app suit le même plan : `models.py`, `services.py`, `views.py`, `urls.py`, `forms.py`, `admin.py`, `tests/`.

**Dépendances.** `core` fournit les briques communes. Les apps métier s'appellent par leurs services. Quand deux d'entre elles se répondent (commandes et paiements, stock et livraisons), l'import se fait dans la fonction, pour éviter les imports circulaires. Aucune app ne dépend de `portal` ni de `dashboard`, qui ne font que lire et appeler les autres.

## 3. Couches : vues, services, modèles

### Vues

Les vues sont minces. Elles vérifient le rôle, lisent le formulaire, appellent un service, puis affichent le résultat ou le message d'erreur. Chaque vue sensible porte le décorateur `role_requis` (`apps/core/permissions.py`) : un lien direct ne contourne jamais le rôle, et chaque garde est testée.

### Services

**Toute la logique métier vit dans les `services.py`**, jamais dans les vues, les gabarits ou `Model.save()`. Un service :

- s'exécute dans une transaction (`@transaction.atomic`) ;
- verrouille les lignes qu'il modifie (`select_for_update`), pour que deux saisies simultanées ne se croisent pas ;
- lève une `ErreurMetier` au message clair (« CMD-0014 dépasse le plafond de crédit : accord du gérant requis (RG-15). ») ;
- écrit une ligne au journal d'audit pour chaque action sensible (`journaliser`, F-05) ;
- cite dans sa docstring les besoins et les règles qu'il applique (`"""Valide une commande (F-23, RG-04, RG-15)."""`).

### Modèles

- **Rien ne s'efface.** `MouvementStock`, `Casse`, `Inventaire`, `Encaissement`, `Facture` et `JournalAction` héritent de `ModeleInalterable` : la modification et la suppression lèvent une erreur, et l'administration Django les montre en lecture seule. Une correction est un nouveau mouvement justifié (RG-07).
- **Stock disponible calculé** : physique − réservé, à partir des mouvements ; jamais stocké (RG-01).
- **Montants** en francs CFA entiers (`PositiveBigIntegerField`), jamais de nombre à virgule. Quantités entières : pièces, ou m² pour les pavés.
- **Numérotation** `CMD-0001`, `DEV-0001`, `FAC-0001` tirée d'une table `Sequence`, sous verrou, sans doublon ni trou (RG-23).

### Horloge métier

Le code métier lit l'heure par `apps.core.horloge.maintenant()` et `aujourd_hui()`, jamais directement. En démonstration, `AYKAN_INSTANT_DEMO=2026-11-05T10:42` fige « aujourd'hui » au jeudi 5 novembre 2026 ; en production, ce réglage est vide. Fuseau `Africa/Abidjan`.

### Typographie française

Les filtres de `apps/core/templatetags/typo.py` posent les espaces insécables : `fcfa` (`750 000 FCFA`), `milliers`, `typo_fr` (espace avant `:` `;` `?` `!` `%`, références `CMD-0014` ou `RG-15` jamais coupées). Les gabarits n'écrivent jamais ces espaces à la main.

## 4. Modèle de données

Le modèle suit `uml/02-classes.puml` (v2.1). Les montants notés `Decimal` dans l'UML sont des entiers.

| App | Modèles |
| --- | --- |
| `core` | `JournalAction`, `Parametres`, `Sequence`, `SaisieHorsLigne` |
| `accounts` | `Utilisateur` (rôle = groupe Django) |
| `catalog` | `Produit`, `PrixPalier`, `MatierePremiere`, `Fournisseur` |
| `clients` | `Client`, `Invitation` |
| `stock` | `MouvementStock`, `Casse`, `Inventaire` |
| `orders` | `Commande`, `LigneCommande`, `Devis`, `LigneDevis` |
| `deliveries` | `Camion`, `Chauffeur`, `Livraison`, `LigneLivraison` |
| `payments` | `Facture`, `Creance`, `Encaissement`, `Relance` |

Énumérations : `TypeClient`, `Categorie`, `Unite`, `StatutCommande`, `ModeReception`, `ModeReglement`, `CanalCommande`, `StatutDevis`, `StatutLivraison`, `TypeMouvement`, `TypeCasse`, `StatutFacture`, `CanalRelance`, `Action` (journal).

### Écarts avec le diagramme de classes

Chaque écart est un ajout justifié par une règle ou par le jeu de données ; aucune classe de l'UML n'est retirée.

- **Classes ajoutées** :
  - `Parametres` : réglages de l'administrateur (validité des devis, seuil d'écart d'inventaire, capacité d'un camion, délai de paiement par défaut, seuil de retard fort, validité d'un lien d'invitation). Le plan en prévoyait trois.
  - `Sequence` : numérotation sous verrou (RG-23).
  - `SaisieHorsLigne` : trace des saisies du terrain, pour l'idempotence (NF-06).
  - `Invitation` : lien d'inscription au portail, signé, à usage unique et à durée limitée (F-04).
- **Statut ajouté** : « Livrée partiellement » dans `StatutCommande` (RG-13, plan § 3.2).
- **Champs ajoutés** :
  - `Commande` : canal de réception, moyen de paiement prévu, adresse de livraison, date souhaitée, validation, motif de refus, accord de crédit (F-23, F-30, RG-15) ;
  - `Facture` : client et échéance ;
  - `Encaissement` : facture, montant remis, écart résolu, confirmation (RG-16, F-44) ; chauffeur et canal facultatifs, car une société qui paie au bureau ne passe pas par un chauffeur ;
  - `Inventaire` : validation (l'ajustement et l'alerte partent à la validation, RG-08) ;
  - `Casse` : date et mouvement de sortie lié ;
  - `Camion` : indisponibilité ;
  - `Livraison` : heure prévue, chargement, confirmation, `tour_intermediaire` (livraison en plusieurs tours) et `remise_au_depot` ;
  - `Creance` : note de suivi. Le retard n'est pas stocké : il se calcule chaque jour.
- **Multiplicités** : une livraison remise au client au dépôt n'a ni camion ni chauffeur (0..1 au lieu de 1).
- **Casse de stockage ou de chargement** : elle crée un mouvement `SORTIE`, relié à la `Casse`, faute de type « casse » dans `TypeMouvement`.

## 5. Rôles et permissions

Six groupes Django portent les rôles : Gérant, Administrateur, Commercial, Magasinier, Chauffeur, Client.

- **Séparation des tâches** (RG-09, RG-22) :
  - le gérant décide et contrôle, sans saisir ;
  - l'administratrice règle les comptes, les prix et les plafonds ;
  - la commerciale saisit les commandes et confirme les encaissements ;
  - le magasinier tient le stock ;
  - le chauffeur livre et encaisse.
  - Celui qui encaisse ne confirme pas son propre encaissement.
- **Gardes côté serveur** : décorateur `role_requis` sur chaque vue, contrôle du rôle dans chaque service, et tests qui appellent chaque écran avec chaque rôle.
- **Menus par rôle** : `apps/core/navigation.py` donne à chacun ses écrans et son écran d'arrivée.
- **Journal d'audit** (F-05) : qui, quoi, sur quel objet, quand, avec le détail (avant → après). Le gérant le consulte et le filtre.

## 6. Hors ligne (NF-06)

Seuls le chauffeur et le magasinier travaillent hors ligne : confirmation de livraison, encaissement, incident, sortie, casse.

### Service worker (`templates/sw.js`)

- **Installation** : il met en cache l'app shell (styles, scripts, police, icônes) en le demandant au serveur (`cache: "reload"`), sous la version `AYKAN_VERSION_HORS_LIGNE`. Changer cette version force les téléphones à reprendre les fichiers.
- **Pages** : réseau d'abord ; sans réseau, la dernière version vue. La tournée demande à l'avance de garder ses pages de confirmation.

### File d'attente (`static/aykan/js/hors-ligne.js`)

- Chaque saisie reçoit sur le téléphone un identifiant `uuid_client` et son heure, puis entre dans une file IndexedDB.
- Avec du réseau, la saisie part en ligne avec sa clé ; si l'envoi échoue, elle rejoint la file avec la même clé. Au retour du réseau, la file part dans l'ordre et se relance toutes les 15 secondes.
- **Idempotence** : le serveur garde chaque `uuid_client` reçu (`SaisieHorsLigne`, valeur unique en base). Un renvoi ne crée jamais de doublon : il reçoit la réponse « déjà reçue » (HTTP 200), et rien n'est refait. Une saisie enregistrée reçoit 201, un refus métier ou une saisie illisible 422.
- **Erreurs** :
  - un refus métier (HTTP 422) retire la saisie et affiche la raison ;
  - un serveur hors d'atteinte (pas de réponse, 502, 503, 504) laisse la file attendre ;
  - toute autre erreur, au troisième échec, met la saisie de côté sur le téléphone (« Saisie à revoir avec le bureau », Réessayer ou Retirer) pour ne pas bloquer les suivantes.
- **Indicateur** `ak-reseau` : en ligne ou hors ligne, avec le nombre de saisies en attente.

### API de synchronisation (`/api/terrain/`)

| Méthode, adresse | Rôle | Effet |
| --- | --- | --- |
| `GET etat/` | Chauffeur, magasinier | Session ouverte ? Jeton CSRF à jour, heure du serveur |
| `POST livraisons/<uuid>/confirmation/` | Chauffeur | Quantités livrées par ligne, écarts, preuve (signature ou photo), encaissement joint (F-38, F-42, RG-12) |
| `POST livraisons/<uuid>/incident/` | Chauffeur | Incident signalé sur place (F-40) |
| `POST encaissements/` | Chauffeur | Encaissement après la livraison (F-42) |
| `POST sorties/` | Magasinier | Sortie au chargement d'une commande validée (F-16, RG-10) |
| `POST casses/` | Magasinier | Casse de stockage ou de chargement (F-15, RG-06) |

L'API est réservée à ces saisies. Elle exige une session ouverte et le jeton CSRF, et appelle les mêmes services que les écrans : les règles sont les mêmes en ligne et hors ligne. L'heure de saisie vient du téléphone ; absente, illisible ou incohérente (plus de 5 minutes d'avance ou de 7 jours de retard), elle est ramenée à l'heure du serveur.

## 7. Documents PDF

WeasyPrint rend les gabarits de `templates/documents/` avec la feuille `documents.css` : bon de commande, bon de livraison (ou de remise au dépôt), facture, devis, rapport mensuel. Un document ne s'ouvre qu'aux personnes concernées : l'équipe du bureau, le client de la commande, le chauffeur de la livraison. Un refus est journalisé.

## 8. Sécurité (NF-01, NF-02, NF-11)

- **Mots de passe** hachés (réglages Django par défaut), avec les validateurs de Django. Mot de passe provisoire à changer à la connexion suivante : un intergiciel bloque toute autre page d'ici là.
- **Tentatives de connexion** limitées (`apps.accounts.backends.ConnexionLimitee`) :
  - 5 échecs en 15 minutes bloquent un identifiant ;
  - 20 échecs en 15 minutes bloquent une adresse ;
  - chaque essai bloqué est journalisé.
- **Sessions** : expiration après 30 minutes d'inactivité et à la fermeture du navigateur ; cookies `HttpOnly`, et `Secure` en production.
- **CSRF** sur tous les formulaires et sur l'API.
- **En-têtes** :
  - `Content-Security-Policy` stricte (`default-src 'self'`, aucun script ni style en ligne) et `Permissions-Policy` (ni micro, ni position, ni paiement ; l'appareil photo reste permis pour la photo du bon signé) ;
  - `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin` ;
  - en production, HTTPS imposé et HSTS (30 jours).
- **Portail privé** :
  - accès par lien d'invitation signé, à usage unique et à durée limitée ;
  - balise `noindex` et en-tête `X-Robots-Tag` sur toutes les pages ;
  - aucune page publique ;
  - consentement explicite à la création du compte (loi ivoirienne n° 2013-450).
- **Preuves de livraison** : jamais servies directement depuis `media/`. Elles passent par une vue qui vérifie les droits.
- **Administration Django** en lecture seule pour les modèles métier.
- **Données** : toutes fictives. Aucun secret dans le code : `.env` (non versionné) porte la clé secrète, la base et le mot de passe des comptes de démonstration.

## 9. Exploitation

| Commande | Rôle |
| --- | --- |
| `python manage.py seed_demo` | Recharge le jeu de démonstration (efface les données de démonstration) |
| `python manage.py sauvegarder` | Sauvegarde la base (`pg_dump`) et les preuves (`media/`) dans `sauvegardes/`, garde les 30 dernières |
| `python manage.py restaurer` | Restaure une sauvegarde |
| `python manage.py taches_du_jour` | Tâches de la nuit, dont l'expiration des devis (RG-20) |
| `python manage.py tracabilite` | Régénère `docs/TRACABILITE.md` à partir du cahier des charges et des tests |
| `python manage.py servir_https` | Sert l'application en HTTPS sur le réseau local, pour l'essayer sur un vrai téléphone |

La nuit, `exploitation/crontab.txt` (serveur) ou `exploitation/fr.aykan.sauvegarde.plist` (Mac) lance les tâches du jour puis la sauvegarde. En production : `config.settings.prod`, gunicorn, whitenoise avec empreinte des fichiers, cache sur disque partagé par les processus, journal d'erreurs dans `var/journaux`. Les repères de mise en production sont dans le [README](../README.md).
