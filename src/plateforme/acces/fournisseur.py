"""Serveur d'autorisation OAuth de l'outil, qui délègue la connexion à Google.

Parcours :
1. Claude ou ChatGPT s'inscrit (/register), puis envoie Sam sur /authorize.
2. L'outil redirige vers Google ; Sam s'y connecte.
3. Google revient sur /auth/google/callback. L'outil vérifie que le compte est celui autorisé,
   garde (chiffré) le jeton Google qui sert à lire GA4 et Search Console, puis renvoie un code
   à Claude ou ChatGPT, qui l'échange contre ses propres jetons d'accès.
"""

import secrets
import time
from collections.abc import Callable

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    RefreshToken,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from plateforme.acces.chiffrement import chiffrer, dechiffrer, empreinte
from plateforme.acces.google_oauth import ClientGoogleOAuth
from plateforme.acces.modeles import ClientOAuth, CodeAutorisation, ConnexionGoogle, DemandeAutorisation, Jeton
from plateforme.db import transaction

PORTEE_OUTIL = "outil"
DUREE_DEMANDE = 10 * 60
DUREE_CODE = 5 * 60
DUREE_ACCES = 60 * 60
DUREE_ACTUALISATION = 90 * 24 * 60 * 60

ACCES = "acces"
ACTUALISATION = "actualisation"


class AccesRefuse(Exception):
    """La connexion Google a échoué ou le compte n'est pas autorisé. Le message est montré à Sam."""


class FournisseurAcces:
    def __init__(
        self,
        fabrique: sessionmaker[Session],
        google: ClientGoogleOAuth,
        courriel_autorise: str,
        secret_chiffrement: str,
        horloge: Callable[[], float] = time.time,
    ) -> None:
        if not courriel_autorise:
            raise ValueError("Le courriel autorisé doit être configuré pour activer la connexion.")
        self._fabrique = fabrique
        self._google = google
        self._courriel_autorise = courriel_autorise.strip().lower()
        self._secret = secret_chiffrement
        self._horloge = horloge

    # Inscription des clients (Claude, ChatGPT)

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        with transaction(self._fabrique) as s:
            client = s.get(ClientOAuth, client_id)
            return OAuthClientInformationFull.model_validate_json(client.infos) if client else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        with transaction(self._fabrique) as s:
            s.merge(ClientOAuth(client_id=client_info.client_id, infos=client_info.model_dump_json()))

    # Connexion déléguée à Google

    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        etat = secrets.token_urlsafe(32)
        with transaction(self._fabrique) as s:
            s.execute(delete(DemandeAutorisation).where(DemandeAutorisation.expire_le < self._horloge()))
            s.add(
                DemandeAutorisation(
                    etat_google=etat,
                    client_id=client.client_id,
                    parametres=params.model_dump_json(),
                    expire_le=self._horloge() + DUREE_DEMANDE,
                )
            )
        return self._google.url_autorisation(etat)

    async def terminer_connexion_google(self, etat: str, code: str) -> str:
        """Traite le retour de Google et rend l'adresse où renvoyer Claude ou ChatGPT."""
        with transaction(self._fabrique) as s:
            demande = s.get(DemandeAutorisation, etat)
            if demande is None or demande.expire_le < self._horloge():
                raise AccesRefuse("Cette demande de connexion a expiré. Recommence depuis Claude ou ChatGPT.")
            client_id, parametres = demande.client_id, AuthorizationParams.model_validate_json(demande.parametres)
            s.delete(demande)

        resultat = await self._google.terminer_connexion(code)
        if not resultat.courriel_verifie or resultat.courriel != self._courriel_autorise:
            raise AccesRefuse("Ce compte Google n'est pas autorisé à utiliser cet outil.")

        code_outil = secrets.token_urlsafe(32)
        donnees_code = AuthorizationCode(
            code="",
            scopes=parametres.scopes or [PORTEE_OUTIL],
            expires_at=self._horloge() + DUREE_CODE,
            client_id=client_id,
            code_challenge=parametres.code_challenge,
            redirect_uri=parametres.redirect_uri,
            redirect_uri_provided_explicitly=parametres.redirect_uri_provided_explicitly,
            resource=parametres.resource,
            subject=resultat.courriel,
        )
        with transaction(self._fabrique) as s:
            if resultat.jeton_actualisation:
                connexion = s.get(ConnexionGoogle, 1) or ConnexionGoogle(id=1)
                connexion.courriel = resultat.courriel
                connexion.jeton_chiffre = chiffrer(resultat.jeton_actualisation, self._secret)
                s.merge(connexion)
            s.add(CodeAutorisation(empreinte=empreinte(code_outil), donnees=donnees_code.model_dump_json()))
        return construct_redirect_uri(str(parametres.redirect_uri), code=code_outil, state=parametres.state)

    def jeton_google(self) -> str | None:
        """Jeton d'actualisation Google de Sam, déchiffré, ou None s'il ne s'est jamais connecté."""
        with transaction(self._fabrique) as s:
            connexion = s.get(ConnexionGoogle, 1)
            return dechiffrer(connexion.jeton_chiffre, self._secret) if connexion else None

    # Codes et jetons

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        with transaction(self._fabrique) as s:
            ligne = s.get(CodeAutorisation, empreinte(authorization_code))
            if ligne is None:
                return None
            code = AuthorizationCode.model_validate_json(ligne.donnees).model_copy(
                update={"code": authorization_code}
            )
        if code.client_id != client.client_id or code.expires_at < self._horloge():
            return None
        return code

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        with transaction(self._fabrique) as s:
            ligne = s.get(CodeAutorisation, empreinte(authorization_code.code))
            if ligne is None:
                raise TokenError("invalid_grant", "Code déjà utilisé ou inconnu.")
            s.delete(ligne)  # un code ne sert qu'une fois
            return self._emettre(
                s, client.client_id, authorization_code.scopes, authorization_code.resource, authorization_code.subject
            )

    async def load_refresh_token(self, client: OAuthClientInformationFull, refresh_token: str) -> RefreshToken | None:
        jeton = self._charger(refresh_token, ACTUALISATION)
        if jeton is None or jeton.client_id != client.client_id:
            return None
        return RefreshToken(
            token=refresh_token,
            client_id=jeton.client_id,
            scopes=jeton.portees.split(),
            expires_at=jeton.expire_le,
            resource=jeton.ressource,
            subject=jeton.sujet,
        )

    async def exchange_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        with transaction(self._fabrique) as s:
            ancien = s.get(Jeton, empreinte(refresh_token.token))
            if ancien is None:
                raise TokenError("invalid_grant", "Jeton d'actualisation inconnu.")
            self._supprimer_paire(s, ancien)  # rotation : l'ancienne paire ne sert plus
            return self._emettre(
                s, client.client_id, scopes or refresh_token.scopes, refresh_token.resource, refresh_token.subject
            )

    async def load_access_token(self, token: str) -> AccessToken | None:
        jeton = self._charger(token, ACCES)
        if jeton is None:
            return None
        return AccessToken(
            token=token,
            client_id=jeton.client_id,
            scopes=jeton.portees.split(),
            expires_at=jeton.expire_le,
            resource=jeton.ressource,
            subject=jeton.sujet,
        )

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        with transaction(self._fabrique) as s:
            jeton = s.get(Jeton, empreinte(token.token))
            if jeton is not None:
                self._supprimer_paire(s, jeton)

    # Outils internes

    def _charger(self, valeur: str, type_jeton: str) -> Jeton | None:
        with transaction(self._fabrique) as s:
            jeton = s.get(Jeton, empreinte(valeur))
            if jeton is None or jeton.type != type_jeton:
                return None
            if jeton.expire_le is not None and jeton.expire_le < self._horloge():
                return None
            s.expunge(jeton)
            return jeton

    def _emettre(
        self, s: Session, client_id: str, portees: list[str], ressource: str | None, sujet: str | None
    ) -> OAuthToken:
        maintenant = int(self._horloge())
        acces, actualisation = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        commun = {"client_id": client_id, "portees": " ".join(portees), "ressource": ressource, "sujet": sujet}
        s.add(
            Jeton(
                empreinte=empreinte(acces),
                type=ACCES,
                expire_le=maintenant + DUREE_ACCES,
                jumeau=empreinte(actualisation),
                **commun,
            )
        )
        s.add(
            Jeton(
                empreinte=empreinte(actualisation),
                type=ACTUALISATION,
                expire_le=maintenant + DUREE_ACTUALISATION,
                jumeau=empreinte(acces),
                **commun,
            )
        )
        return OAuthToken(
            access_token=acces, expires_in=DUREE_ACCES, scope=" ".join(portees), refresh_token=actualisation
        )

    @staticmethod
    def _supprimer_paire(s: Session, jeton: Jeton) -> None:
        if jeton.jumeau:
            s.execute(delete(Jeton).where(Jeton.empreinte == jeton.jumeau))
        s.delete(jeton)

