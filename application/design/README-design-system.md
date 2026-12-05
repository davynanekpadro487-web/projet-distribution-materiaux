AYKAN Gestion est l'interface d'AYKAN SARL-U, producteur et distributeur de briques et de pavés à Abidjan : un espace interne par rôle (gérant, administrateur, commercial, magasinier, chauffeur) et un portail client privé. Chaque écran doit être **simple** (compris sans formation), **intuitif** (on sait quoi faire sans réfléchir) et **plus rapide que le cahier papier** qu'il remplace.

## Principes

1. **Hiérarchie avant décoration.** Un seul élément dominant par écran ; la taille, le poids et l'espace guident l'œil, jamais un effet.
2. **Économie d'action.** L'action fréquente est un `ak-btn--primaire` visible sans défiler ; une tâche courante tient sur un écran.
3. **Un seul accent précieux.** `metal-or` ponctue (filet de carte à surveiller, marque, onglet actif) et ne couvre jamais une surface.
4. **Retour immédiat.** Toute action reçoit une réponse visible : succès, erreur, chargement, synchronisation.
5. **Le vide structure.** Tous les écarts viennent de la grille 4 px (`space-*`), jamais d'une valeur au hasard.
6. **Cohérence.** Un composant se comporte partout de la même façon.

## Contenu et ton

- Français clair, phrases courtes, aucun jargon technique. Vouvoiement sur le portail client (« Votre commande est en route ») ; formulations neutres dans l'espace interne (« Commande validée »).
- Un bouton dit l'action : verbe à l'infinitif + objet. « Valider la commande », « Confirmer la livraison » — jamais « OK » ni « Soumettre ».
- Majuscule en début de libellé seulement : « Commandes en cours ». Les capitales espacées (`etiquette`) sont réservées aux en-têtes de colonne.
- Nombres : espace fine pour les milliers (5 380), unité après le nombre (750 000 FCFA, 300 m²), chiffres tabulaires (`ak-num`) dès qu'ils s'alignent. Dates courtes `04/11`, longues « mercredi 4 novembre » ; heures sur 24 h.
- Codes affichés tels qu'en base : `CMD-0012`, `BR-15`, `AB-1234-CI`.
- Un message d'erreur dit ce qui s'est passé et comment s'en sortir : « Stock insuffisant pour BR-15 : 1 200 disponibles. Réduisez la quantité ou attendez la prochaine production. »
- Aucun emoji, aucun faux texte : chaque écran montre des données plausibles et ses états vide, chargement, erreur et succès.

## Couleur

- Texte courant en `texte` sur `blanc`, `fond` ou `ciel-50` ; légendes et aides en `texte-2` ; `texte-off` seulement pour un contrôle désactivé.
- Fond d'application `fond` ; cartes, tableaux, champs et modales en `blanc`, séparés par `bordure`. Les champs se détachent par `bordure-champ`.
- Action : `ciel-600` (boutons primaires, liens, anneau de focus), survol `ciel-700`. `ciel-500` ne porte jamais de texte de moins de 24 px.
- La barre latérale de l'espace interne est en `ciel-700` : libellés `blanc`, onglet actif signalé par une icône `or-200` et une brique `metal-or`.
- Statuts de commande : paire `<statut>-texte` sur `<statut>-fond` (En attente, Validée, En préparation, En livraison, Livrée, Annulée), toujours avec le libellé — jamais la couleur seule.
- `succes` et `danger` portent un texte `blanc` : confirmations et actions destructives.
- Dans la jauge de stock, Disponible (`succes`, plein) et Réservé (trame `ciel-600` sur `ciel-100`) se distinguent par la luminosité et la trame, pas par la teinte : la jauge reste lisible pour un daltonien.

### L'or métallique

- `metal-or` est un dégradé à sept arrêts, de `or-800` à `or-200`, qui imite un reflet. Il sert uniquement en filet (`filet-or`, 3 px), en contour d'action phare (`ak-btn--or`), en brique d'onglet actif et sous la marque.
- Jamais d'or en texte sur fond clair (`or-500` sur `blanc` : 2,4:1). Sur `ciel-700` ou `texte`, `or-200` colore une icône ou un libellé actif. Sur blanc, le libellé « À surveiller » s'écrit en `or-800` (5,0:1).
- Un élément souligné d'or porte aussi un libellé : l'or souligne, il n'informe pas seul.
- Un seul accent or par zone d'écran.

## Typographie

- Une famille, `font-sans` (Inter). La police est auto-hébergée (`fonts/inter-latin-wght-normal.woff2`, police variable 100 à 900, licence OFL) : aucun appel à Google Fonts, et elle reste disponible hors ligne une fois mise en cache par le service worker. Sa table de caractères renvoie aussi U+202F (espace fine insécable) vers l'espace fine d'Inter et U+2011 (trait d'union insécable) vers le trait d'union : la typographie française ne passe jamais par une police de secours (ajout du 28/11/2026, dessins inchangés). Les codes et plaques passent par `ak-code`, qui active trois variantes de désambiguïsation : `cv05` (l à queue), `cv08` (I à empattements), `zero` (zéro barré). `AB-1234-CI`, `CMD-0010` se lisent sans hésitation ; montants et phrases gardent les chiffres ordinaires.
- Styles : `display` (un titre par écran), `titre`, `sous-titre` (en-têtes de carte et de modale), `corps`, `corps-fort`, `petit` (aides, cellules denses), `etiquette` (en-têtes de colonne), `kpi` (grand chiffre du tableau de bord).
- Libellés de champ en 14 px demi-gras, en minuscules : plus lisibles que des capitales pour des utilisateurs peu habitués.
- Au plus trois tailles par écran ; un texte long ne dépasse pas 70 caractères par ligne.

## Espace, rayons, ombres

- Espacements `space-1` à `space-16` (base 4 px) : `space-6` de marge interne de carte, `space-8` entre sections.
- Rayons : `radius-sm` champs, boutons, briques ; `radius-md` cartes, tableaux, modales ; `radius-pill` badges et jauges.
- Ombres : `ombre-1` cartes, `ombre-2` menus, `ombre-3` modales. Rien d'autre.
- Champs et boutons de `hauteur-champ` au bureau ; sur le terrain, boutons de `hauteur-terrain`, pleine largeur, et aucune cible sous `cible-tactile`.
- Bureau : contenu limité à `conteneur-max`, grille 12 colonnes, gouttière `space-6`. Mobile : marge latérale `space-4`.

## États et accessibilité

- Focus : anneau plein de 2 px `ciel-600`, décalé de 2 px, sur tout élément interactif (4,9:1 sur `blanc`).
- Contrastes : 4,5:1 pour le texte, 3:1 pour les contours de champs, icônes et anneaux.
- Chaque écran traite ses quatre états : vide (message + action), chargement (squelette), erreur (message + reprise, saisie conservée), succès (confirmation discrète).
- Hors ligne (chauffeur, magasinier) : `ak-reseau` reste visible en haut de l'écran avec le nombre de saisies en attente.
- Animations brèves (≤ 150 ms) et utiles ; elles ralentissent sous `prefers-reduced-motion`.

## Iconographie

- Icônes au trait, grille 24 px, trait 1,75 px, extrémités arrondies, couleur `currentColor` : 20 px dans l'interface, 16 px dans les badges et légendes.
- AYKAN n'a pas de jeu d'icônes propre : l'implémentation utilise **Lucide** (licence ISC), dont ce style est tiré. Les aperçus en reprennent des tracés simplifiés.
- Une icône accompagne un libellé ; seule, elle porte un `aria-label`.

## Marque

- AYKAN n'a pas de logo : la marque s'écrit « AYKAN » en `font-sans` 700, capitales espacées, soulignée d'un filet `metal-or`. Ne dessinez pas de symbole tant que l'entreprise n'en fournit pas.
- Le motif de marque est la **brique** en appareillage à demi-brique (module 96 × 40, joint `space-2`) : couverture, onglet actif, états vides.

## Ajouts intentionnels

- Style `kpi` : les cartes du tableau de bord ont besoin d'un grand chiffre.
- `hauteur-terrain` (56 px) : fixe la taille des « gros boutons » du terrain.
- `succes`, `danger`, `rail` : confirmations, actions destructives et jauge de stock.
