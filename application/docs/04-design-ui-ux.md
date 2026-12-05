# Design UI/UX — Application de gestion AYKAN SARL-U

2026-11-21 · Rédigé par Davyna Nekpadro

> Système de design et spécifications UI/UX de l'application. Objectif : **simple, intuitif, améliorateur de productivité**, sans aucun slop. Palette : **bleu ciel, blanc, doré avec effet métallique** (le doré en accent uniquement). Valeurs en hex et recette CSS fournies pour une implémentation directe. Ce document décrit le rendu ; il ne l'affiche pas.

## 1. Principes directeurs

Trois intentions gouvernent chaque écran : **simple** (on comprend sans formation), **intuitif** (on sait quoi faire sans réfléchir) et **améliorateur de productivité** (on fait sa tâche plus vite qu'avant). Tout le reste en découle.

**Six principes concrets** **:**

1. **Hiérarchie avant décoration** — l'œil sait où regarder en premier grâce à la taille, au poids et à l'espace, jamais grâce à des effets.
2. **Économie d'action** — chaque tâche courante se fait en un minimum de clics ; les actions fréquentes sont à portée immédiate.
3. **Un seul accent** — le doré métallique ponctue, il ne recouvre pas. Une interface où tout brille ne met rien en valeur.
4. **Feedback immédiat** — toute action reçoit une réponse visible : succès, erreur, chargement, synchronisation.
5. **Espace blanc généreux** — le vide structure autant que le plein ; il repose l'œil et guide la lecture.
6. **Cohérence** — un composant se comporte partout de la même façon ; aucune variation gratuite.

**Parti pris anti-slop — ce qu'on ne fait jamais** **:**

- Pas de dégradés arc-en-ciel ni de couleurs qui ne portent aucun sens.
- Pas d'ombres portées partout, pas de « glassmorphism » gratuit.
- Pas d'emojis décoratifs ni d'icônes de styles mélangés.
- Pas de doré en couleur de texte (illisible), pas de « tout centré ».
- Pas de faux contenu (lorem ipsum) : chaque écran prévoit ses états réels (vide, chargement, erreur).
- Pas d'animation sans fonction.

Ces règles ne sont pas négociables : elles sont le critère par lequel on juge chaque écran.

## 2. Système de couleurs

La palette repose sur trois familles : le **bleu ciel** (structure et calme), le **blanc et les neutres** (surface et texte), et le **doré métallique** (accent rare et précieux). Le doré ne porte jamais de texte : il souligne.

### 2.1 Bleu ciel (couleur de marque)

| Rôle | Hex | Usage |
| --- | --- | --- |
| Ciel 50 | `#F0F7FC` | Fond de section très clair |
| Ciel 100 | `#DCEEF9` | Fond de badge, survol léger |
| Ciel 300 | `#8AC4E8` | Bordures actives, illustrations |
| Ciel 500 | `#3792CB` | Couleur principale, icônes |
| Ciel 600 | `#2176B0` | Boutons, liens, texte d'action (contraste AA sur blanc) |
| Ciel 700 | `#1A5C8C` | Survol de bouton, titres colorés |

### 2.2 Blanc et neutres

| Rôle | Hex | Usage |
| --- | --- | --- |
| Blanc | `#FFFFFF` | Surfaces, cartes |
| Fond app | `#F7FAFD` | Arrière-plan général |
| Bordure | `#DCE6EE` | Séparateurs, contours de champ |
| Texte principal | `#152733` | Corps de texte (contraste ~14:1) |
| Texte secondaire | `#5B6B78` | Légendes, aides |
| Texte désactivé | `#9AA8B2` | Éléments inactifs |

### 2.3 Doré métallique (accent)

| Rôle | Hex | Usage |
| --- | --- | --- |
| Or base | `#C9A227` | Couleur de référence de l'accent |
| Or clair (reflet) | `#F6E7A6` | Point culminant du dégradé |
| Or foncé (ombre) | `#8A6B16` | Base du dégradé |

L'effet métallique vient d'un dégradé à plusieurs arrêts qui simule un reflet. Recette CSS de référence :

```
background: linear-gradient(135deg,
  #8A6B16 0%,
  #C9A227 18%,
  #F6E7A6 38%,
  #FFF7D6 48%,
  #E3C04A 60%,
  #A9811B 80%,
  #D9B23E 100%);
```

Usages autorisés du doré : filets et séparateurs fins (2–3 px), bordure d'une carte mise en avant, icône sur fond foncé, liseré de la marque, médaille ou badge « premium ». Jamais : texte courant, grands aplats, fond de bouton principal.

### 2.4 Couleurs sémantiques (statuts de commande et alertes)

| Sens | Texte/icône | Fond du badge |
| --- | --- | --- |
| En attente | `#8A6406` | `#FBF1D8` |
| Validée | `#1A5C8C` | `#DCEEF9` |
| En préparation | `#3B468F` | `#E7E9FA` |
| En livraison | `#0C6163` | `#D7F0F0` |
| Livrée / payée | `#1C6B46` | `#DCF2E8` |
| Annulée / impayée | `#992F2F` | `#FBE4E4` |

### 2.5 Règle d'accessibilité (non négociable)

- Texte courant : `#152733` sur blanc, jamais le doré (son contraste tombe sous 2,5:1, échec AA).
- Texte d'action / lien : Ciel 600 `#2176B0` (≈ 4,6:1 sur blanc, conforme AA).
- Cibles : contraste ≥ 4,5:1 pour le texte normal, ≥ 3:1 pour le grand texte et les éléments d'interface.
- Un statut n'est jamais signalé par la couleur seule : toujours couleur **+ libellé**.

## 3. Typographie

Une seule famille pour toute l'interface, afin de rester discipliné : **Inter** (ou la pile système `-apple-system, Segoe UI, Roboto, sans-serif` en repli). Inter est très lisible à l'écran et propose des **chiffres tabulaires**, précieux pour aligner les montants dans les tableaux.

**Police auto-hébergée.** Inter est servie par l'application elle-même (fichier woff2 variable, graisses 100 à 900, licence OFL), jamais par Google Fonts. Le service worker la met en cache avec le reste de l'interface : les écrans terrain gardent leur typographie hors ligne, et aucune donnée de navigation ne part vers un service tiers.

Pas de seconde police décorative : le caractère vient du doré en accent et de la mise en page, pas d'un mélange de polices.

**Échelle typographique** **:**

| Style | Taille / interligne | Poids | Usage |
| --- | --- | --- | --- |
| Display | 32 / 40 | 700 | Titre de page principal |
| Titre | 24 / 32 | 700 | Titres de section |
| Sous-titre | 20 / 28 | 600 | En-têtes de carte |
| Corps | 16 / 24 | 400 | Texte courant |
| Corps fort | 16 / 24 | 600 | Mise en avant dans le texte |
| Petit | 14 / 20 | 400 | Aides, légendes, cellules denses |
| Étiquette | 12 / 16 | 500 | Libellés de champ, badges (majuscules douces) |

**Règles** **:** chiffres tabulaires dans les tableaux ; longueur de ligne limitée à environ 70 caractères pour le texte long ; jamais plus de trois tailles différentes sur un même écran.

## 4. Grille, espacements, rayons et élévation

Une base de **4 px** rend tout l'espacement cohérent et prévisible.

**Espacements** : 4, 8, 12, 16, 24, 32, 48, 64 px. L'espace autour d'un bloc raconte sa relation avec les autres : plus il est isolé, plus il respire.

**Rayons de coin** : 6 px (champs, boutons), 10 px (cartes), 999 px (badges et pastilles).

**Élévation** — trois niveaux d'ombre, pas plus :

| Niveau | Ombre | Usage |
| --- | --- | --- |
| 1 | `0 1px 2px rgba(21,39,51,.08)` | Cartes, lignes de tableau au survol |
| 2 | `0 4px 12px rgba(21,39,51,.10)` | Menus, popovers |
| 3 | `0 12px 32px rgba(21,39,51,.16)` | Modéles et dialogues |

**Grille et largeurs** : conteneur principal ≤ 1200 px sur bureau, 12 colonnes, gouttière 24 px ; marge latérale 16 px sur mobile.

**Points de rupture** : mobile < 640 px, tablette 640–1024 px, bureau > 1024 px.

**Accent doré dans la mise en page** : un filet de 2 à 3 px au maximum (haut de carte, séparateur d'en-tête), jamais une grande surface — le précieux vient de la rareté.

## 5. Bibliothèque de composants

Chaque composant a un comportement unique, décliné en états. Les états de focus sont toujours visibles (anneau Ciel 300 de 2 px) — c'est une exigence d'accessibilité, pas une option.

- **Boutons** — *Primaire* (fond Ciel 600, texte blanc), *Secondaire* (contour Ciel 600), *Discret* (texte seul), *Danger* (rouge). États : normal, survol (ton assombri), focus (anneau), désactivé (gris), chargement (spinner). Une action « mise en avant » peut recevoir un **filet doré métallique** en contour, jamais en fond.
- **Champs de formulaire** — libellé au-dessus, champ de 40 px, bordure neutre ; au focus, bordure Ciel 500 + anneau ; en erreur, bordure rouge + message sous le champ ; aide discrète sous le champ.
- **Sélecteurs** — menu déroulant, cases à cocher, boutons radio, interrupteur (toggle). Même logique d'états que les champs.
- **Tableaux** — en-tête gris très clair, lignes à séparateur fin, survol de ligne, montants alignés à droite en chiffres tabulaires, tri par colonne, pagination. Densité confortable par défaut.
- **Cartes** — surface blanche, rayon 10, ombre niveau 1. Une carte à surveiller reçoit un **filet doré** de 2–3 px en haut.
- **Badges de statut** — pastille arrondie couleur + libellé (jamais la couleur seule), selon les couleurs sémantiques (§2.4).
- **Jauge de stock** — barre tri-segment : disponible (vert), réservé (bleu), seuil minimal marqué d'un repère ; lecture d'un coup d'œil.
- **Alertes** — bannières info / succès / attention / danger, avec icône + libellé + action éventuelle.
- **Modéles (dialogues)** — centrés, voile sombre léger, ombre niveau 3, actions en bas à droite (action principale à droite).
- **Navigation** — barre latérale sur bureau (menu par rôle), barre inférieure sur mobile terrain (3–4 icônes maximum).
- **Indicateur hors ligne** — pastille persistante : « Hors ligne — N saisies en attente » (ambre), qui devient « Synchronisé » (vert) au retour du réseau.

## 6. Modèles d'écran et navigation

Quelques patrons réutilisables couvrent presque tous les écrans. Les réutiliser garantit la cohérence et accélère le développement.

- **Patron Liste** — titre + barre d'actions (recherche à gauche, filtres, bouton principal à droite) + tableau + pagination. Prévoit un état vide utile (message + action).
- **Patron Formulaire** — titre, champs groupés par section, aide en ligne, barre d'actions collée en bas (Annuler / Enregistrer).
- **Patron Détail** — en-tête (titre + badge de statut + actions), puis deux colonnes : informations à gauche, historique / activité à droite.
- **Patron Tableau de bord** — rangée de cartes KPI en haut, zone d'alertes, puis listes ou graphiques.
- **Patron Terrain (mobile)** — une tâche par écran, gros boutons au pouce, peu de texte, indicateur réseau en haut.

**Navigation par rôle**

- **Bureau** : barre latérale gauche (logo avec liseré doré, menu limité au rôle, profil en bas) et fil d'Ariane en haut.
- **Mobile terrain** (chauffeur, magasinier) : barre inférieure à trois ou quatre entrées, le pouce atteint tout.

**Densité adaptative** : sur bureau, interface dense (tableaux, plusieurs colonnes) pour aller vite ; sur le terrain, interface aérée, une action à la fois, pour ne pas se tromper en mouvement.

## 7. Écrans — communs, Gérant et Administrateur

### 7.1 Connexion (commun)

Écran centré sur fond Ciel 50, une seule carte blanche : logo souligné d'un **filet doré**, champ identifiant, champ mot de passe, bouton primaire « Se connecter », lien discret « Mot de passe oublié ». Rien d'autre. Message d'erreur clair sous le formulaire en cas d'échec.

### 7.2 Tableau de bord du gérant

- **Rangée de cartes KPI** : ventes du jour, commandes en cours, stock critique, créances, casse. Chaque carte : grand chiffre, petit libellé, micro-tendance.
- **Zone d'alertes** : bannières priorisées (stock minimal, écart d'encaissement, créance échue). Une alerte critique porte un accent, jamais plusieurs couleurs vives en même temps.
- **Deux colonnes** en dessous : dernières commandes (avec badges de statut) et créances à relancer. La carte « à surveiller » reçoit le filet doré.

### 7.3 Administrateur — comptes et rôles

Patron Liste : tableau des utilisateurs (nom, rôle en badge, statut actif/inactif, actions), recherche, bouton « Nouveau compte ». La création ouvre un formulaire (patron Formulaire) avec choix du rôle.

### 7.4 Administrateur — catalogue

Patron Liste : tableau produits (code, désignation, prix, seuil minimal, **jauge de stock disponible**), recherche et filtre par catégorie. L'édition se fait dans un formulaire clair ; un produit sous son seuil est signalé par un badge d'attention.

## 8. Écrans — Commercial

C'est le rôle le plus dense : l'interface doit faire gagner du temps à chaque commande.

### 8.1 Liste des commandes

Patron Liste : colonnes numéro, client, date, montant, statut (badge), filtres rapides par statut, bouton « Nouvelle commande » à droite. Recherche par client ou numéro.

### 8.2 Détail et validation d'une commande

- En-tête : numéro + **stepper de statut horizontal** (En attente → Validée → … → Livrée) qui montre où en est la commande.
- Corps : lignes de commande (produit, quantité, prix appliqué) ; le détail du calcul (prix catalogue → palier → remise) apparaît au survol.
- Panneau latéral : client, et une **jauge d'encours** vis-à-vis du plafond de crédit.
- Action principale : « Valider » (réserve le stock). Si le plafond est dépassé, une bannière d'attention remplace le bouton par « Demander l'accord du gérant ».

### 8.3 Devis

Même formulaire qu'une commande, avec la **date de validité** bien visible et un bouton « Transformer en commande » actif tant que le devis est valide.

### 8.4 Planification de livraison

Choix du camion, du chauffeur et de la date ; une vue de charge indique les camions déjà pris ce jour-là.

### 8.5 Suivi des créances

Patron Liste : société, montant dû, échéance, retard (badge). Actions : relancer, enregistrer un paiement. Les créances échues remontent en haut.

## 9. Écrans — Magasinier et Chauffeur

### 9.1 Magasinier (bureau ou tablette)

- **Stock** : liste des produits avec la **jauge tri-segment** (disponible / réservé, repère de seuil), filtre par catégorie.
- **Production et casse** : formulaire rapide (produit, quantité produite, quantité cassée) ; la casse précise son type (production, stockage, chargement, transport).
- **Inventaire** : saisie des quantités comptées ; l'écart avec le théorique s'affiche immédiatement, en couleur, et la **justification est obligatoire** avant de valider.

### 9.2 Chauffeur (mobile terrain)

Interface épurée, gros boutons, une tâche par écran, pensée pour le pouce et le plein soleil.

- **Tournée du jour** : liste de cartes de livraison (client, adresse, montant à encaisser) ; **indicateur hors ligne** en haut.
- **Confirmation de livraison** : écran plein, saisie de la quantité livrée, capture d'une preuve (signature ou photo), grand bouton « Confirmer ».
- **Encaissement** : montant pré-rempli, mode choisi par de gros boutons (espèces / Wave / Orange Money), référence.
- **Retour ou incident** : boutons clairs (client absent, retard, refus/retour).

Toutes ces actions fonctionnent **hors ligne** et se synchronisent au retour du réseau, avec un retour visuel explicite.

## 10. Écrans — Client (portail)

Le portail s'adresse au grand public : plus aéré, plus rassurant que l'espace interne, avec une touche dorée discrète qui donne une image soignée et sérieuse.

- **Catalogue** : grille de cartes produit (nom, prix, **pastille de disponibilité**), recherche et filtre par catégorie. Images sobres ou aplats de couleur si pas de photo.
- **Commande** : sélection des produits et quantités, récapitulatif clair, mode de réception (livraison ou retrait), adresse et date souhaitée.
- **Paiement** : choix « à la livraison », ou « différé » si la société y est autorisée ; le mode indisponible est expliqué, pas seulement grisé.
- **Suivi des commandes** : chaque commande montre son **stepper de statut** en temps réel, pour répondre à la seule vraie question du client : « où en est ma commande ? »
- **Factures** : liste téléchargeable en PDF.

Le bouton « Commander » peut recevoir un **filet doré** pour marquer l'action principale, sans jamais nuire à la lisibilité du texte (qui reste foncé sur clair).

## 11. Accessibilité, micro-interactions et feedback

Un écran n'est fini que lorsque tous ses états et son accessibilité sont traités — c'est souvent ce qui sépare un produit fini d'une maquette.

**Accessibilité**

- Contrastes conformes AA (voir §2.5).
- Cibles tactiles d'au moins 44 px sur le terrain.
- État de focus toujours visible, navigation au clavier possible.
- Libellés de champ explicites ; l'information n'est jamais portée par la couleur seule.

**Les quatre états de chaque écran** (toujours prévus, jamais oubliés)

- **Vide** : un message et une action (« Aucune commande — Créer la première »), jamais une page blanche.
- **Chargement** : squelette ou indicateur, pas de saut brusque.
- **Erreur** : message clair et moyen de reprendre, sans perdre la saisie.
- **Succès** : confirmation discrète (toast), sans bloquer l'utilisateur.

**Feedback hors ligne** : bandeau persistant, file d'attente visible, confirmation nette de la synchronisation au retour du réseau.

**Erreurs de formulaire** : message au niveau du champ concerné, résumé en haut si plusieurs erreurs, aucune perte de ce qui a été saisi.

**Langue** : français clair et concret, sans jargon technique côté utilisateur.

## 12. Innovations utiles et checklist anti-slop

### 12.1 Innovations au service de la productivité

Chaque idée répond à un vrai problème du terrain, pas à une envie d'effet.

| Innovation | Problème résolu |
| --- | --- |
| Jauge de stock tri-segment | Comprendre disponible / réservé / seuil d'un seul regard, éviter les validations à tort |
| Stepper de statut de commande | Le client et le commercial savent où en est la commande → moins de relances (répond à P-04) |
| Badges couleur + libellé | Scanner une liste de commandes en un coup d'œil |
| Recherche globale (palette de commandes) | Atteindre une commande ou un client en deux touches |
| Densité adaptative bureau / terrain | Le bon niveau d'information selon le contexte d'usage |
| Indicateur hors ligne honnête | La confiance du chauffeur quand le réseau lâche |
| Détail du calcul de prix au survol | Transparence sur remises et paliers, moins de litiges |
| États vides utiles | Guider l'action plutôt que d'afficher une page morte |

### 12.2 Checklist anti-slop (à appliquer sur chaque écran)

**À faire**

- Une hiérarchie claire : un seul élément dominant par écran.
- Tout aligné sur la grille de 4 px.
- Le doré en accent rare ; le texte foncé sur clair.
- Les quatre états (vide, chargement, erreur, succès) traités.
- Des libellés explicites en français.

**À bannir**

- Doré en texte, dégradés arc-en-ciel, couleurs sans fonction.
- Ombres partout, « glassmorphism », animations gratuites.
- Emojis décoratifs, icônes de styles mélangés.
- Tout centrer, remplir les vides avec du décor.
- Lorem ipsum livré à la place de vrais contenus.

Cette checklist est le dernier filtre avant de considérer un écran comme terminé.
