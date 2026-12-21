"""Réglages lus dans les variables d'environnement (ou un fichier .env local).

Aucun identifiant n'est écrit dans le code : en production, ils viennent
du gestionnaire de secrets de Google Cloud.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATEFORME_", extra="ignore")

    # SQLite en local pour développer ; PostgreSQL (Neon) en production,
    # par exemple postgresql+psycopg://utilisateur:motdepasse@hote/base
    url_base_donnees: str = "sqlite:///plateforme.db"
    hote: str = "127.0.0.1"
    port: int = 8080


@lru_cache
def reglages() -> Reglages:
    return Reglages()
