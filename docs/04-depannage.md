# 04 – Dépannage

## Docker Desktop

| Symptôme | Cause probable | Solution |
|---|---|---|
| `error during connect` / `Cannot connect to the Docker daemon` | Docker Desktop arrêté | Démarrer Docker Desktop, attendre l'icône immobile |
| `docker version` n'affiche pas de bloc *Server* | Moteur en cours de démarrage ou WSL 2 absent | Settings → General → WSL 2 ; `wsl --update` dans PowerShell administrateur |
| `port is already allocated` sur 8080 ou 8000 | Un autre conteneur (ou Compose / la stack) utilise le port | `docker ps` puis `docker compose down` ou `docker stack rm meetroom` |
| Build très lent la première fois | Téléchargement des images de base | Normal ; pré-télécharger (voir 00-preparation) |
| `docker run -v "${PWD}:/src"` : dossier vide dans le conteneur | Chemin avec caractères spéciaux, ou partage de fichiers refusé | Travailler dans un chemin simple (`C:\formation\meetroom`) |

## Dockerfile et image

| Symptôme | Solution |
|---|---|
| Conteneur `(unhealthy)` | `docker logs <conteneur>` ; `docker inspect --format "{{json .State.Health}}" <conteneur>` |
| `sqlite3.OperationalError: unable to open database file` | Le dossier `/app` doit appartenir à `meetroom` : vérifier la ligne `chown` du Dockerfile |
| L'image contient `.git` ou `secrets/` | Vérifier `.dockerignore`, reconstruire avec `--no-cache` |

## GitHub Actions

| Symptôme dans le journal | Cause | Solution |
|---|---|---|
| Le workflow ne se déclenche pas | Fichier hors de `.github/workflows/`, ou YAML invalide | Vérifier le chemin ; l'onglet Actions affiche l'erreur de syntaxe |
| `Invalid workflow file` | Indentation YAML (tabulations interdites) | Espaces uniquement, 2 par niveau |
| `denied: permission_denied: write_package` | `packages: write` absent du job `image` | Ajouter la permission ; vérifier *Settings → Actions → General → Workflow permissions* |
| `repository name must be lowercase` | Compte GitHub avec majuscules utilisé à la main | Laisser `metadata-action` construire le nom (il le met en minuscules) |
| `Resource not accessible by integration` à l'envoi du SARIF | `security-events: write` absent, ou dépôt privé sans Advanced Security | Ajouter la permission ; utiliser un dépôt public |
| Le bouton *Run workflow* n'apparaît pas | `workflow_dispatch` absent de la branche par défaut | Fusionner sur `main` d'abord |
| Le check requis reste *Expected — Waiting for status* | Le workflow ne tourne pas pour ce changement (ex. `paths-ignore`) | Ne pas exiger un check que des chemins ignorés empêchent de tourner, ou retirer le filtre |

### Trivy bloque le pipeline

C'est voulu : une faille CRITICAL ou HIGH **corrigeable** a été trouvée. Lisez le tableau : colonne *Library*, *Installed Version*, *Fixed Version*.

1. **Paquet Python** : montez la version dans `requirements.txt` (ou fusionnez la PR Dependabot correspondante).
2. **Paquet système de l'image de base** : reconstruisez sans cache pour récupérer la dernière `python:3.12-slim` ; si ce n'est pas suffisant, attendez la nouvelle image de base (Dependabot `docker` la proposera).
3. **Faux positif ou risque accepté** : créez un fichier `.trivyignore` avec l'identifiant CVE **et un commentaire qui justifie la décision et donne une date de revue**. Jamais sans justification.

## Swarm

| Symptôme | Solution |
|---|---|
| `REPLICAS 0/3` qui ne monte pas | `docker service ps meetroom_api --no-trunc` : la colonne ERROR donne la cause |
| `secret not found: db_password` | `docker secret create db_password secrets/db_password.txt` avant le déploiement |
| `No such image: meetroom:1.0.0` | Construire l'image en local (B2), ou utiliser une image GHCR |
| Image GHCR : `denied` ou `unauthorized` | `docker login ghcr.io` puis `--with-registry-auth`, ou rendre le paquet public |
| Nginx répond `502 Bad Gateway` | L'API n'est pas encore saine : `docker service ps meetroom_api` |
| L'API redémarre en boucle avec `password authentication failed` | Le volume `pgdata` a été créé avec un autre mot de passe : `docker stack rm meetroom`, `docker volume rm meetroom_pgdata`, redéployer |
| `This node is not a swarm manager` | `docker swarm init` |
| Les tâches restent `Pending` | Contrainte de placement impossible ou ressources insuffisantes : `docker service ps --no-trunc` |
