"""Échanges avec le serveur OAuth de Google (connexion de Sam)."""

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

import httpx

from plateforme.connecteurs.identifiants import PORTEES as PORTEES_DONNEES

URL_AUTORISATION = "https://accounts.google.com/o/oauth2/v2/auth"
URL_JETON = "https://oauth2.googleapis.com/token"
URL_INFOS_UTILISATEUR = "https://openidconnect.googleapis.com/v1/userinfo"
PORTEES = ["openid", "email", *PORTEES_DONNEES]


class ErreurGoogle(RuntimeError):
    pass


@dataclass
class ResultatConnexion:
    courriel: str
    courriel_verifie: bool
    jeton_actualisation: str | None


class ClientGoogleOAuth(Protocol):
    def url_autorisation(self, etat: str) -> str: ...

    async def terminer_connexion(self, code: str) -> ResultatConnexion: ...


class GoogleOAuth:
    def __init__(self, client_id: str, client_secret: str, url_retour: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.url_retour = url_retour

    def url_autorisation(self, etat: str) -> str:
        return URL_AUTORISATION + "?" + urlencode(
            {
                "client_id": self.client_id,
                "redirect_uri": self.url_retour,
                "response_type": "code",
                "scope": " ".join(PORTEES),
                "state": etat,
                # « offline » et « consent » : Google renvoie un jeton d'actualisation à chaque connexion.
                "access_type": "offline",
                "prompt": "consent",
            }
        )

    async def terminer_connexion(self, code: str) -> ResultatConnexion:
        async with httpx.AsyncClient(timeout=20) as http:
            reponse = await http.post(
                URL_JETON,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.url_retour,
                    "grant_type": "authorization_code",
                },
            )
            if reponse.status_code != 200:
                raise ErreurGoogle(f"Google a refusé l'échange du code ({reponse.status_code}).")
            jetons = reponse.json()
            infos = await http.get(
                URL_INFOS_UTILISATEUR, headers={"Authorization": f"Bearer {jetons['access_token']}"}
            )
            if infos.status_code != 200:
                raise ErreurGoogle(f"Google n'a pas fourni l'adresse du compte ({infos.status_code}).")
            utilisateur = infos.json()
        return ResultatConnexion(
            courriel=str(utilisateur.get("email", "")).lower(),
            courriel_verifie=bool(utilisateur.get("email_verified")),
            jeton_actualisation=jetons.get("refresh_token"),
        )
