# Conventions de développement — AYKAN Gestion

Les règles suivies pour écrire l'application : langue, sources de référence, pile, architecture, design, typographie, sécurité et méthode de travail. Toute contribution les respecte.

## 1. Langue et nommage

- **Tout en français** : interface, messages, noms des règles, commentaires, messages de commit.
- Le code (variables, modèles, fonctions) est en français **sans accents**, en `snake_case` : `ligne_commande`, `stock_disponible`, `valider_commande`.
- Les classes sont en `CamelCase` français : `Commande`, `MouvementStock`, `ErreurMetier`.

## 2. Sources de référence

En cas de contradiction, la source de rang le plus haut l'emporte.

| Rang | Source | Contenu |
| --- | --- | --- |
| 1 | `docs/01-cahier-des-charges.md` | Besoins F-01 à F-50, règles RG-01 à RG-23, exigences NF-01 à NF-11 |
| 2 | `docs/03-plan-developpement.md` | Architecture, applications, modèle de données, sprints, tests, hors ligne, sécurité |
| 3 | `uml/02-classes.puml` | Diagramme de classes v2.1 |
| 4 | `docs/02-prd.md` | User stories et critères d'acceptation |
| 5 | `docs/04-design-ui-ux.md`, `design/` | Design System : jetons, composants `ak-*`, police |
| 6 | `maquettes/html/` | Les 20 écrans validés (bureau 1 440 px, téléphone 390 px) |
| 7 | `donnees/jeu-de-demonstration.md` | Jeu de données de la démonstration |

- Ces fichiers sont des livrables validés : ils ne changent que sur décision de la responsable du projet.
- Une contradiction entre deux sources n'est jamais tranchée en silence. Elle est notée au journal des décisions, avec la date, les fichiers et le choix fait. Les numéros `Q1` à `Q72` cités dans le code et les tests renvoient à ce journal, tenu par l'équipe du projet.
- Les écarts entre le code et le diagramme de classes sont décrits dans l'[architecture technique](ARCHITECTURE.md), § 4.

## 3. Citer le référentiel partout

Chaque service, test et commit cite les besoins et les règles qu'il applique :

```python
def valider_commande(par, commande):
    """Valide une commande et réserve le stock (F-23, RG-03, RG-04, RG-15)."""
```

```text
test_rg15_commande_differee_bloquee_au_dela_du_plafond
feat(orders): validation avec réservation du stock (F-23, RG-03, RG-04)
```

C'est ce qui permet de produire la [matrice de traçabilité](TRACABILITE.md) automatiquement.

## 4. Pile technique (figée)

- Python 3.12, **Django 5.2 LTS**, **PostgreSQL 16**, aussi en développement (jamais SQLite).
- Interface : gabarits Django et **HTMX 2.0** (`django-htmx`), copié dans `static/vendor/` : aucun CDN.
- **Django REST Framework uniquement pour la synchronisation hors ligne** (chauffeur et magasinier). Le reste est rendu côté serveur.
- PDF : **WeasyPrint**. Tests : **pytest**, pytest-django, factory_boy, coverage.
- Configuration : `django-environ` (fichier `.env`, jamais de secret dans le code) ; réglages `base.py`, `dev.py`, `prod.py`. Production : gunicorn et whitenoise.
- Dépendances épinglées avec pip-tools : `requirements.in` → `requirements.txt`. Toute nouvelle bibliothèque se justifie dans son commit.
- **Interdits** : React, Vue, Tailwind, Bootstrap, jQuery, polices ou scripts externes.

## 5. Architecture

- **La logique métier vit dans `services.py`** : fonctions en transaction (`atomic`), qui lèvent des `ErreurMetier` claires. Jamais dans les vues, les gabarits ou `Model.save()`.
- **Stock disponible calculé** = physique − réservé, à partir des mouvements ; jamais stocké (RG-01).
- **Rien ne s'efface** : mouvements de stock, casses, inventaires, encaissements, factures et journal ne se suppriment ni ne se modifient. Une correction est un nouveau mouvement justifié (RG-07). La suppression est bloquée, retirée de l'administration, et testée.
- **Séparation des tâches** (RG-09, RG-22) : chaque action sensible est gardée côté serveur par le rôle, et testée. Un lien direct ne contourne jamais le rôle.
- **Journal d'audit** (F-05) : chaque action sensible écrit une ligne (qui, quoi, objet, quand, détail).
- **Horloge métier** : le code lit l'heure par `apps.core.horloge.maintenant()`, jamais `timezone.now()` directement.
- **Montants** en francs CFA entiers, jamais de nombre à virgule. Quantités entières (pièces, ou m² pour les pavés). Fuseau `Africa/Abidjan`, langue `fr`.
- **Numérotation** `CMD-0001`, `DEV-0001`, `FAC-0001` en base, sous verrou, sans doublon (RG-23).

Le détail est dans l'[architecture technique](ARCHITECTURE.md).

## 6. Design

- Charger `static/aykan/tokens.css` puis `static/aykan/aykan.css`, et utiliser les classes `ak-*` existantes : `ak-btn`, `ak-champ`, `ak-tableau`, `ak-carte`, `ak-badge--…`, `ak-jauge`, `ak-alerte`, `ak-reseau`… Reproduire les maquettes au plus près. Aucune couleur en dur hors des jetons.
- Couleurs : **bleu ciel et blanc**. L'**or métallique** est réservé aux accents : filet sous le mot-marque, repère de l'onglet actif, carte « à surveiller », l'unique action clé d'un écran.
- Pas de logo : le mot-marque « AYKAN » et son filet or.
- Police **Inter** auto-hébergée (licence OFL). Icônes **Lucide** en SVG en ligne, trait de 1,75 px.
- **Sobriété** : pas de dégradé décoratif, pas d'emoji, pas d'illustration générique, pas de texte de remplissage, pas de chiffre inventé, pas de texte publicitaire. Des libellés courts et concrets, comme dans les maquettes.
- **Accessibilité** : vrais `<button>`, `<label>` liés aux champs, `aria-label` sur les boutons-icônes, focus visible, contraste de 4,5:1, cibles de 44 px sur téléphone. Pages fluides : 1 440 px au bureau, 390 px sur le terrain et le portail.

## 7. Typographie française

Partout dans l'interface et les PDF :

- Milliers séparés par une **espace fine insécable** (U+202F) : `1 950 000`. Même espace avant `?` `!` `;` `»` et `%`, et après `«`.
- **Espace insécable** (U+00A0) avant `:` et entre un nombre et son unité : `750 000 FCFA`, `120 m²`, `30 jours`.
- Les références ne se coupent jamais : `CMD-0014`, `RG-15`, `AB-1234-CI`.
- Ces espaces ne s'écrivent jamais à la main dans les gabarits : on passe par les filtres `{{ montant|fcfa }}`, `{{ n|milliers }}`, `{{ texte|typo_fr }}` (`apps/core/templatetags/typo.py`), qui sont testés.
- Dates courtes `05/11`, longues « jeudi 5 novembre » ; heures sur 24 h (`10:42`).

## 8. Hors ligne

Limité au chauffeur (confirmation de livraison, encaissement, incident) et au magasinier (sortie, casse) :

- app shell et pages de la tournée en cache (service worker) ;
- saisies horodatées dans une file IndexedDB, envoyées dans l'ordre au retour du réseau ;
- **idempotence par `uuid_client`** : un renvoi ne crée jamais de doublon ;
- indicateur `ak-reseau` avec le nombre de saisies en attente.

Tout fichier mis en cache qui change impose de changer `AYKAN_VERSION_HORS_LIGNE` (`config/settings/base.py`).

## 9. Sécurité

- Mots de passe hachés, CSRF partout, session expirée après inactivité, HTTPS et en-têtes de sécurité en production.
- Le portail est **privé** : accès par lien d'invitation signé et à durée limitée, `noindex` (balise et en-tête `X-Robots-Tag`), aucune page publique.
- Consentement explicite à la création d'un compte client (loi ivoirienne n° 2013-450).
- **Aucune donnée réelle** : toutes les données sont fictives. Aucun secret dans le dépôt : `.env` n'est jamais versionné.

## 10. Méthode de travail

- **Un lot de travail à la fois** : il est livré, testé et validé avant de commencer le suivant.
- Avant de coder : lire les sources utiles, puis annoncer le plan (fichiers, modèles, règles couvertes).
- Après chaque étape, et avant chaque commit :

```bash
black --check . && isort --check . && flake8
```

```bash
python manage.py check && python manage.py makemigrations --check --dry-run
```

```bash
pytest
```

- Commits petits et fréquents, messages en français, au format `type(app): résumé (références)` :

```text
feat(orders): validation avec réservation du stock (F-23, RG-03, RG-04)
fix(core): la nouvelle version du cache hors ligne prend l'app shell au serveur (NF-06)
docs(guide): paiement d'un retrait au dépôt (F-44)
```

- Après une modification des tests ou du cahier des charges, régénérer la traçabilité : `python manage.py tracabilite`.
- Chaque écran livré est vérifié dans le navigateur, au bureau et sur téléphone, avec le jeu de démonstration (`python manage.py seed_demo`).

Les outils et la stratégie de tests sont décrits dans [Tests et qualité](TESTS-QUALITE.md).
