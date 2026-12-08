# 05 – Aide-mémoire

## Tests et qualité

| Besoin | Commande |
|---|---|
| Tests dans un conteneur (PowerShell) | ``docker run --rm -v "${PWD}:/src" -w /src python:3.12-slim sh -c "pip install -q -r requirements-dev.txt && pytest"`` |
| Tests en local (Python 3.12 installé) | `pip install -r requirements-dev.txt` puis `pytest` |
| Qualité du code | `ruff check .` et `ruff format --check .` |

## Docker

| Besoin | Commande |
|---|---|
| Construire | `docker build -t meetroom:dev --build-arg APP_VERSION=dev .` |
| Lancer | `docker run --rm -d --name meetroom-dev -p 8000:8000 meetroom:dev` |
| Journaux / shell | `docker logs -f meetroom-dev` · `docker exec -it meetroom-dev sh` |
| Couches de l'image | `docker history meetroom:dev` |
| Compose | `docker compose up -d --build` · `docker compose ps` · `docker compose down [-v]` |

## GitHub Actions (CLI `gh`)

| Besoin | Commande |
|---|---|
| Derniers runs | `gh run list --limit 5` |
| Suivre un run | `gh run watch` |
| Lire un échec | `gh run view <id> --log-failed` |
| Relancer les jobs en échec | `gh run rerun <id> --failed [--debug]` |
| Lancer à la main | `gh workflow run ci.yml -f publier=false` |
| Télécharger le rapport | `gh run download <id> --name rapport-tests` |
| Ouvrir / fusionner une PR | `gh pr create --fill` · `gh pr merge --squash --delete-branch` |

## Swarm

| Besoin | Commande |
|---|---|
| Initialiser / quitter | `docker swarm init` · `docker swarm leave --force` |
| Secret | `docker secret create db_password secrets/db_password.txt` |
| Déployer la stack | `docker stack deploy -c docker-stack.yml meetroom` |
| État | `docker stack services meetroom` · `docker service ps meetroom_api` |
| Scaler | `docker service scale meetroom_api=5` |
| Mettre à jour | `docker service update --image meetroom:1.1.0 meetroom_api` |
| Revenir en arrière | `docker service rollback meetroom_api` |
| Journaux | `docker service logs -f meetroom_api` |
| Supprimer | `docker stack rm meetroom` |

## Fichiers du projet

| Fichier | Rôle |
|---|---|
| `Dockerfile`, `.dockerignore` | Construction de l'image |
| `.github/workflows/ci.yml` | Pipeline : test → image → scan → GHCR |
| `.github/dependabot.yml` | Mises à jour pip, docker, github-actions |
| `compose.yaml` | MeetRoom en local : api, db, nginx |
| `docker-stack.yml` | MeetRoom sur Swarm |
| `nginx/default.conf` | Reverse proxy |
