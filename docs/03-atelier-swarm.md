# Atelier 3 – MeetRoom sur Docker Swarm, derrière Nginx (60 min)

**Objectif :** faire tourner MeetRoom avec Compose, puis sur Swarm (API ×3, Nginx ×2, PostgreSQL ×1), scaler, mettre à jour sans interruption et revenir en arrière.

Tout se passe sur **Docker Desktop**, qui sait faire un cluster Swarm d'un seul nœud.

```
                 port 8080 (seul port publié)
navigateur ───►  nginx ×2  ──►  api ×3  ──►  db ×1 (volume pgdata)
                 └──────── réseau interne « back » ────────┘
```

Prérequis : `secrets/db_password.txt` existe (voir [00-preparation.md](00-preparation.md#4-créer-le-mot-de-passe-de-la-base-local-uniquement)).

---

## Partie A – Docker Compose (20 min)

### A1. La configuration Nginx

Créez `nginx/default.conf` :

```nginx
# Reverse proxy MeetRoom : seul Nginx publie un port, l'API reste interne.
server {
    listen 80;
    server_name _;
    client_max_body_size 1m;

    # DNS interne de Docker (Compose et Swarm). La résolution se fait à chaque
    # requête : Nginx démarre même si l'API n'est pas encore prête.
    resolver 127.0.0.11 valid=10s ipv6=off;
    set $meetroom_api http://api:8000;

    location / {
        proxy_pass $meetroom_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 3s;
        proxy_read_timeout 15s;
    }

    # Santé de Nginx lui-même
    location = /nginx-health {
        access_log off;
        return 200 "ok\n";
    }
}
```

À comprendre : `resolver 127.0.0.11` est le DNS interne de Docker. Le nom `api` est résolu à chaque requête : Nginx démarre même si l'API n'est pas encore prête, et suit les réplicas qui changent.

### A2. Le fichier Compose

Créez `compose.yaml` :

```yaml
# MeetRoom en local avec Docker Desktop : docker compose up -d --build
# Puis http://localhost:8080/docs
name: meetroom

services:
  api:
    build:
      context: .
      args:
        APP_VERSION: compose
    image: meetroom:local
    environment:
      DATABASE_URL: postgresql+psycopg://meetroom:{password}@db:5432/meetroom
      DATABASE_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
    depends_on:
      db:
        condition: service_healthy
    networks: [back]

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: meetroom
      POSTGRES_DB: meetroom
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U meetroom -d meetroom"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks: [back]

  nginx:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      api:
        condition: service_healthy
    networks: [back]

networks:
  back: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

À comprendre :
- **Un seul port publié** (`8080`, Nginx). L'API et la base ne sont joignables que sur le réseau `back`.
- **Le mot de passe** est un *secret* monté dans `/run/secrets/db_password`, jamais une variable d'environnement en clair.
- **`pgdata`** est un volume nommé : les données survivent aux conteneurs.
- **`depends_on` + `condition: service_healthy`** : l'ordre de démarrage suit les healthchecks.

### A3. Lancer et vérifier

```powershell
docker compose up -d --build
docker compose ps                         # api et db : (healthy)
Invoke-RestMethod http://localhost:8080/health
Invoke-RestMethod http://localhost:8080/rooms
```

Ouvrez http://localhost:8080/docs et créez une réservation.

### A4. Réseaux : qui parle à qui ?

```powershell
docker network ls                                    # meetroom_back
Invoke-RestMethod http://localhost:8000/health       # ÉCHEC : l'API n'est pas publiée
docker compose exec nginx wget -qO- http://api:8000/health   # OK depuis le réseau interne
```

### A5. Volumes : les données survivent-elles ?

```powershell
docker compose down          # supprime les conteneurs, garde le volume
docker compose up -d
Invoke-RestMethod http://localhost:8080/bookings      # votre réservation est toujours là
docker volume ls                                      # meetroom_pgdata
```

`docker compose down -v` supprimerait aussi le volume, donc les données.

### A6. Arrêter Compose avant Swarm

Compose et la stack Swarm publient tous deux le port 8080 :

```powershell
docker compose down
```

- [ ] Compose : MeetRoom répond sur 8080, l'API n'est pas joignable directement, les données survivent à `down`.

---

## Partie B – Docker Swarm (30 min)

### B1. Initialiser le cluster

```powershell
docker swarm init
docker node ls          # un nœud : Leader, Ready, Active
```

> Message *could not choose an IP address to advertise* : `docker swarm init --advertise-addr 127.0.0.1`

### B2. Créer le secret et deux versions de l'image

```powershell
docker secret create db_password secrets/db_password.txt
docker secret ls

docker build -t meetroom:1.0.0 --build-arg APP_VERSION=1.0.0 .
docker build -t meetroom:1.1.0 --build-arg APP_VERSION=1.1.0 .
```

Sur un cluster d'un seul nœud, les images locales suffisent. Sur un vrai cluster, chaque nœud doit pouvoir les tirer d'un registre (GHCR) : voir B8.

### B3. Le fichier de stack

Créez `docker-stack.yml` :

```yaml
# MeetRoom sur Docker Swarm (Docker Desktop : un seul nœud suffit).
#   docker swarm init
#   docker secret create db_password secrets/db_password.txt
#   docker stack deploy -c docker-stack.yml meetroom
# Image utilisée : variable MEETROOM_IMAGE, sinon meetroom:1.0.0 (construite en local).

services:
  api:
    image: ${MEETROOM_IMAGE:-meetroom:1.0.0}
    environment:
      DATABASE_URL: postgresql+psycopg://meetroom:{password}@db:5432/meetroom
      DATABASE_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
    networks: [back]
    deploy:
      replicas: 3
      update_config:
        parallelism: 1          # une tâche à la fois
        delay: 5s
        order: start-first      # la nouvelle démarre avant l'arrêt de l'ancienne
        monitor: 60s            # surveillance après chaque tâche mise à jour
        failure_action: rollback
      rollback_config:
        parallelism: 1
        order: stop-first
      restart_policy:
        condition: on-failure
        max_attempts: 5

  nginx:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 8080
        mode: ingress           # routing mesh : le port répond sur chaque nœud
    configs:
      - source: nginx_conf
        target: /etc/nginx/conf.d/default.conf
    networks: [back]
    deploy:
      replicas: 2

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: meetroom
      POSTGRES_DB: meetroom
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U meetroom -d meetroom"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks: [back]
    deploy:
      replicas: 1               # une base = un seul réplica, épinglé au manager
      placement:
        constraints: [node.role == manager]

networks:
  back:
    driver: overlay

volumes:
  pgdata: {}

secrets:
  db_password:
    external: true              # créé avant le déploiement : docker secret create

configs:
  nginx_conf:
    file: ./nginx/default.conf
```

Différences avec Compose :
- **`deploy:`** : réplicas, mise à jour progressive, retour arrière, placement.
- **`build:` n'existe pas** : Swarm déploie des images déjà construites.
- **Réseau `overlay`** : il couvre tous les nœuds du cluster.
- **`configs:`** : la configuration Nginx est distribuée par Swarm, sans montage de dossier.
- **`db` épinglée au manager** : son volume est local à un nœud.

### B4. Déployer

```powershell
docker stack deploy -c docker-stack.yml meetroom
docker stack services meetroom     # REPLICAS 3/3, 2/2, 1/1 après quelques secondes
docker service ps meetroom_api     # une ligne par tâche
```

> Message *image meetroom:1.0.0 could not be accessed on a registry* : normal en local, l'image est sur votre machine.

Vérifiez la répartition entre les réplicas (le `hostname` change) :

```powershell
1..9 | ForEach-Object { (Invoke-RestMethod http://localhost:8080/version).hostname }
```

```bash
for i in $(seq 9); do curl -s http://localhost:8080/version; echo; done
```

### B5. Scaler

```powershell
docker service scale meetroom_api=5
docker service ps meetroom_api
1..10 | ForEach-Object { (Invoke-RestMethod http://localhost:8080/version).hostname } | Sort-Object -Unique
```

Cinq noms d'hôte différents : Nginx parle à l'IP virtuelle du service, Swarm répartit.

### B6. Mise à jour progressive, sans interruption

Ouvrez un **deuxième terminal** qui interroge l'API en continu :

```powershell
while ($true) {
  try { "{0}  {1}" -f (Get-Date -Format HH:mm:ss), (Invoke-RestMethod http://localhost:8080/version).version }
  catch { "{0}  ERREUR" -f (Get-Date -Format HH:mm:ss) }
  Start-Sleep -Milliseconds 500
}
```

```bash
while true; do echo "$(date +%T) $(curl -s http://localhost:8080/version)"; sleep 0.5; done
```

Dans le premier terminal :

```powershell
docker service update --image meetroom:1.1.0 meetroom_api
docker service ps meetroom_api
```

Les versions passent de `1.0.0` à `1.1.0` une tâche à la fois (`parallelism: 1`, `order: start-first`), sans ligne `ERREUR`.

### B7. Retour arrière

Manuel :

```powershell
docker service rollback meetroom_api
docker service inspect meetroom_api --format "{{.Spec.TaskTemplate.ContainerSpec.Image}}"
```

**Automatique** : on déploie une version dont le healthcheck échoue.

```powershell
docker service update --env-add FAIL_HEALTH=1 meetroom_api
docker service ps meetroom_api              # tâches en échec (unhealthy)
docker service inspect meetroom_api --format "{{.UpdateStatus.State}}"
```

Après une minute environ, l'état passe à `rollback_completed` : grâce à `failure_action: rollback`, Swarm est revenu seul à la configuration précédente. Le deuxième terminal n'a quasiment pas vu d'erreur, car les anciennes tâches ont continué de servir.

### B8. (Option) Déployer l'image publiée par votre CI

Votre paquet GHCR est **privé** par défaut. Deux possibilités :
- le rendre public : page du paquet → **Package settings → Change visibility** ;
- ou se connecter avec un *Personal access token (classic)* ayant le droit `read:packages` :

```powershell
docker login ghcr.io -u <votre-compte>        # mot de passe = le jeton
```

Puis déployez un **tag immuable** (copiez un tag `sha-…` depuis la page du paquet) :

```powershell
$env:MEETROOM_IMAGE = "ghcr.io/<votre-compte>/meetroom:sha-1a2b3c4"
docker stack deploy -c docker-stack.yml meetroom --with-registry-auth
Invoke-RestMethod http://localhost:8080/version     # version = main-<sha du commit>
```

```bash
MEETROOM_IMAGE=ghcr.io/<votre-compte>/meetroom:sha-1a2b3c4 \
  docker stack deploy -c docker-stack.yml meetroom --with-registry-auth
```

La boucle est bouclée : **push → CI → GHCR → Swarm → Nginx**.

- [ ] Stack déployée, scaling à 5, mise à jour sans erreur, rollback manuel et automatique observés.

---

## Partie C – Nettoyer (5 min)

```powershell
docker stack rm meetroom
docker secret rm db_password
docker swarm leave --force
docker volume rm meetroom_pgdata
docker compose down -v
```

Vérifiez : `docker ps` est vide, `docker info` affiche `Swarm: inactive`.

## Questions pour le partage

1. Sur quel nœud tourne la base, et pourquoi pas sur un autre ?
2. Qu'a vu un utilisateur pendant la mise à jour ? Et pendant le rollback automatique ?
3. Quel tag avez-vous déployé en B8, et pourquoi jamais `latest` ?
