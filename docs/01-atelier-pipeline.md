# Atelier 1 – Le pipeline complet (60 min)

**Objectif :** à chaque push sur `main`, GitHub Actions teste MeetRoom, garde le rapport, construit l'image, analyse ses failles connues et la publie dans GitHub Container Registry (GHCR). Rien n'est publié depuis une pull request.

**Seul ou en binôme.** Cochez chaque case au fur et à mesure.

```
Tests ──► Rapport ──► Build ──► Scan Trivy ──► Publication GHCR
 job « test »          └──────────── job « image » (needs: test) ───────────┘
```

---

## Étape 1 – Écrire le Dockerfile et tester l'image en local (15 min)

Créez `.dockerignore` à la racine : il empêche `.git`, les secrets et les tests d'entrer dans l'image.

```text
.git
.github
.venv
venv
__pycache__
*.pyc
.pytest_cache
.ruff_cache
.coverage
reports
tests
docs
secrets
*.db
.env
compose.yaml
docker-stack.yml
```

Créez `Dockerfile` :

```dockerfile
# syntax=docker/dockerfile:1

# ---------- étape 1 : installer les dépendances dans un dossier isolé
FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir \
    --prefix=/install -r requirements.txt

# ---------- étape 2 : image finale, sans outils de build
FROM python:3.12-slim
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=build /install /usr/local
COPY app/ ./app
# utilisateur non root ; /app lui appartient pour la base SQLite par défaut
RUN useradd --create-home --uid 10001 meetroom && chown meetroom:meetroom /app
USER meetroom
EXPOSE 8000
# /health renvoie 503 si la base est injoignable ou si FAIL_HEALTH=1
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

À comprendre :
- **Deux étapes** (`AS build`) : les outils d'installation ne finissent pas dans l'image finale.
- **`COPY requirements.txt` avant `COPY app/`** : tant que les dépendances ne changent pas, Docker réutilise la couche en cache.
- **`USER meetroom`** : l'API ne tourne pas en root.
- **`HEALTHCHECK`** : Docker (et plus tard Swarm) sait si le conteneur est en bonne santé.

Construisez et lancez :

```powershell
docker build -t meetroom:dev --build-arg APP_VERSION=dev .
docker run --rm -d --name meetroom-dev -p 8000:8000 meetroom:dev
```

Vérifiez :

```powershell
Invoke-RestMethod http://localhost:8000/health      # status = ok
Invoke-RestMethod http://localhost:8000/version     # version = dev
docker ps                                           # colonne STATUS : (healthy) après ~10 s
```

```bash
curl http://localhost:8000/health
curl http://localhost:8000/version
```

Ouvrez http://localhost:8000/docs et créez une réservation depuis Swagger.

Observez l'image :

```powershell
docker image ls meetroom          # taille de l'image
docker history meetroom:dev       # les couches
docker exec meetroom-dev whoami   # meetroom, pas root
docker stop meetroom-dev
```

- [ ] L'image se construit, `/health` répond `ok`, le conteneur passe `(healthy)`.

Commitez : `git add . ; git commit -m "feat: Dockerfile" ; git push`

---

## Étape 2 – Le job « test » et son rapport (15 min)

Créez `.github/workflows/ci.yml` avec ce premier contenu :

```yaml
name: CI MeetRoom

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    name: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
      - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1 # v6.3.0
        with:
          python-version: "3.12"
          cache: pip
      - run: pip install -r requirements-dev.txt
      - name: Qualité du code (ruff)
        run: |
          ruff check .
          ruff format --check .
      - name: Tests et couverture
        run: pytest --junitxml=reports/junit.xml --cov=app --cov-report=html:reports/couverture --cov-report=term
      - name: Conserver le rapport
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        if: always()              # même (surtout) si les tests échouent
        with:
          name: rapport-tests
          path: reports/
          retention-days: 14
```

À comprendre :
- **`permissions: contents: read`** : le jeton du workflow ne peut que lire le code.
- **`if: always()`** sur l'upload : le rapport est conservé **même quand les tests échouent**, c'est-à-dire quand on en a le plus besoin.
- **`retention-days: 14`** au lieu des 90 jours par défaut.

```powershell
git add .github ; git commit -m "ci: job test et rapport" ; git push
```

Sur GitHub : onglet **Actions** → le run **CI MeetRoom** → job **test**. En bas du résumé du run, section **Artifacts** : téléchargez `rapport-tests`, ouvrez `couverture/index.html`.

Depuis le terminal :

```powershell
gh run list --limit 3
gh run download --name rapport-tests --dir rapport
```

- [ ] Le job **test** est vert et l'artefact `rapport-tests` est téléchargeable.

---

## Étape 3 – Le job « image » : build, scan, publication (20 min)

Remplacez tout le contenu de `ci.yml` par la version complète de l'atelier :

```yaml
name: CI MeetRoom

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    name: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
      - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1 # v6.3.0
        with:
          python-version: "3.12"
          cache: pip
      - run: pip install -r requirements-dev.txt
      - name: Qualité du code (ruff)
        run: |
          ruff check .
          ruff format --check .
      - name: Tests et couverture
        run: pytest --junitxml=reports/junit.xml --cov=app --cov-report=html:reports/couverture --cov-report=term
      - name: Conserver le rapport
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        if: always()              # même (surtout) si les tests échouent
        with:
          name: rapport-tests
          path: reports/
          retention-days: 14

  image:
    name: image
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write             # publier dans GHCR
      security-events: write      # envoyer le rapport SARIF (onglet Security)
    env:
      PUBLIER: ${{ github.event_name != 'pull_request' }}
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
      - uses: docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069 # v4.4.1

      - name: Calculer les tags
        id: meta
        uses: docker/metadata-action@dc802804100637a589fabce1cb79ff13a1411302 # v6.2.0
        with:
          images: ghcr.io/${{ github.repository }}
          tags: |
            type=sha
            type=ref,event=branch
            type=semver,pattern={{version}}

      - name: Construire (image locale, pas encore publiée)
        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
        with:
          context: .
          load: true
          tags: meetroom:ci
          build-args: APP_VERSION=${{ github.ref_name }}-${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

      - name: Analyse des failles connues (bloquante)
        uses: aquasecurity/trivy-action@57a97c7e7821a5776cebc9bb87c984fa69cba8f1 # v0.35.0
        with:
          image-ref: meetroom:ci
          severity: CRITICAL,HIGH
          ignore-unfixed: true
          exit-code: "1"
          format: table

      - name: Analyse au format SARIF (pour l'onglet Security)
        if: always()
        uses: aquasecurity/trivy-action@57a97c7e7821a5776cebc9bb87c984fa69cba8f1 # v0.35.0
        with:
          image-ref: meetroom:ci
          severity: CRITICAL,HIGH,MEDIUM
          ignore-unfixed: true
          format: sarif
          output: trivy.sarif
          skip-setup-trivy: true

      - name: Envoyer le SARIF
        if: always() && hashFiles('trivy.sarif') != ''
        uses: github/codeql-action/upload-sarif@915412ff23e8b7659517e607487dbeae018f2934 # v4.39.5
        with:
          sarif_file: trivy.sarif

      - name: Connexion à GHCR
        if: env.PUBLIER == 'true'
        uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550 # v4.8.0
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Publier dans GHCR
        if: env.PUBLIER == 'true'
        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          build-args: APP_VERSION=${{ github.ref_name }}-${{ github.sha }}
          cache-from: type=gha
```

À comprendre :
- **`needs: test`** : pas d'image si les tests sont rouges.
- **Build avec `load: true`** : l'image reste sur le runner, sous le nom `meetroom:ci`, le temps d'être analysée.
- **Trivy bloquant** (`exit-code: "1"`) sur les failles CRITICAL et HIGH **qui ont un correctif** (`ignore-unfixed`).
- **Deuxième passage Trivy en SARIF** : les résultats apparaissent dans l'onglet **Security → Code scanning**.
- **`PUBLIER`** est faux sur une pull request : la PR teste et scanne, mais ne publie jamais.
- **`packages: write`** : le `GITHUB_TOKEN` du run peut publier dans GHCR. Aucun mot de passe à créer.
- **Actions épinglées par SHA** : un tag peut être déplacé par un attaquant, un SHA non. C'est exactement ce qui a protégé les utilisateurs de `trivy-action` lors de la compromission de mars 2026.

```powershell
git add .github ; git commit -m "ci: image, scan Trivy et publication GHCR" ; git push
```

Suivez le run : `gh run watch`.

Quand il est vert :
1. Page d'accueil du dépôt → colonne de droite **Packages** → `meetroom`. Vous voyez les tags `main` et `sha-xxxxxxx`.
2. Dans le journal du job **image**, étape *Analyse des failles connues*, repérez la ligne `Total: 0 (HIGH: 0, CRITICAL: 0)`.

> Si Trivy bloque sur une faille de l'image de base, c'est le pipeline qui fait son travail. Voir [04-depannage.md](04-depannage.md#trivy-bloque-le-pipeline).

- [ ] Run vert, image visible dans **Packages**.

---

## Étape 4 – Vérifier qu'une pull request ne publie rien (5 min)

```powershell
git switch -c feat/salle-tadoussac
```

Dans `app/db.py`, ajoutez une salle à `SEED_ROOMS` : `("Salle Tadoussac", 8)`.
Le test `test_seed_creates_three_rooms` va échouer : mettez-le à jour (4 salles, nouvelle liste).

```powershell
git commit -am "feat: salle Tadoussac" ; git push -u origin feat/salle-tadoussac
gh pr create --fill
```

Dans l'onglet **Checks** de la PR : **test** et **image** passent, mais les étapes *Connexion à GHCR* et *Publier dans GHCR* sont **skipped**. Fusionnez la PR (`gh pr merge --squash --delete-branch`) : le push sur `main` publie une nouvelle image.

- [ ] La PR n'a rien publié, la fusion a publié.

---

## Étape 5 – Dependabot (5 min)

Créez `.github/dependabot.yml` :

```yaml
version: 2
updates:
  - package-ecosystem: "pip"
    directory: "/"
    schedule:
      interval: "weekly"
    groups:
      mineures:
        update-types: ["minor", "patch"]

  - package-ecosystem: "docker"
    directory: "/"
    schedule:
      interval: "weekly"

  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
    groups:
      actions:
        patterns: ["*"]
```

```powershell
git add .github ; git commit -m "chore: Dependabot" ; git push
```

Sur GitHub :
1. **Insights → Dependency graph → Dependabot** : les trois écosystèmes apparaissent ; *Check for updates* force une vérification.
2. **Settings → Advanced Security** (ou *Code security*) : activez **Dependabot alerts** et **Dependabot security updates**.

Les premières PR Dependabot peuvent arriver dans les minutes qui suivent. Chacune déclenche la CI.

- [ ] `dependabot.yml` poussé, alertes activées.

---

## Bonus – Voir Trivy bloquer (5 min)

Sur une branche, ajoutez une dépendance volontairement ancienne et vulnérable à la fin de `requirements.txt` :

```text
Django==3.2.4
```

Poussez et ouvrez une PR. Le job **image** échoue à l'étape *Analyse des failles connues* : lisez le tableau (CVE, version corrigée), puis **fermez la PR sans la fusionner** et supprimez la branche.

---

## Ce que vous avez construit

| Exigence | Où dans `ci.yml` |
|---|---|
| Tests et rapport conservé | job `test`, `upload-artifact` + `if: always()` |
| Image Docker avec cache | `build-push-action`, `cache-from/to: type=gha` |
| Analyse des failles connues | `trivy-action`, `exit-code: "1"` |
| Publication GHCR hors PR | `login-action` + `push: true`, condition `PUBLIER` |
| Moindre privilège | `permissions` par job |
| Dépendances à jour | `.github/dependabot.yml` |
