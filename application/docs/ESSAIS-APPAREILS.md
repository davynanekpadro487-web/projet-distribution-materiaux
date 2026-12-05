# Essais sur téléphones et navigateurs

Les essais unitaires (`pytest`) passent par le client de test de Django : ils ne voient ni le navigateur, ni l'écran, ni le doigt. Ce document dit ce qui est vérifié dans de vrais moteurs de navigateur, comment le relancer, et ce qui demande encore un vrai téléphone.

## 1. Essais automatiques dans Safari, Chrome et Firefox

Facultatifs (marqueur `e2e`) : ils demandent Playwright, qui n'est pas dans `requirements.txt`, et ses moteurs.

```bash
pip install playwright
```

```bash
python -m playwright install webkit firefox chromium
```

```bash
pytest -m e2e -o addopts="--reuse-db"
```

Environ 3 minutes. Pour un seul appareil : `pytest -m e2e -o addopts="--reuse-db" -k iphone`. Un moteur absent fait sauter ses essais sans les faire échouer.

### Appareils simulés

| Profil | Moteur | Ce qu'il représente | Écran |
| --- | --- | --- | --- |
| `iphone-safari` | WebKit | Safari d'iPhone (sur iPhone, tous les navigateurs utilisent WebKit) | 393 px, tactile, densité 3 |
| `android-chrome` | Chromium | Chrome d'un Android récent (Pixel 7) | 412 px, tactile |
| `petit-android` | Chromium | Android d'entrée de gamme (Galaxy S8), la largeur la plus courante sur le terrain | 360 px, tactile |
| `firefox-mobile` | Gecko | Firefox sur téléphone | 390 px, tactile |
| `safari-bureau` | WebKit | Safari sur Mac | 1 440 px |
| `firefox-bureau` | Gecko | Firefox au bureau | 1 440 px |
| `chrome-bureau` | Google Chrome du poste | Chrome au bureau | 1 440 px |

Chaque profil reprend la taille d'écran, la densité, le tactile et l'agent utilisateur de l'appareil, en français et à l'heure d'Abidjan (`apps/core/tests/navigateurs.py`).

### Ce qui est vérifié

| Essai | Profils | Vérifications |
| --- | --- | --- |
| `test_nf04_terrain_et_portail_sur_telephone` | téléphones | Chauffeur (5 écrans), magasinier (4), client (5), connectés par le formulaire. Sur chaque écran : réponse 200 ; aucune erreur JavaScript ni console ; aucune ressource en échec ; pas de défilement en largeur ; cibles tactiles d'au moins 44 px ; police Inter chargée, espace fine des milliers comprise. |
| `test_nf04_ecrans_du_bureau` | bureau | Gérant, administratrice et commerciale (19 écrans) : mêmes contrôles, sans la règle des 44 px. |
| `test_rg21_apercu_du_prix_recalcule_en_direct` | bureau | Saisie d'une commande au clavier : l'aperçu HTMX passe de 400 000 (prix catalogue) à 1 875 000 (palier dès 5 000 pièces). |
| `test_nf06_livraison_confirmee_sans_reseau_puis_synchronisee` | Chrome au bureau et téléphones | Scénario de 11:05. Tournée ouverte avec le réseau, coupure, confirmation de CMD-0012 depuis le cache, signature et photo du bon de 3 Mo, file d'attente, retour du réseau, puis une seule facture FAC-0101 et un seul encaissement de 738 000. La photo est réduite sur le téléphone avant d'entrer dans la file (moins de la moitié de son poids) et gardée en JPEG par le serveur (audit A2). Sur Android, la signature est tracée au doigt (événements tactiles). |
| `test_nf06_q58_serveur_injoignable_la_saisie_attend_puis_part_seule` | Chrome au bureau, iPhone, Android, Firefox | Réseau présent (`navigator.onLine` vrai) mais envois coupés : la confirmation de CMD-0012 rejoint la file, l'indicateur affiche « Réseau instable · en attente » et 1. Le serveur revient sans événement « en ligne » : la relance périodique l'envoie, une seule FAC-0101, un seul encaissement de 750 000. |
| `test_nf06_q58_reponse_perdue_pas_de_double_encaissement` | mêmes profils | Le serveur enregistre la confirmation, la réponse se perd : la file la renvoie avec la même clé, le serveur répond « déjà reçue ». Une seule facture, un seul encaissement, aucun refus affiché. |
| `test_nf06_casse_envoyee_en_ligne_avec_sa_cle` | mêmes profils | Réseau normal : la casse du magasinier part en ligne avec sa clé, le message de réussite s'affiche. |
| `test_nf06_a3_saisie_en_erreur_mise_de_cote_les_suivantes_partent` | mêmes profils | Deux saisies en file (confirmation de CMD-0012, incident sur CMD-0013). Le serveur plante (500) sur la confirmation : trois essais, puis elle est mise de côté (« Saisie à revoir avec le bureau ») et l'incident part. Serveur corrigé : **Réessayer** l'envoie, CMD-0012 est livrée (audit A3). |
| `test_nf06_a3_erreur_500_en_ligne_affichee_pas_mise_en_file` | mêmes profils | En ligne, une erreur 500 s'affiche sur la page ; le formulaire reste rempli et rien ne part dans la file (audit A3). |

## 2. Le vrai Safari d'iOS, dans le simulateur

Le simulateur d'iPhone de Xcode fait tourner le vrai Safari d'iOS, pas une imitation. Il atteint le `localhost` du Mac : pas besoin de HTTPS, le service worker fonctionne.

Pour refaire l'essai :

1. Lancez `python manage.py runserver --noreload`.
2. Ouvrez Xcode → Open Developer Tool → Simulator.
3. Dans Safari, ouvrez `http://localhost:8000`.

Essai du 02/12/2026 sur un iPhone 17 (iOS 27.2, Safari 27.2), en `i.kone` :

- Connexion : la police, le filet or et les champs de 44 px s'affichent comme sur la maquette.
- Tournée du jour : indicateur « Synchronisé », 3 livraisons, 952 500 FCFA à encaisser.
- Confirmation de CMD-0012 : la signature au doigt (vrai geste tactile d'iOS) suit le doigt, et la page ne défile pas pendant le tracé.
- Service worker : installé, et la page de confirmation est gardée pour la coupure (deuxième lecture dans le journal du serveur).
- Bon de livraison PDF de CMD-0011 : il s'ouvre dans la visionneuse d'iOS, avec les accents et la mise en page.

Limite : le simulateur partage le réseau du Mac et n'a pas de mode avion. Le hors ligne sur iOS est donc couvert par l'essai WebKit (`iphone-safari`) et reste à faire sur un vrai iPhone.

## 3. Défauts trouvés et corrigés par ces essais

- **Hors ligne, page de confirmation introuvable.**
  - Cause : les pages portent `Vary: Accept-Language, Cookie`, et celles gardées à l'avance sont rangées sous leur seule adresse. Une navigation qui annonçait sa langue ne les retrouvait pas.
  - Effet : le chauffeur voyait « page pas ouverte avant la coupure » alors qu'elle était en cache.
  - Correction : `ignoreVary` dans `templates/sw.js`.
- **Écrans du magasinier, la page défilait en largeur sur téléphone.**
  - Cause 1 : un libellé masqué (`ak-cache`, en position absolue) sortait du cadre de défilement des tableaux.
  - Cause 2 : le bloc « nom, Mot de passe, Se déconnecter » de l'en-tête était plus large que l'écran.
- **Cibles tactiles de 40 px.** Les boutons et champs du terrain, du portail et des écrans de téléphone passent à 44 px (design §11).
- **`/favicon.ico` en 404** à chaque première visite. Une icône vide est déclarée : pas de logo, selon le design.
- **Réseau faible, saisie perdue (Q58).**
  - Cause : une saisie n'allait dans la file que si le téléphone se disait hors ligne. Sur un Wi-Fi sans Internet, il se croit en ligne ; l'envoi échouait et le navigateur affichait sa page d'erreur.
  - Correction : envoi en ligne avec une clé, repli sur la file avec la même clé, relance toutes les 15 secondes (décision Q58).
- **Nouvelle version du cache, ancien fichier (lot 5, 04/12).**
  - Cause : à l'installation d'une nouvelle version, le service worker demandait l'app shell sans contourner le cache HTTP du navigateur. En développement, où les fichiers n'ont pas d'empreinte dans leur nom, un `app.css` périmé était rangé sous la nouvelle version.
  - Effet : sur l'écran du bureau, la barre du bas du magasinier restait affichée, la règle qui la cache n'étant pas dans le fichier servi.
  - Correction : `cache: "reload"` à l'installation, dans `templates/sw.js`. En production, les noms portent une empreinte (`CompressedManifestStaticFilesStorage`) : le défaut ne s'y produisait pas.

## 4. Ce qui demande encore un vrai téléphone

Ce qu'aucun simulateur ne remplace :

- Le vrai mode avion.
- Un réseau faible.
- L'appareil photo.
- Le plein soleil.
- Un Android d'entrée de gamme et son navigateur (Chrome ancien, navigateur Samsung).

Avec `python manage.py servir_https` (voir le README, « Essayer sur un vrai téléphone »), compter une vingtaine de minutes par téléphone, idéalement un iPhone et un Android bon marché :

- [ ] Connexion, tournée, retour à la tournée : lisible en extérieur, boutons atteignables au pouce.
- [ ] Mode avion après avoir ouvert la tournée :
  - confirmer CMD-0012 avec signature et encaissement Wave ;
  - l'indicateur affiche « Hors ligne · en attente » et 1 ;
  - réseau rétabli, la saisie part seule ;
  - au bureau, une seule FAC-0101 et un seul encaissement.
- [ ] Photo du bon signé (champ « Ou une photo du bon signé ») : l'appareil photo s'ouvre et la photo arrive avec la livraison.
- [ ] Clavier numérique sur les quantités et les montants.
- [ ] Ajout à l'écran d'accueil (« Sur l'écran d'accueil » sur iPhone, « Installer l'application » sur Android) : l'application s'ouvre sans barre d'adresse.
- [ ] Magasinier : sortie et casse en mode avion, puis retour du réseau.
- [ ] Client : commande depuis le portail, puis facture PDF ouverte sur le téléphone.
- [ ] Serveur injoignable, Wi-Fi actif :
  - arrêter `servir_https` sur le Mac, puis confirmer CMD-0012 ;
  - l'indicateur affiche « Réseau instable · en attente » et 1 ;
  - relancer `servir_https` : la saisie part seule en moins de 15 secondes ;
  - au bureau, une seule FAC-0101 et un seul encaissement.
- [ ] Réseau très lent (une barre, ou 3G bridée) : une saisie sans réponse au bout de 30 secondes rejoint la file ; la page suivante peut mettre du temps à s'ouvrir (limite notée dans Q58).

## 5. Ce qui n'est pas fait, et pourquoi

- **Firefox** :
  - Le Firefox fourni par Playwright (version 159) ne démarre pas sur ce Mac (macOS 27.2.1). Il répond « Could not find profile folder », dans un terminal ordinaire aussi.
  - Les essais essaient ensuite le Firefox installé (`/Applications/Firefox.app`, protocole WebDriver BiDi). Ils l'utiliseront dès que Firefox sera installé depuis mozilla.org.
  - Jusque-là, les 4 essais Firefox sont sautés et signalés comme tels.
- **Android réel ou émulateur** :
  - Il faut l'Android SDK (plusieurs Go), absent du poste.
  - Les profils Chromium couvrent le moteur de Chrome, pas le navigateur Samsung ni les anciennes versions d'Android.
- **Fermes d'appareils en ligne** (BrowserStack, Sauce Labs…) : il faut un compte payant et un tunnel qui expose l'application à un tiers. C'est contraire au choix de n'avoir aucune visibilité publique (Q55).
