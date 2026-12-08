"""Configuration de MeetRoom, lue dans les variables d'environnement.

DATABASE_URL           URL SQLAlchemy. Peut contenir {password}, remplacé par
                       le contenu du fichier DATABASE_PASSWORD_FILE (secret Docker).
DATABASE_PASSWORD_FILE Chemin du secret, par exemple /run/secrets/db_password.
APP_VERSION            Version affichée par /version (fixée au build de l'image).
SEED                   "1" (défaut) : crée trois salles si la base est vide.
FAIL_HEALTH            "1" : /health répond 503 (pour l'exercice de rollback).
"""

import os
from pathlib import Path
from urllib.parse import quote_plus

DEFAULT_DATABASE_URL = "sqlite:///./meetroom.db"


def database_url() -> str:
    url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    password_file = os.getenv("DATABASE_PASSWORD_FILE")
    if "{password}" in url:
        if not password_file:
            raise RuntimeError("DATABASE_URL contient {password} mais DATABASE_PASSWORD_FILE est vide")
        password = Path(password_file).read_text(encoding="utf-8").strip()
        url = url.replace("{password}", quote_plus(password))  # caractères spéciaux encodés
    return url


def app_version() -> str:
    return os.getenv("APP_VERSION", "dev")


def seed_enabled() -> bool:
    return os.getenv("SEED", "1") == "1"


def fail_health() -> bool:
    return os.getenv("FAIL_HEALTH", "0") == "1"
