"""Réglages lus dans les variables d'environnement (ou un fichier .env local).

Aucun identifiant n'est écrit dans le code : en production, ils viennent
du gestionnaire de secrets de Google Cloud.
"""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATEFORME_", extra="ignore")

    # SQLite en local pour développer ; PostgreSQL (Neon) en production,
    # par exemple postgresql+psycopg://utilisateur:motdepasse@hote/base
    url_base_donnees: str = "sqlite:///plateforme.db"
    hote: str = "127.0.0.1"
    port: int = 8080

    # Adresse publique du serveur, ex. https://plateforme-marketing-….run.app.
    # Quand elle est fournie, la connexion sécurisée est activée.
    url_publique: str = ""
    # Seul ce compte Google peut se connecter à l'outil.
    courriel_autorise: str = ""

    # Connexion Google de Sam (OAuth), pour lire GA4 et Search Console.
    # En production, ces valeurs viennent du gestionnaire de secrets de Google Cloud.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    # Facultatif : pour développer en local sans passer par la connexion.
    google_jeton_actualisation: SecretStr = SecretStr("")


@lru_cache
def reglages() -> Reglages:
    return Reglages()
