# 00 – Préparer son poste (avant la formation, 30 min)

## 1. Installer les outils

| Outil | Pourquoi | Vérification |
|---|---|---|
| **Docker Desktop** (récent) | Images, Compose, Swarm | `docker version` affiche *Client* **et** *Server* |
| **Git** | Versionner et pousser | `git --version` |
| **VS Code** (ou un IDE JetBrains) | Éditer YAML, Dockerfile, Python | — |
| **GitHub CLI** `gh` (recommandé) | Journaux et relances depuis le terminal | `gh --version` |
| Compte **GitHub** | Actions, GHCR, Dependabot | — |

Python n'est **pas obligatoire** : les tests peuvent tourner dans un conteneur (voir le README).

### Windows : réglages de Docker Desktop

1. Settings → General : **Use the WSL 2 based engine** coché.
2. Settings → Resources : au moins **4 Go de mémoire**.
3. Docker Desktop doit être **démarré** (icône de baleine immobile) avant chaque commande.

Travaillez dans **PowerShell** (les commandes du guide sont données pour PowerShell, avec l'équivalent bash quand il diffère).

## 2. Vérifier que Docker fonctionne

```powershell
docker version
docker run --rm hello-world
docker compose version
```

Les trois commandes doivent réussir. Sinon, voir [04-depannage.md](04-depannage.md).

## 3. Récupérer le projet et créer votre dépôt GitHub

1. Dézippez `meetroom-participants.zip` dans un dossier de travail, par exemple `C:\formation\meetroom`.
2. Sur GitHub, créez un dépôt **public** vide nommé `meetroom` (sans README).
   Un dépôt public donne accès gratuitement aux rulesets, à l'onglet Security et aux minutes d'Actions.
3. Dans le dossier du projet :

```powershell
cd C:\formation\meetroom
git init -b main
git add .
git commit -m "chore: projet de départ MeetRoom"
git remote add origin https://github.com/<votre-compte>/meetroom.git
git push -u origin main
```

4. Connectez la CLI GitHub : `gh auth login` (choisir GitHub.com, HTTPS, navigateur).

## 4. Créer le mot de passe de la base (local uniquement)

```powershell
Copy-Item secrets\db_password.example.txt secrets\db_password.txt
```

```bash
cp secrets/db_password.example.txt secrets/db_password.txt
```

Le fichier `secrets/db_password.txt` est ignoré par Git (`.gitignore`). Ne le commitez jamais.

## 5. Lancer les tests une première fois

```powershell
docker run --rm -v "${PWD}:/src" -w /src python:3.12-slim `
  sh -c "pip install -q -r requirements-dev.txt && pytest"
```

Attendu : `12 passed`. Vous êtes prêt.

## 6. Pré-télécharger les images (gagne du temps le jour J)

```powershell
docker pull python:3.12-slim
docker pull postgres:16-alpine
docker pull nginx:stable-alpine
```
