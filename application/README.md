# AYKAN Gestion

Application de gestion d'**AYKAN SARL-U**, fabricant et distributeur de briques et de pavés à Abidjan. Elle couvre la production, le stock, les commandes et les devis, les livraisons, les encaissements, les créances, ainsi qu'un portail client privé.

Projet d'examen de l'IIT, Génie Logiciel, sujet n° 18. Encadrant : M. Sedrick KOUAGNI. Réalisé par Davyna NEKPADRO.

> **Données fictives.** Le patron d'AYKAN ne partage ni ses chiffres ni ses clients. Tous les noms, montants et quantités de ce dépôt sont inventés, pour les tests et la démonstration.

## Le problème et la solution

**Le problème.** Aujourd'hui, tout passe par des cahiers papier, des appels et des messages WhatsApp. Le stock réel n'est jamais connu avec certitude, et une commande peut être promise sans marchandise disponible. L'argent encaissé par les chauffeurs se rapproche mal de ce qui arrive au bureau, et les créances des sociétés se suivent de mémoire.

**La solution.** Une application web unique, organisée par rôle :

- **Gérant** : tableau de bord, alertes, accords de crédit, journal des actions.
- **Administrateur** : comptes et rôles, catalogue et prix, plafonds de crédit, camions, paramètres.
- **Commercial** : commandes et devis, clients, planification des livraisons, rapprochement des encaissements, créances.
- **Magasinier** : production, casse, sorties, inventaire.
- **Chauffeur** : tournée du jour sur mobile, avec confirmation de livraison et encaissement, y compris hors ligne.
- **Client** : portail privé sur mobile pour consulter le catalogue, commander, suivre ses commandes et retrouver ses factures.

Le stock disponible est toujours calculé à partir des mouvements (RG-01). Rien ne s'efface : une correction est un nouveau mouvement justifié (RG-07). Chaque action sensible est tracée dans le journal (F-05).

## Stack

| Couche | Choix |
| --- | --- |
| Langage, framework | Python 3.12, Django 5.2 LTS |
| Base de données | PostgreSQL 16, en développement comme en production |
| Interface | Gabarits Django et HTMX 2.0, hébergé localement (aucun CDN) |
| Synchronisation hors ligne | Django REST Framework, réservé aux saisies du terrain |
| PDF | WeasyPrint |
| Tests | pytest, pytest-django, factory_boy, coverage |
| Production | gunicorn, whitenoise |

Les dépendances sont épinglées avec pip-tools (`requirements.in` → `requirements.txt`).

## Installation (macOS, Apple Silicon)

L'application se trouve dans le dossier `application/` du dépôt ; toutes les commandes se lancent depuis ce dossier :

```bash
git clone https://github.com/davynanekpadro487-web/projet-distribution-materiaux.git
```

```bash
cd projet-distribution-materiaux/application
```

1. Installer les outils :
   ```bash
   brew install python@3.12 postgresql@16 pango plantuml
   ```
2. Démarrer PostgreSQL :
   ```bash
   brew services start postgresql@16
   ```
3. Créer l'utilisateur et la base. Choisissez votre propre mot de passe à la place de `mot-de-passe` :
   ```bash
   psql -d postgres -c "CREATE ROLE aykan LOGIN CREATEDB PASSWORD 'mot-de-passe';" -c "CREATE DATABASE aykan OWNER aykan;"
   ```
4. Créer l'environnement Python et installer les dépendances :
   ```bash
   python3.12 -m venv .venv
   ```
   ```bash
   source .venv/bin/activate
   ```
   ```bash
   pip install -r requirements.txt
   ```
5. Configurer l'environnement :
   ```bash
   cp .env.example .env
   ```
   Renseignez ensuite `SECRET_KEY`, `DATABASE_URL` et `DEMO_PASSWORD` dans `.env`.
6. Appliquer les migrations et charger la démonstration :
   ```bash
   python manage.py migrate
   ```
   ```bash
   python manage.py seed_demo
   ```
7. Lancer le serveur, puis ouvrir http://127.0.0.1:8000 :
   ```bash
   python manage.py runserver
   ```
8. Lancer les tests (l'essai hors ligne dans Chrome est exclu par défaut, voir plus bas) :
   ```bash
   pytest
   ```
9. Vérifier la qualité du code (plan de développement §11) : `black` met en forme, `isort` trie les imports et `flake8` vérifie le respect de PEP 8. Les trois sont réglés pour des lignes de 120 caractères, dans `pyproject.toml` et `.flake8`.
   ```bash
   black . && isort . && flake8
   ```

`AYKAN_INSTANT_DEMO=2026-11-05T10:42` fixe « aujourd'hui » au jeudi 5 novembre 2026 à 10:42 : c'est l'état chargé par `seed_demo`. En production, cette variable reste vide.

## Sauvegarde et restauration (NF-08)

Une sauvegarde contient la base (`pg_dump`, format personnalisé) et les preuves de livraison (`media/`). Elle est écrite dans `sauvegardes/`, et les 30 dernières sont gardées.

- Sauvegarder maintenant :
  ```bash
  python manage.py sauvegarder
  ```
- Vérifier la dernière sauvegarde, sans toucher à la base active : elle est restaurée dans une base séparée, `aykan_restauration`.
  ```bash
  python manage.py restaurer
  ```
- Restaurer pour de bon, dans la base active, qui sera remplacée :
  ```bash
  python manage.py restaurer sauvegardes/aykan-AAAAMMJJ-HHMMSS.dump --base aykan --confirmer
  ```
  Pour les preuves de livraison, décompresser l'archive `aykan-media-…tar.gz` du même horodatage à la racine du projet.
- Planifier chaque nuit à 02:00, avec les tâches du jour (`python manage.py taches_du_jour` : devis périmés passés « Expiré », RG-20) :
  - sur le Mac : `exploitation/fr.aykan.sauvegarde.plist` (launchd) ;
  - sur un serveur Linux : `exploitation/crontab.txt`.

Restauration testée le 30/11/2026 : commandes, mouvements de stock, factures et comptes identiques dans la base restaurée. Le journal avait une ligne de moins, la trace de la sauvegarde elle-même, écrite après le dump.

## Mise en production (repères)

Pas de déploiement prévu pour l'examen. Si l'application est mise en service :

- `DJANGO_SETTINGS_MODULE=config.settings.prod`, `ALLOWED_HOSTS`, `SECRET_KEY` et `DATABASE_URL` dans `.env` ; `AYKAN_INSTANT_DEMO` vide.
- Derrière un proxy (nginx), `AYKAN_DERRIERE_PROXY=1` : l'adresse du poste, utilisée par le verrou des connexions (5 échecs en 15 minutes par identifiant, 20 par adresse), est alors lue dans `X-Forwarded-For`.
- Le serveur écrit dans `var/` (ignoré par git) : `var/cache` (compteurs du verrou, partagés par les processus de gunicorn) et `var/journaux` (`aykan.log`, et `erreurs.log` pour les erreurs 500 avec leur trace). Emplacements réglables : `AYKAN_DOSSIER_CACHE`, `AYKAN_DOSSIER_JOURNAUX`.
- Les preuves de livraison (`media/`) ne sont jamais servies directement : elles passent par l'application, qui vérifie les droits (Q39). Le serveur web ne doit pas publier `media/`.
- Chaque page porte une politique de contenu stricte (`Content-Security-Policy`) : aucun script ni style écrit dans une page. Un réglage de mise en page se fait par une classe de `static/aykan/utilitaires.css` ou `app.css`, un comportement par un fichier de `static/aykan/js/`.

## Comptes de démonstration

Tous les comptes partagent le mot de passe `DEMO_PASSWORD` de votre fichier `.env`. Il n'est écrit nulle part dans le code.

| Rôle | Identifiant | Nom | Arrive sur |
| --- | --- | --- | --- |
| Gérant | `s.aka` | Serge Aka | Tableau de bord |
| Administrateur | `a.coulibaly` | Awa Coulibaly | Comptes et rôles |
| Commercial | `m.kouassi` | Marie Kouassi | Commandes |
| Magasinier | `p.nguessan` | Paul N'Guessan | Stock |
| Chauffeur | `i.kone` | Koné Ibrahim (camion AB-1234-CI) | Tournée du jour (mobile) |
| Chauffeur | `m.traore` | Traoré Moussa (camion AB-5678-CI) | Tournée du jour (mobile) |
| Chauffeur | `y.kouame` | Kouamé Yao | Compte désactivé, historique conservé |
| Client | `kouadio.batiment` | Kouadio Bâtiment | Catalogue du portail (mobile) |
| Client | `riviera.sud`, `lagune.btp`, `aya.koffi` | Autres clients du portail | Catalogue du portail |
| Client | `sci.palmiers` | SCI Les Palmiers | Compte en attente de validation |

## Ce que fait l'application (Sprints 0 à 4)

- **Équipe** : comptes et rôles, mot de passe provisoire, journal des actions, recherche (Ctrl K), seuils et alertes.
- **Catalogue et clients** :
  - produits, prix par palier, matières premières et fournisseurs ;
  - clients, plafonds, remises, invitations au portail et validation des comptes.
- **Stock** : état réservé et disponible, production et casse, inventaire tournant sur mobile, sorties au chargement, remise des retraits au dépôt contre signature.
- **Commandes et devis** :
  - saisie avec prix calculés (catalogue, puis palier, puis remise) ;
  - validation avec réservation, accords de crédit du gérant ;
  - devis valables 15 jours, transformés en commande aux prix du devis.
- **Livraisons et paiements** :
  - planification des camions, en plusieurs tours si la commande dépasse un camion, tournée du chauffeur, confirmation avec signature ou photo ;
  - facture à la livraison, rapprochement des encaissements, créances et relances.
- **Pilotage** : tableau de bord du gérant, alertes, rapport mensuel en PDF ou CSV.
- **Documents PDF** : facture, bon de commande, bon de livraison, devis.
- **Portail client** : catalogue et panier, commande, suivi, factures, contact et adresse modifiables par le client.
- **Hors ligne** : le chauffeur (confirmation, encaissement) et le magasinier (sortie, casse) saisissent sans réseau. Les saisies partent toutes seules, dans l'ordre et sans doublon, au retour du réseau.

### Essayer le mode hors ligne

1. Se connecter en `i.kone` et ouvrir la tournée une première fois, réseau actif.
2. Couper le réseau (mode avion, ou « Offline » dans les outils du navigateur), puis confirmer la livraison de CMD-0012. L'indicateur affiche « Hors ligne » et le nombre de saisies en attente.
3. Rétablir le réseau : la saisie part toute seule et la facture FAC-0101 est émise.

Le service worker ne fonctionne qu'en HTTPS ou sur `localhost`.

### Essayer sur un vrai téléphone (HTTPS sur le réseau local)

Un téléphone n'est pas `localhost` : pour le mode hors ligne, il lui faut HTTPS, avec un certificat auquel il fait confiance. `python manage.py servir_https` crée une autorité de certification locale avec openssl, puis sert l'application en HTTPS sur l'adresse du Mac. Tout reste sur votre réseau : aucun service extérieur, aucune adresse publique.

À faire sur un Wi-Fi de confiance (chez soi, pas un Wi-Fi public) : pendant l'essai, toute personne connectée au même réseau peut ouvrir la page de connexion.

**1. Une seule fois : installer l'autorité sur le téléphone.** Sur le Mac :

```bash
python manage.py servir_https --partager-ca
```

La commande affiche une adresse du type `http://192.168.1.20:8001/aykan-ca.crt`. Ouvrez-la sur le téléphone, connecté au même Wi-Fi. Si macOS demande d'autoriser Python à accepter des connexions entrantes, acceptez.

- **iPhone** (Safari) :
  1. Autorisez le téléchargement du profil.
  2. Réglages → Profil téléchargé → Installer.
  3. Réglages → Général → Informations → Réglages des certificats → activez la confiance pour « AYKAN Gestion - essais locaux ».
- **Android** (Chrome) : Paramètres → Sécurité → Chiffrement et identifiants → Installer un certificat → Certificat CA → `aykan-ca.crt`. Les noms des menus changent selon la marque.

Arrêtez ensuite la commande avec Ctrl C.

**2. À chaque essai.** Sur le Mac :

```bash
python manage.py servir_https
```

Ouvrez l'adresse affichée (`https://…:8443/`) sur le téléphone. Si l'adresse du Mac a changé, le certificat du serveur est refait tout seul ; l'autorité installée sur le téléphone reste valable un an. L'horloge de démonstration part du lancement, comme avec `runserver --noreload`.

Pour essayer le hors ligne, ouvrez la tournée une première fois avec le réseau, puis passez le téléphone en mode avion.

**Après les essais**, retirez l'autorité du téléphone :

- iPhone : Réglages → Général → VPN et gestion de l'appareil.
- Android : Chiffrement et identifiants → Identifiants de l'utilisateur.

Sa clé (`.https/ca.key`) reste sur le Mac et ne doit jamais être partagée : elle permettrait de se faire passer pour n'importe quel site auprès d'un téléphone qui fait confiance à l'autorité.

Le même scénario existe en essai automatique : connexion, tournée, coupure du réseau, confirmation signée, retour du réseau, puis vérification qu'une seule facture FAC-0101 a été émise. Il tourne dans Chrome au bureau et dans des téléphones simulés : Safari d'iPhone (WebKit), Chrome d'Android, petit Android de 360 px. D'autres essais parcourent chaque écran dans Safari, Chrome et Firefox. Ils sont facultatifs et demandent Playwright et ses moteurs, qui ne sont pas dans `requirements.txt` :

```bash
pip install playwright
```

```bash
python -m playwright install webkit firefox chromium
```

```bash
pytest -m e2e -o addopts="--reuse-db"
```

Le détail, l'essai dans le vrai Safari d'iOS (simulateur de Xcode) et la liste de ce qui demande encore un vrai téléphone sont dans [Essais sur téléphones et navigateurs](docs/ESSAIS-APPAREILS.md).

## Cadrage

- [Cahier des charges v2.1](docs/01-cahier-des-charges.md) : besoins F-01 à F-50, règles RG-01 à RG-23 et exigences NF-01 à NF-11.
- [PRD](docs/02-prd.md), [plan de développement](docs/03-plan-developpement.md), [design UI/UX](docs/04-design-ui-ux.md).

## Documentation

- [Guide d'utilisation par rôle](docs/GUIDE-UTILISATION.md) : les gestes du quotidien du gérant, de l'administratrice, de la commerciale, du magasinier, du chauffeur et du client.
- [Scénario de démonstration](docs/DEMONSTRATION.md) : la journée du jeudi 5 novembre jouée en direct pour la soutenance. Le test `apps/dashboard/tests/test_scenario_demonstration.py` joue la même journée et vérifie ses chiffres.
- [Essais sur téléphones et navigateurs](docs/ESSAIS-APPAREILS.md) : appareils simulés, vrai Safari d'iOS, défauts trouvés, ce qui reste à essayer sur un vrai téléphone.
- [Traçabilité](docs/TRACABILITE.md) : chaque règle, besoin et exigence du cahier des charges, avec ses écrans et ses tests. À régénérer après une modification : `python manage.py tracabilite`.
- [Architecture technique](docs/ARCHITECTURE.md) : les 10 applications, les services, le modèle de données et ses écarts avec l'UML, le hors ligne et son API, la sécurité, l'exploitation.
- [Tests et qualité](docs/TESTS-QUALITE.md) : ce que vérifient les 900 tests et les essais dans les navigateurs, comment les lancer, les contrôles de qualité.
- [Conventions de développement](docs/CONVENTIONS.md) : langue, sources de référence, pile, architecture, design, typographie, sécurité et méthode de travail.

## Modélisation

Les sources PlantUML sont dans `uml/`. Pour les rendre :

```bash
plantuml -tsvg -o rendus uml/*.puml
```

**Diagramme de classes**

![Diagramme de classes](uml/rendus/classes.svg)

**Diagramme de cas d'utilisation**

![Diagramme de cas d'utilisation](uml/rendus/cas-utilisation.svg)

**Diagrammes d'activité**

![Activité : de la commande à l'encaissement](uml/rendus/act-commande.svg)

![Activité : production et casse](uml/rendus/act-production.svg)

![Activité : traitement d'une créance](uml/rendus/act-creance.svg)

**Diagrammes de séquence** : [passer et valider une commande](uml/rendus/seq-commande.svg), [sortie, livraison hors ligne et encaissement](uml/rendus/seq-livraison.svg), [encaissement et rapprochement](uml/rendus/seq-encaissement.svg), [inventaire avec écart](uml/rendus/seq-inventaire.svg), [retour ou refus à la livraison](uml/rendus/seq-retour.svg).

## Maquettes

Les 20 écrans validés se trouvent dans [`maquettes/`](maquettes/). Les fichiers HTML s'ouvrent hors ligne dans un navigateur, et les mêmes écrans existent en PNG dans `maquettes/captures/`.

---

Données fictives : ce dépôt ne contient aucune donnée réelle d'AYKAN SARL-U ni de ses clients.
