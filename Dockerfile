# syntax=docker/dockerfile:1

# ---------- étape 1 : installer les dépendances dans un dossier isolé
FROM python:3.15-slim AS build
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir \
    --prefix=/install -r requirements.txt

# ---------- étape 2 : image finale, sans outils de build
FROM python:3.15-slim
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
# CORRECTIF SÉCURITÉ : appliquer les mises à jour Debian publiées depuis la
# construction de python:3.12-slim (ex. OpenSSL, zstd signalés par Trivy).
# Sans cette étape, le scan bloque la publication sur des failles déjà corrigées.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*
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
