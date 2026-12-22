"""Connexion Google de Sam (OAuth) et création des clients d'API.

GA4 et Search Console refusent d'ajouter un compte de service comme utilisateur :
l'outil lit donc les données avec la connexion de Sam (jeton d'actualisation).
"""

from collections.abc import Callable
from typing import Any

from google.oauth2.credentials import Credentials

from plateforme.config import Reglages
from plateforme.socle.services import ErreurPrevue

PORTEES = [
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
]
URL_JETON = "https://oauth2.googleapis.com/token"


class ConnexionGoogleManquante(ErreurPrevue):
    """La connexion Google n'est pas encore configurée."""


def identifiants_google(reglages: Reglages, jeton: str | None = None) -> Credentials:
    jeton = jeton or reglages.google_jeton_actualisation.get_secret_value()
    secret = reglages.google_client_secret.get_secret_value()
    if not (reglages.google_client_id and secret and jeton):
        raise ConnexionGoogleManquante(
            "La connexion Google n'est pas encore configurée : il manque le client OAuth, "
            "ou Sam ne s'est pas encore connecté à l'outil avec son compte Google."
        )
    return Credentials(
        token=None,
        refresh_token=jeton,
        client_id=reglages.google_client_id,
        client_secret=secret,
        token_uri=URL_JETON,
        scopes=PORTEES,
    )


def client_ga4(identifiants: Credentials) -> Any:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient

    return BetaAnalyticsDataClient(credentials=identifiants)


def service_search_console(identifiants: Credentials) -> Any:
    from googleapiclient.discovery import build

    return build("searchconsole", "v1", credentials=identifiants, cache_discovery=False)


class FournisseursGoogle:
    """Crée les clients GA4 et Search Console à la demande, une seule fois chacun."""

    def __init__(self, reglages: Reglages, source_jeton: Callable[[], str | None] = lambda: None) -> None:
        self._reglages = reglages
        # Rend le jeton Google enregistré lors de la connexion de Sam (None s'il n'y en a pas).
        self._source_jeton = source_jeton
        self._jeton: str | None = None
        self._ga4: Any = None
        self._search_console: Any = None

    def _identifiants(self) -> Credentials:
        jeton = self._source_jeton()
        if jeton != self._jeton:  # Sam s'est reconnecté : on recrée les clients.
            self._jeton, self._ga4, self._search_console = jeton, None, None
        return identifiants_google(self._reglages, jeton)

    def ga4(self) -> Any:
        identifiants = self._identifiants()
        if self._ga4 is None:
            self._ga4 = client_ga4(identifiants)
        return self._ga4

    def search_console(self) -> Any:
        identifiants = self._identifiants()
        if self._search_console is None:
            self._search_console = service_search_console(identifiants)
        return self._search_console
