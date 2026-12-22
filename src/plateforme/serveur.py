"""Serveur MCP de la plateforme : les outils que Claude et ChatGPT peuvent appeler.

Les outils sont de fines enveloppes autour de plateforme.socle.services.

Important : ce serveur n'a pas encore de connexion (OAuth). Il écoute seulement
sur 127.0.0.1 par défaut et ne doit pas être mis en ligne avant l'ajout de la
connexion Google de Sam.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal, TypeVar

from google.api_core.exceptions import GoogleAPICallError
from googleapiclient.errors import HttpError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from sqlalchemy.orm import Session, sessionmaker

from plateforme.config import reglages
from plateforme.connecteurs import services as connecteurs
from plateforme.connecteurs.identifiants import FournisseursGoogle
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


def creer_serveur(fabrique: sessionmaker[Session], google: FournisseursGoogle | None = None) -> MCPServer:
    google = google or FournisseursGoogle(reglages())
    serveur = MCPServer(name="plateforme-marketing", title="Plateforme marketing de Sam", instructions=INSTRUCTIONS)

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
    serveur = creer_serveur(fabrique_sessions(moteur))
    serveur.run("streamable-http", host=config.hote, port=config.port)


if __name__ == "__main__":
    main()
