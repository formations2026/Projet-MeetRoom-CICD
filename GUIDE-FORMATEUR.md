# Guide formateur – Projet MeetRoom CI/CD

Ce dossier est la **version formateur** : tous les fichiers des ateliers sont déjà écrits et servent de corrigé. Les participants reçoivent `meetroom-participants.zip`, sans `Dockerfile`, `.dockerignore`, `compose.yaml`, `docker-stack.yml`, `nginx/` ni `.github/`. Ils écrivent ces fichiers en suivant `docs/`.

## Correspondance avec le support

| Partie du support | Atelier | Fichiers produits |
|---|---|---|
| Partie 1 – Le pipeline complet | Atelier 1 (60 min) | `Dockerfile`, `.dockerignore`, `ci.yml` (version atelier 1), `dependabot.yml` |
| Partie 2 – Piloter les workflows | Atelier 2 (45 min) | `ci.yml` final (cron, manuel, concurrence), ruleset sur `main` |
| Partie 3 – Docker, Swarm et Nginx | Atelier 3 (60 min) | `nginx/default.conf`, `compose.yaml`, `docker-stack.yml` |

## À vérifier la veille

- [ ] Wi-Fi de la salle : accès à `github.com`, `ghcr.io`, `registry-1.docker.io`, `pypi.org`.
- [ ] **Limite de téléchargement Docker Hub** (pulls anonymes limités par adresse IP) : toute la salle sort souvent par la même IP. Demandez aux participants de faire le pré-téléchargement de `00-preparation.md` chez eux, ou de se connecter avec `docker login`.
- [ ] Les participants ont un compte GitHub et ont créé un dépôt **public** (rulesets, onglet Security et minutes d'Actions gratuits).
- [ ] Faites tourner le pipeline formateur la veille : si Trivy signale une nouvelle faille HIGH dans `python:3.12-slim`, préparez l'explication (c'est un excellent support de discussion) ou un `.trivyignore` justifié.

## Démonstrations conseillées

| Moment | Démonstration | Durée |
|---|---|---|
| Après « Anatomie d'un premier workflow » | Pousser le job `test`, montrer l'onglet Actions et l'artefact | 5 min |
| Après « Étape 4 : publier dans GHCR » | Run complet vert, onglet Packages, ligne `Total: 0` de Trivy | 5 min |
| Partie 2, « Exemple : une PR bloquée » | Étapes 3 à 5 de l'atelier 2, en direct | 8 min |
| Partie 3, « Exemple : de 3 à 5 réplicas » | B5 à B7 avec les deux terminaux côte à côte | 8 min |

## Erreurs fréquentes des participants

1. **Indentation YAML** (tabulations, niveaux décalés) : l'onglet Actions affiche « Invalid workflow file » avec le numéro de ligne.
2. **Oubli de `packages: write`** : `denied: permission_denied` à la publication.
3. **Compose encore lancé** au moment du `stack deploy` : port 8080 déjà pris.
4. **Secret Swarm non créé** : `secret not found: db_password`.
5. **Volume `pgdata` créé avec un ancien mot de passe** : l'API boucle sur `password authentication failed` ; supprimer le volume.
6. **Check requis mal nommé** dans le ruleset : il faut les noms de jobs `test` et `image`.

## Versions épinglées (décembre 2026)

| Action | Version | SHA |
|---|---|---|
| actions/checkout | v6.1.0 | `d23441a48e516b6c34aea4fa41551a30e30af803` |
| actions/setup-python | v6.3.0 | `ece7cb06caefa5fff74198d8649806c4678c61a1` |
| actions/upload-artifact | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| docker/setup-buildx-action | v4.4.1 | `f87e5991a6d7451dcb8d9637bfbc97413f497069` |
| docker/metadata-action | v6.2.0 | `dc802804100637a589fabce1cb79ff13a1411302` |
| docker/build-push-action | v7.4.0 | `c3c9e263c25d99ce0380d002d59b67737d91b0dc` |
| docker/login-action | v4.8.0 | `8aa5831fb8d48d8f76594c7ddde61ae58019f550` |
| aquasecurity/trivy-action | v0.35.0 | `57a97c7e7821a5776cebc9bb87c984fa69cba8f1` |
| github/codeql-action (upload-sarif) | v4.39.5 | `915412ff23e8b7659517e607487dbeae018f2934` |

Dependabot (écosystème `github-actions`) proposera les mises à jour de ces SHA.

## Remise à zéro d'un poste participant

```powershell
docker stack rm meetroom ; docker swarm leave --force
docker compose down -v
docker volume rm meetroom_pgdata
docker image rm meetroom:dev meetroom:1.0.0 meetroom:1.1.0 meetroom:local
```
