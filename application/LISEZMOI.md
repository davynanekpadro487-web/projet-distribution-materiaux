# Plan du dépôt — AYKAN Gestion

Le mode d'emploi (installation, comptes de démonstration, sauvegardes, essais) est dans le [README](README.md). Ce fichier dit où se trouve quoi.

| Dossier ou fichier | Contenu |
| --- | --- |
| `apps/` | Les 10 applications Django : `core`, `accounts`, `catalog`, `clients`, `stock`, `orders`, `deliveries`, `payments`, `portal`, `dashboard`. La logique métier est dans le `services.py` de chacune, les tests dans son dossier `tests/`. |
| `config/` | Réglages (`settings/base.py`, `dev.py`, `prod.py`) et routes. |
| `templates/` | Gabarits Django. `documents/` contient les gabarits des PDF (WeasyPrint). |
| `static/aykan/` | Jetons et composants du design (`tokens.css`, `aykan.css`, copies de `design/`), styles propres à l'application (`app.css`, `utilitaires.css`, `documents.css`), scripts (`js/`) et police Inter. |
| `static/vendor/` | HTMX, copié localement (aucun CDN). |
| `exploitation/` | Planification de la nuit : sauvegarde et tâches du jour (launchd sur le Mac, cron sur un serveur). |
| `docs/` | Cahier des charges, PRD, plan de développement et design (livrables validés du 28/11/2026), puis les documents écrits pendant le code : architecture technique (`ARCHITECTURE.md`), tests et qualité (`TESTS-QUALITE.md`), conventions de développement (`CONVENTIONS.md`), guide d'utilisation, scénario de démonstration, essais sur appareils, traçabilité. |
| `uml/` | Sources PlantUML (classes, cas d'utilisation, activités, séquences) et leurs rendus. |
| `design/` | Design System « AYKAN Gestion » validé : `tokens.css`, `aykan.css`, `tokens.json`, police Inter (licence OFL). |
| `maquettes/` | Les 20 écrans validés, en HTML (`html/`) et en PNG (`captures/`). |
| `donnees/` | Jeu de données de démonstration (jeudi 5 novembre 2026, 10:42), chargé par `python manage.py seed_demo`. |

Les fichiers de `docs/` (livrables), `uml/`, `design/`, `maquettes/` et `donnees/` font foi : ils ne se modifient pas sans décision de Davyna. Les règles de travail sont dans [`docs/CONVENTIONS.md`](docs/CONVENTIONS.md).

Toutes les données sont fictives.
