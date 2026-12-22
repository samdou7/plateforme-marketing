"""Parcours complet de connexion, avec un faux Google."""

import base64
import hashlib
import secrets
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy.orm import Session, sessionmaker
from starlette.testclient import TestClient

from plateforme.acces.fournisseur import FournisseurAcces
from plateforme.acces.google_oauth import ResultatConnexion
from plateforme.config import Reglages
from plateforme.connecteurs.identifiants import FournisseursGoogle
from plateforme.serveur import creer_serveur

URL = "https://outil.exemple.ca"
RETOUR_CLIENT = "https://claude.ai/api/mcp/auth_callback"
SECRET = "secret-de-test-du-client-oauth"


class FauxGoogle:
    def __init__(self, courriel: str = "sam@exemple.ca") -> None:
        self.courriel = courriel

    def url_autorisation(self, etat: str) -> str:
        return f"https://accounts.google.com/o/oauth2/v2/auth?state={etat}"

    async def terminer_connexion(self, code: str) -> ResultatConnexion:
        return ResultatConnexion(courriel=self.courriel, courriel_verifie=True, jeton_actualisation="jeton-google-1")


def _pkce() -> tuple[str, str]:
    verificateur = secrets.token_urlsafe(48)
    defi = base64.urlsafe_b64encode(hashlib.sha256(verificateur.encode()).digest()).rstrip(b"=").decode()
    return verificateur, defi


@pytest.fixture
def outil(fabrique: sessionmaker[Session]):
    def construire(courriel_google: str = "sam@exemple.ca"):
        acces = FournisseurAcces(fabrique, FauxGoogle(courriel_google), "Sam@exemple.ca", SECRET)
        google = FournisseursGoogle(Reglages(), acces.jeton_google)
        serveur = creer_serveur(fabrique, google, acces, URL)
        app = serveur.streamable_http_app(stateless_http=True, json_response=True, host="0.0.0.0")
        return acces, TestClient(app, base_url=URL)

    return construire


def _connecter(client: TestClient) -> tuple[dict, str]:
    inscription = client.post(
        "/register",
        json={"redirect_uris": [RETOUR_CLIENT], "client_name": "Claude", "token_endpoint_auth_method": "none"},
    )
    assert inscription.status_code == 201, inscription.text
    client_id = inscription.json()["client_id"]
    verificateur, defi = _pkce()
    autorisation = client.get(
        "/authorize",
        params={
            "client_id": client_id,
            "redirect_uri": RETOUR_CLIENT,
            "response_type": "code",
            "code_challenge": defi,
            "code_challenge_method": "S256",
            "state": "etat-claude",
        },
        follow_redirects=False,
    )
    assert autorisation.status_code == 302
    etat_google = parse_qs(urlparse(autorisation.headers["location"]).query)["state"][0]
    retour = client.get(
        "/auth/google/callback", params={"state": etat_google, "code": "code-google"}, follow_redirects=False
    )
    return {"client_id": client_id, "verificateur": verificateur, "retour": retour}, etat_google


def _appel_mcp(client: TestClient, jeton: str | None) -> int:
    entetes = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    if jeton:
        entetes["Authorization"] = f"Bearer {jeton}"
    corps = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "essai", "version": "1"}},
    }
    return client.post("/mcp", json=corps, headers=entetes).status_code


def test_connexion_complete_puis_acces_a_l_outil(outil) -> None:
    acces, http = outil()
    with http as client:
        assert _appel_mcp(client, None) == 401

        connexion, _ = _connecter(client)
        retour = connexion["retour"]
        assert retour.status_code == 302
        parametres = parse_qs(urlparse(retour.headers["location"]).query)
        assert retour.headers["location"].startswith(RETOUR_CLIENT)
        assert parametres["state"] == ["etat-claude"]

        jetons = client.post(
            "/token",
            data={
                "grant_type": "authorization_code",
                "code": parametres["code"][0],
                "redirect_uri": RETOUR_CLIENT,
                "client_id": connexion["client_id"],
                "code_verifier": connexion["verificateur"],
            },
        )
        assert jetons.status_code == 200, jetons.text
        acces_jeton = jetons.json()["access_token"]
        assert _appel_mcp(client, acces_jeton) == 200
        assert _appel_mcp(client, "jeton-invente") == 401

        # Le jeton Google de Sam est gardé (chiffré) pour lire GA4 et Search Console.
        assert acces.jeton_google() == "jeton-google-1"

        # Le code ne sert qu'une fois.
        deuxieme = client.post(
            "/token",
            data={
                "grant_type": "authorization_code",
                "code": parametres["code"][0],
                "redirect_uri": RETOUR_CLIENT,
                "client_id": connexion["client_id"],
                "code_verifier": connexion["verificateur"],
            },
        )
        assert deuxieme.status_code == 400

        # Rotation : le nouveau jeton fonctionne, l'ancien non.
        nouveaux = client.post(
            "/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": jetons.json()["refresh_token"],
                "client_id": connexion["client_id"],
            },
        )
        assert nouveaux.status_code == 200, nouveaux.text
        assert _appel_mcp(client, nouveaux.json()["access_token"]) == 200
        assert _appel_mcp(client, acces_jeton) == 401


def test_compte_google_non_autorise_refuse(outil) -> None:
    acces, http = outil(courriel_google="quelquun@autre.ca")
    with http as client:
        connexion, _ = _connecter(client)
        assert connexion["retour"].status_code == 403
        assert "pas autorisé" in connexion["retour"].text
        assert acces.jeton_google() is None


def test_demande_inconnue_refusee(outil) -> None:
    _, http = outil()
    with http as client:
        reponse = client.get("/auth/google/callback", params={"state": "faux", "code": "x"})
        assert reponse.status_code == 403
        assert "expiré" in reponse.text


def test_sante_sans_connexion(outil) -> None:
    _, http = outil()
    with http as client:
        assert client.get("/sante").json() == {"etat": "ok"}
