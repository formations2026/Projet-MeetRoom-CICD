# MeetRoom : CI/CD avec GitHub Actions, Docker, Swarm et Nginx

> **Version formateur** : tous les fichiers marqués « à écrire » sont déjà présents et servent de corrigé. Voir [GUIDE-FORMATEUR.md](GUIDE-FORMATEUR.md).

Projet fil rouge du module **CI/CD avec GitHub Actions, Docker et Swarm**.
MeetRoom est une petite API de réservation de salles (FastAPI). Pendant la journée, vous allez :

1. **Partie 1** : écrire le pipeline GitHub Actions (tests et rapport conservé comme artefact, image Docker, analyse des failles avec Trivy, publication dans GitHub Container Registry), puis configurer Dependabot.
2. **Partie 2** : ajouter les déclencheurs (push, pull request, cron, lancement manuel), protéger la branche `main`, lire les journaux et relancer un job en échec.
3. **Partie 3** : lancer MeetRoom avec Docker Compose, puis sur **Docker Swarm** derrière **Nginx** : services, stack, scaling, mise à jour progressive et retour arrière.

Tout se fait sur votre poste avec **Docker Desktop**, plus un compte GitHub pour la partie CI.

## Arborescence

```
meetroom/
├── app/                    # API FastAPI (config, base, routes)
├── tests/                  # tests pytest
├── requirements.txt        # dépendances de l'application
├── requirements-dev.txt    # + outils de test et de qualité
├── pyproject.toml          # configuration pytest et ruff
├── Makefile                # raccourcis (facultatif sous Windows)
├── Dockerfile              # atelier 1   (à écrire)
├── .dockerignore           # atelier 1   (à écrire)
├── .github/
│   ├── workflows/ci.yml    # ateliers 1 et 2 (à écrire)
│   └── dependabot.yml      # atelier 1   (à écrire)
├── compose.yaml            # atelier 3   (à écrire)
├── docker-stack.yml        # atelier 3   (à écrire)
├── nginx/default.conf      # atelier 3   (à écrire)
├── secrets/                # mot de passe de la base (jamais commité)
└── docs/                   # le guide pas à pas
```

## Le guide

| Étape | Fichier | Durée |
|---|---|---|
| Avant la formation | [docs/00-preparation.md](docs/00-preparation.md) | 30 min |
| Atelier 1 – Le pipeline complet | [docs/01-atelier-pipeline.md](docs/01-atelier-pipeline.md) | 60 min |
| Atelier 2 – Piloter et protéger | [docs/02-atelier-piloter.md](docs/02-atelier-piloter.md) | 45 min |
| Atelier 3 – MeetRoom sur Swarm | [docs/03-atelier-swarm.md](docs/03-atelier-swarm.md) | 60 min |
| En cas de problème | [docs/04-depannage.md](docs/04-depannage.md) | — |
| Aide-mémoire | [docs/05-aide-memoire.md](docs/05-aide-memoire.md) | — |

## Démarrage express (sans installer Python)

Les tests tournent dans un conteneur : Docker Desktop suffit.

```powershell
# PowerShell, à la racine du projet
docker run --rm -v "${PWD}:/src" -w /src python:3.12-slim `
  sh -c "pip install -q -r requirements-dev.txt && pytest"
```

```bash
# macOS / Linux / Git Bash
docker run --rm -v "$PWD:/src" -w /src python:3.12-slim \
  sh -c "pip install -q -r requirements-dev.txt && pytest"
```

Résultat attendu : `12 passed`.

## L'API en bref

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/health` | Santé (503 si la base est injoignable ou si `FAIL_HEALTH=1`) |
| GET | `/version` | Version et nom d'hôte du conteneur (utile pour voir les réplicas) |
| GET / POST | `/rooms` | Lister / créer des salles |
| GET / POST | `/bookings` | Lister / créer des réservations (409 si chevauchement) |
| DELETE | `/bookings/{id}` | Annuler une réservation |
| GET | `/bookings/export.ics` | Export iCal |

Documentation interactive : `/docs` (Swagger).

## Règles du projet

- Aucun secret dans le dépôt, dans l'image ou dans un prompt : `secrets/*.txt` est ignoré par Git.
- Actions GitHub tierces épinglées par **SHA de commit**.
- On déploie un **tag immuable** (`sha-…` ou `1.0.0`), jamais `latest`.
