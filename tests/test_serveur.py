import pytest
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.orm import Session, sessionmaker

from plateforme.config import Reglages
from plateforme.connecteurs.identifiants import FournisseursGoogle
from plateforme.serveur import creer_serveur

pytestmark = pytest.mark.anyio


async def test_outils_exposes(fabrique: sessionmaker[Session]) -> None:
    serveur = creer_serveur(fabrique)
    noms = {outil.name for outil in await serveur.list_tools()}
    assert noms == {
        "lister_clients",
        "fiche_client",
        "creer_client",
        "ajouter_site",
        "creer_projet",
        "ajouter_tache",
        "lister_taches",
        "changer_statut_tache",
        "configurer_site_google",
        "trafic_site",
        "recherche_organique",
    }


async def test_parcours_complet(fabrique: sessionmaker[Session]) -> None:
    serveur = creer_serveur(fabrique)
    await serveur.call_tool("creer_client", {"nom": "Fierpapa", "modules": ["seo"]})
    await serveur.call_tool("ajouter_site", {"nom_client": "Fierpapa", "domaine": "fierpapa.ca", "plateforme": "wordpress"})
    await serveur.call_tool("creer_projet", {"nom_client": "Fierpapa", "nom": "Audit SEO", "type_projet": "seo"})
    await serveur.call_tool("ajouter_tache", {"projet_id": 1, "titre": "Corriger les 404", "priorite": "urgent"})

    resultat = await serveur.call_tool("fiche_client", {"nom_client": "Fierpapa"})

    assert not resultat.is_error
    fiche = resultat.structured_content
    assert fiche["sites"][0]["domaine"] == "fierpapa.ca"
    assert fiche["projets"][0]["taches_ouvertes"] == 1


async def test_erreur_lisible_pour_un_client_inconnu(fabrique: sessionmaker[Session]) -> None:
    serveur = creer_serveur(fabrique)
    with pytest.raises(ToolError, match="Aucun client nommé « Inconnu »"):
        await serveur.call_tool("fiche_client", {"nom_client": "Inconnu"})


async def test_message_clair_sans_connexion_google(fabrique: sessionmaker[Session]) -> None:
    serveur = creer_serveur(fabrique, FournisseursGoogle(Reglages()))
    await serveur.call_tool("creer_client", {"nom": "Fierpapa"})
    await serveur.call_tool("ajouter_site", {"nom_client": "Fierpapa", "domaine": "fierpapa.ca"})
    await serveur.call_tool("configurer_site_google", {"domaine": "fierpapa.ca", "id_propriete_ga4": "363001133"})

    with pytest.raises(ToolError, match="connexion Google n'est pas encore configurée"):
        await serveur.call_tool("trafic_site", {"domaine": "fierpapa.ca"})
