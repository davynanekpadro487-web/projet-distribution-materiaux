# Tests et qualité — AYKAN Gestion

Ce document dit comment l'application est vérifiée : ce que couvrent les tests, comment les lancer, et les contrôles de qualité passés à chaque étape. État au 4 décembre 2026.

## 1. En chiffres

| Mesure | Valeur |
| --- | --- |
| Tests automatiques (`pytest`) | 899, tous verts |
| Couverture du code des applications | 93 % |
| Couverture des services (logique métier) | 94 % (objectif du plan : 80 %) |
| Essais de bout en bout dans de vrais moteurs de navigateur | 35 : 26 passent, 9 sautés faute de Firefox sur le poste |
| Règles de gestion RG-01 à RG-23 sans test | aucune |
| Besoins F-01 à F-50 sans test | un seul, F-35 (notifications), hors périmètre |

Tests par application :

| App | Tests | App | Tests |
| --- | --- | --- | --- |
| `core` | 578 | `orders` | 43 |
| `deliveries` | 65 | `payments` | 42 |
| `accounts` | 57 | `stock` | 30 |
| `catalog` | 25 | `clients` | 24 |
| `dashboard` | 24 | `portal` | 11 |

`core` en compte le plus, car la typographie de chaque écran y est vérifiée écran par écran et rôle par rôle.

## 2. Outils

- **pytest** et **pytest-django** : les tests tournent sur PostgreSQL, comme l'application (jamais SQLite), dans une base de test réutilisée d'un lancement à l'autre (`--reuse-db`).
- **factory_boy** : fabriques d'utilisateurs, de produits, de paliers et de clients (`conftest.py`).
- **pytest-cov** (coverage) : mesure de couverture.
- **Playwright**, facultatif : essais dans WebKit (Safari), Chromium (Chrome), Gecko (Firefox) et le vrai Google Chrome du poste.

## 3. Ce que vérifient les tests

### Nommage : chaque test cite le cahier des charges

Le nom du test, sa docstring ou celle de son fichier citent la règle, le besoin ou l'exigence vérifiés :

```text
test_rg15_commande_differee_bloquee_au_dela_du_plafond
test_f36_planifier_une_commande_a_l_ecran
test_nf06_nouvelle_version_du_cache_prise_au_serveur
```

La commande `python manage.py tracabilite` lit ces références et produit la [matrice de traçabilité](TRACABILITE.md) : pour chaque règle, besoin et exigence, ses écrans et ses tests.

### Les familles de tests

| Famille | Exemples de fichiers | Ce qui est vérifié |
| --- | --- | --- |
| Règles métier (services) | `test_stock_disponible`, `test_commandes`, `test_prix`, `test_livraisons`, `test_creances`, `test_operations` | Chaque règle RG, ses cas limites et ses refus : stock disponible calculé, réservation, plafond de crédit, prix par palier puis remise, retours, écarts de caisse, factures et créances |
| Écrans | `test_ecrans_clients`, `test_ecrans_devis`, `test_ecrans_terrain`, `test_tableau_de_bord` | Chaque écran s'affiche avec les bons chiffres ; les formulaires refusent les saisies fausses avec un message clair (HTTP 400) |
| Rôles et sécurité | `test_roles`, `test_verrou_connexion`, `test_documents_proteges`, `test_politique_de_contenu`, `test_audit_acces`, `test_admin_lecture_seule` | Chaque écran appelé avec chaque rôle (403 hors du rôle, même par lien direct), verrou après 5 échecs, documents et preuves protégés, en-têtes de sécurité, administration en lecture seule |
| Données inaltérables | `test_tracabilite`, `test_casse_inalterable`, `test_journal` | Mouvements, casses, inventaires, encaissements, factures et journal ne se modifient ni ne se suppriment (RG-07) |
| Numérotation, horloge | `test_numerotation`, `test_horloge`, `test_date_facture` | Numéros sans doublon sous verrou (RG-23), « aujourd'hui » figé en démonstration |
| Typographie | `test_typo`, `test_typographie_ecrans` | Filtres `fcfa`, `milliers`, `typo_fr` ; aucun écran n'écrit d'espace ordinaire entre un nombre et son unité |
| Hors ligne et API | `test_api_terrain`, `test_hors_ligne`, `test_reseau_faible`, `test_saisies_illisibles`, `test_terrain` | Idempotence par `uuid_client` (un renvoi ne crée jamais de doublon), refus clairs (422) au lieu d'erreurs 500, service worker et version du cache |
| PDF | `test_ecrans_devis`, `test_livraisons`, `test_remise_depot` | Bons, factures et devis : rendus par WeasyPrint, ou par un faux moteur quand seul le contenu compte, avec les bonnes mentions |
| Exploitation | `test_sauvegarde`, `test_journal_erreurs`, `test_https_local` | Sauvegarde et restauration, journal d'erreurs en production, HTTPS sur le réseau local |
| Jeu de démonstration | `test_seed_demo` | `seed_demo` reproduit exactement `donnees/jeu-de-demonstration.md` : stock, commandes, factures, créances, alertes de 10:42 |
| Scénario de soutenance | `test_scenario_demonstration` | La journée du jeudi 5 novembre jouée en entier, comme dans le [scénario de démonstration](DEMONSTRATION.md), avec ses chiffres de fin de journée |

### Essais de bout en bout (marqueur `e2e`)

Ils pilotent de vrais navigateurs, sur téléphone simulé et au bureau :

| Profil | Moteur | Appareil |
| --- | --- | --- |
| `iphone-safari` | WebKit | iPhone |
| `android-chrome` | Chromium | Pixel 7 |
| `petit-android` | Chromium | Galaxy S8 (360 px, la largeur la plus courante sur le terrain) |
| `firefox-mobile` | Gecko | 390 px, écran tactile |
| `safari-bureau`, `firefox-bureau`, `chrome-bureau` | WebKit, Gecko, Google Chrome | Bureau, 1 440 px |

| Fichier | Scénario |
| --- | --- |
| `test_e2e_navigateurs` | Écrans principaux : pas de débordement horizontal, cibles tactiles de 44 px, police Inter chargée, calcul des prix à l'écran |
| `test_e2e_hors_ligne` | Le chauffeur livre CMD-0012 sans réseau à 11:05, puis la file part au retour du réseau, sans doublon |
| `test_e2e_reseau_faible` | Le téléphone se croit en ligne mais le serveur ne répond pas : la saisie part avec sa clé, repli sur la file, relance |
| `test_e2e_file_bloquee` | Une saisie que le serveur ne sait pas traiter ne bloque plus les suivantes |

Le détail des essais, le vrai Safari d'iOS dans le simulateur, les défauts trouvés et ce qui demande encore un vrai téléphone sont dans [Essais sur téléphones et navigateurs](ESSAIS-APPAREILS.md).

## 4. Lancer les tests

Depuis le dossier de l'application, l'environnement Python activé et PostgreSQL démarré :

```bash
pytest
```

```bash
pytest --cov=apps --cov-report=term-missing
```

```bash
pytest apps/orders/tests/test_commandes.py -k rg15
```

Essais de bout en bout, une fois Playwright installé :

```bash
pip install playwright
```

```bash
python -m playwright install webkit firefox chromium
```

```bash
pytest -m e2e -o addopts="--reuse-db"
```

Un essai dont le moteur manque sur le poste est sauté, pas compté en échec.

## 5. Contrôles de qualité à chaque étape

Après chaque modification, avant chaque commit :

```bash
black --check . && isort --check . && flake8
```

```bash
python manage.py check && python manage.py makemigrations --check --dry-run
```

```bash
pytest
```

| Outil | Réglage |
| --- | --- |
| black | lignes de 120 caractères (`pyproject.toml`) |
| isort | profil black, 120 caractères |
| flake8 | 120 caractères, règles compatibles avec black (`.flake8`) ; migrations exclues |
| `manage.py check` | configuration Django sans avertissement |
| `makemigrations --check` | aucun changement de modèle sans migration |

## 6. Vérification dans le navigateur

Les tests ne voient pas l'écran. Chaque écran livré a aussi été regardé dans le navigateur, au bureau (1 440 px) et sur téléphone (390 px), avec le compte du rôle concerné et le jeu de démonstration (`python manage.py seed_demo`). Il a été comparé à sa [maquette](../maquettes/html/) : mêmes libellés, mêmes composants `ak-*`, mêmes chiffres.

## 7. Limites connues

- **Firefox** : ses essais sont sautés tant que Firefox n'est pas installé sur le poste ; le moteur Gecko de Playwright les couvre quand il est présent.
- **Vrai téléphone** : l'appareil photo, le vrai mode avion, un réseau faible réel, le plein soleil et un Android d'entrée de gamme ne s'essaient que sur un vrai iPhone ou un vrai Android (procédure dans [Essais sur téléphones et navigateurs](ESSAIS-APPAREILS.md), § 4).
- **Charge** : aucun test de charge ; l'application vise une petite équipe et quelques dizaines de clients. Le tableau de bord est mesuré : chaque période s'affiche en moins d'une seconde sur le jeu de démonstration.
