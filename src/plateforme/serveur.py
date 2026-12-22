"""Serveur MCP de la plateforme : les outils que Claude et ChatGPT peuvent appeler.

Les outils sont de fines enveloppes autour de plateforme.socle.services.

Sans adresse publique configurée, le serveur n'a pas de connexion et n'écoute que
sur 127.0.0.1 (développement). Avec PLATEFORME_URL_PUBLIQUE, la connexion sécurisée
est activée : seul le compte Google autorisé peut l'utiliser.
"""

import html
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal, TypeVar

from google.api_core.exceptions import GoogleAPICallError
from googleapiclient.errors import HttpError
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from plateforme.acces.fournisseur import PORTEE_OUTIL, AccesRefuse, FournisseurAcces
from plateforme.acces.google_oauth import ErreurGoogle, GoogleOAuth

from plateforme.config import reglages
from plateforme.connecteurs import services as connecteurs
from plateforme.connecteurs.identifiants import FournisseursGoogle
from plateforme.donnees_depart import creer_donnees_depart
from plateforme.db import creer_moteur, creer_tables, fabrique_sessions, transaction
from plateforme.socle import services
from plateforme.socle.modeles import (
    Module,
    PlateformeSite,
    Priorite,
    StatutTache,
    TypeProjet,
    TypeProprieteSearchConsole,
)

INSTRUCTIONS = """\
Plateforme marketing personnelle de Sam (consultant web au Québec).
Le socle contient les clients, leurs sites, comptes publicitaires, projets, rapports et tâches.
Les tâches ont quatre priorités : urgent, gain_rapide, chantier, finition.
Réponds en français. Les rapports destinés aux clients sont vouvoyés.
"""

LECTURE = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)
ECRITURE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)

T = TypeVar("T")


def _page(titre: str, message: str, statut: int) -> HTMLResponse:
    contenu = (
        '<!doctype html><html lang="fr"><meta charset="utf-8">'
        f"<title>{html.escape(titre)}</title>"
        '<body style="font-family:system-ui,sans-serif;max-width:32rem;margin:4rem auto;line-height:1.5">'
        f"<h1>{html.escape(titre)}</h1><p>{html.escape(message)}</p></body></html>"
    )
    return HTMLResponse(contenu, status_code=statut)


def reglages_auth(url_publique: str) -> AuthSettings:
    base = url_publique.rstrip("/")
    return AuthSettings(
        issuer_url=base,
        resource_server_url=f"{base}/mcp",
        client_registration_options=ClientRegistrationOptions(
            enabled=True, valid_scopes=[PORTEE_OUTIL], default_scopes=[PORTEE_OUTIL]
        ),
        revocation_options=RevocationOptions(enabled=True),
        required_scopes=[PORTEE_OUTIL],
        # Nos jetons ne servent qu'à ce serveur ; certains clients n'envoient pas de « resource ».
        validate_token_resource=False,
    )


def creer_serveur(
    fabrique: sessionmaker[Session],
    google: FournisseursGoogle | None = None,
    acces: FournisseurAcces | None = None,
    url_publique: str = "",
) -> MCPServer:
    google = google or FournisseursGoogle(reglages())
    serveur = MCPServer(
        name="plateforme-marketing",
        title="Plateforme marketing de Sam",
        instructions=INSTRUCTIONS,
        auth_server_provider=acces,
        auth=reglages_auth(url_publique) if acces else None,
    )

    @serveur.custom_route("/sante", methods=["GET"])
    async def sante(request: Request) -> Response:
        return JSONResponse({"etat": "ok"})

    if acces is not None:

        @serveur.custom_route("/auth/google/callback", methods=["GET"])
        async def retour_google(request: Request) -> Response:
            etat, code = request.query_params.get("state"), request.query_params.get("code")
            if request.query_params.get("error") or not etat or not code:
                return _page("Connexion annulée", "La connexion Google n'a pas été complétée.", 400)
            try:
                return RedirectResponse(await acces.terminer_connexion_google(etat, code), status_code=302)
            except AccesRefuse as erreur:
                return _page("Accès refusé", str(erreur), 403)
            except ErreurGoogle as erreur:
                return _page("Erreur de connexion", str(erreur), 502)

    @contextmanager
    def session() -> Iterator[Session]:
        try:
            with transaction(fabrique) as s:
                yield s
        except services.ErreurPrevue as erreur:
            raise ToolError(str(erreur)) from erreur
        except HttpError as erreur:
            raise ToolError(f"Google a refusé la requête ({erreur.status_code}) : {erreur.reason}") from erreur
        except GoogleAPICallError as erreur:
            raise ToolError(f"Google a refusé la requête : {erreur.message}") from erreur

    def executer(operation: Callable[[Session], T]) -> T:
        with session() as s:
            return operation(s)

    @serveur.tool(annotations=LECTURE)
    def lister_clients(inclure_archives: bool = False) -> list[dict[str, Any]]:
        """Liste les clients, avec leurs modules activés et leurs sites."""
        return executer(lambda s: services.lister_clients(s, inclure_archives))

    @serveur.tool(annotations=LECTURE)
    def fiche_client(nom_client: str) -> dict[str, Any]:
        """Fiche complète d'un client : sites, comptes publicitaires, projets et tâches ouvertes."""
        return executer(lambda s: services.fiche_client(s, nom_client))

    @serveur.tool(annotations=ECRITURE)
    def creer_client(
        nom: str, modules: list[Literal["campagnes", "seo"]] | None = None, notes: str = ""
    ) -> dict[str, Any]:
        """Crée un client. Modules possibles : campagnes, seo."""
        return executer(lambda s: services.creer_client(s, nom, {Module(m) for m in modules or []}, notes))

    @serveur.tool(annotations=ECRITURE)
    def ajouter_site(
        nom_client: str, domaine: str, plateforme: Literal["wordpress", "shopify", "autre"] = "autre"
    ) -> dict[str, Any]:
        """Ajoute un site web (ex. fierpapa.ca) à un client."""
        return executer(lambda s: services.ajouter_site(s, nom_client, domaine, PlateformeSite(plateforme)))

    @serveur.tool(annotations=ECRITURE)
    def creer_projet(
        nom_client: str,
        nom: str,
        type_projet: Literal["campagne", "seo", "mixte"],
        objectif: str = "",
        kpi_cibles: str = "",
    ) -> dict[str, Any]:
        """Crée un projet pour un client (campagne, SEO ou mixte), avec son objectif et ses KPI cibles."""
        return executer(
            lambda s: services.creer_projet(s, nom_client, nom, TypeProjet(type_projet), objectif, kpi_cibles)
        )

    @serveur.tool(annotations=ECRITURE)
    def ajouter_tache(
        projet_id: int,
        titre: str,
        priorite: Literal["urgent", "gain_rapide", "chantier", "finition"],
        details: str = "",
    ) -> dict[str, Any]:
        """Ajoute une tâche à un projet, avec l'une des quatre priorités."""
        return executer(lambda s: services.ajouter_tache(s, projet_id, titre, Priorite(priorite), details))

    @serveur.tool(annotations=LECTURE)
    def lister_taches(nom_client: str | None = None, inclure_faites: bool = False) -> list[dict[str, Any]]:
        """Liste les tâches, urgentes d'abord. Filtre possible par client."""
        return executer(lambda s: services.lister_taches(s, nom_client, inclure_faites))

    @serveur.tool(annotations=ECRITURE)
    def changer_statut_tache(tache_id: int, statut: Literal["a_faire", "en_cours", "faite"]) -> dict[str, Any]:
        """Change le statut d'une tâche : a_faire, en_cours ou faite."""
        return executer(lambda s: services.changer_statut_tache(s, tache_id, StatutTache(statut)))

    @serveur.tool(annotations=ECRITURE)
    def configurer_site_google(
        domaine: str,
        id_propriete_ga4: str | None = None,
        type_search_console: Literal["domaine", "prefixe_url"] | None = None,
    ) -> dict[str, Any]:
        """Enregistre l'ID de propriété GA4 (un nombre) et le type de propriété Search Console d'un site."""
        type_sc = TypeProprieteSearchConsole(type_search_console) if type_search_console else None
        return executer(lambda s: services.configurer_site_google(s, domaine, id_propriete_ga4, type_sc))

    @serveur.tool(annotations=LECTURE)
    def trafic_site(domaine: str, jours: int = 28) -> dict[str, Any]:
        """Trafic GA4 d'un site par canal (sessions, utilisateurs, engagement, conversions, revenus),
        sur les derniers jours complets."""
        return executer(lambda s: connecteurs.trafic_site(s, google.ga4(), domaine, jours))

    @serveur.tool(annotations=LECTURE)
    def recherche_organique(
        domaine: str,
        jours: int = 28,
        par: Literal["requete", "page", "pays", "appareil"] = "requete",
        limite: int = 25,
    ) -> dict[str, Any]:
        """Performance Google Search d'un site (clics, impressions, CTR, position), totaux et meilleures
        lignes par requête, page, pays ou appareil. Les données ont environ 3 jours de retard."""
        return executer(
            lambda s: connecteurs.recherche_organique(s, google.search_console(), domaine, jours, par, limite)
        )

    return serveur


def main() -> None:
    config = reglages()
    moteur = creer_moteur(config.url_base_donnees)
    creer_tables(moteur)
    fabrique = fabrique_sessions(moteur)
    with transaction(fabrique) as session:
        creer_donnees_depart(session)  # sans effet si Fierpapa et Freelance existent déjà
    acces = None
    if config.url_publique:
        secret = config.google_client_secret.get_secret_value()
        acces = FournisseurAcces(
            fabrique,
            GoogleOAuth(
                config.google_client_id, secret, config.url_publique.rstrip("/") + "/auth/google/callback"
            ),
            config.courriel_autorise,
            secret,
        )
    elif config.hote not in ("127.0.0.1", "localhost"):
        raise SystemExit("Refus de démarrer : sans PLATEFORME_URL_PUBLIQUE, l'outil n'a pas de connexion sécurisée.")
    google = FournisseursGoogle(config, acces.jeton_google if acces else lambda: None)
    serveur = creer_serveur(fabrique, google, acces, config.url_publique)
    # Sans état : Cloud Run peut arrêter ou multiplier les instances à tout moment.
    serveur.run("streamable-http", host=config.hote, port=config.port, stateless_http=True, json_response=True)


if __name__ == "__main__":
    main()
