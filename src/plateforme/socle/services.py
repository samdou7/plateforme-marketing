"""Opérations du socle, indépendantes du serveur MCP.

Chaque fonction reçoit une session ouverte et rend des dictionnaires simples,
prêts à être renvoyés à Claude ou ChatGPT.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from plateforme.socle.modeles import (
    Client,
    Module,
    PlateformeSite,
    Priorite,
    Projet,
    Site,
    StatutClient,
    StatutTache,
    Tache,
    TypeProjet,
    TypeProprieteSearchConsole,
)

ORDRE_PRIORITES = [Priorite.URGENT, Priorite.GAIN_RAPIDE, Priorite.CHANTIER, Priorite.FINITION]


class ErreurPrevue(Exception):
    """Erreur attendue, dont le message clair en français est montré au modèle."""


class Introuvable(ErreurPrevue, LookupError):
    """Un client, site, projet ou une tâche demandé n'existe pas."""


class DejaExistant(ErreurPrevue, ValueError):
    """On tente de créer quelque chose qui existe déjà."""


class DonneeInvalide(ErreurPrevue, ValueError):
    """Une valeur fournie n'a pas le bon format."""


class ConfigurationIncomplete(ErreurPrevue):
    """Une donnée nécessaire (ex. l'ID GA4 d'un site) n'est pas encore enregistrée."""


def _client_par_nom(session: Session, nom: str) -> Client:
    client = session.scalar(select(Client).where(Client.nom.ilike(nom.strip())))
    if client is None:
        noms = ", ".join(session.scalars(select(Client.nom).order_by(Client.nom))) or "aucun"
        raise Introuvable(f"Aucun client nommé « {nom} ». Clients existants : {noms}.")
    return client


def normaliser_domaine(domaine: str) -> str:
    return domaine.strip().lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").rstrip("/")


def site_par_domaine(session: Session, domaine: str) -> Site:
    site = session.scalar(select(Site).where(Site.domaine == normaliser_domaine(domaine)))
    if site is None:
        sites = ", ".join(session.scalars(select(Site.domaine).order_by(Site.domaine))) or "aucun"
        raise Introuvable(f"Aucun site « {domaine} ». Sites enregistrés : {sites}.")
    return site


def _projet(session: Session, projet_id: int) -> Projet:
    projet = session.get(Projet, projet_id)
    if projet is None:
        raise Introuvable(f"Aucun projet avec le numéro {projet_id}.")
    return projet


def _tache_en_dict(tache: Tache) -> dict[str, Any]:
    return {
        "id": tache.id,
        "titre": tache.titre,
        "details": tache.details,
        "priorite": tache.priorite.value,
        "statut": tache.statut.value,
        "projet": tache.projet.nom,
        "client": tache.projet.client.nom,
    }


def creer_client(
    session: Session, nom: str, modules: set[Module] | None = None, notes: str = ""
) -> dict[str, Any]:
    nom = nom.strip()
    if session.scalar(select(Client).where(Client.nom.ilike(nom))) is not None:
        raise DejaExistant(f"Le client « {nom} » existe déjà.")
    client = Client(nom=nom, notes=notes)
    client.modules = modules or set()
    session.add(client)
    session.flush()
    return {"id": client.id, "nom": client.nom, "modules": sorted(m.value for m in client.modules)}


def lister_clients(session: Session, inclure_archives: bool = False) -> list[dict[str, Any]]:
    requete = select(Client).order_by(Client.nom)
    if not inclure_archives:
        requete = requete.where(Client.statut == StatutClient.ACTIF)
    return [
        {
            "nom": c.nom,
            "statut": c.statut.value,
            "modules": sorted(m.value for m in c.modules),
            "sites": [s.domaine for s in c.sites],
        }
        for c in session.scalars(requete)
    ]


def ajouter_site(
    session: Session,
    nom_client: str,
    domaine: str,
    plateforme: PlateformeSite = PlateformeSite.AUTRE,
    id_propriete_ga4: str = "",
    propriete_search_console: str = "",
    type_search_console: TypeProprieteSearchConsole | None = None,
) -> dict[str, Any]:
    client = _client_par_nom(session, nom_client)
    domaine = normaliser_domaine(domaine)
    if session.scalar(select(Site).where(Site.domaine == domaine)) is not None:
        raise DejaExistant(f"Le site {domaine} est déjà enregistré.")
    site = Site(
        client=client,
        domaine=domaine,
        plateforme=plateforme,
        id_propriete_ga4=id_propriete_ga4,
        propriete_search_console=propriete_search_console,
        type_search_console=type_search_console,
    )
    session.add(site)
    session.flush()
    return {"id": site.id, "client": client.nom, "domaine": site.domaine}


def configurer_site_google(
    session: Session,
    domaine: str,
    id_propriete_ga4: str | None = None,
    type_search_console: TypeProprieteSearchConsole | None = None,
) -> dict[str, Any]:
    """Enregistre la propriété GA4 et la propriété Search Console d'un site."""
    site = site_par_domaine(session, domaine)
    if id_propriete_ga4 is not None:
        id_propriete_ga4 = id_propriete_ga4.strip().removeprefix("properties/")
        if not id_propriete_ga4.isdigit():
            raise DonneeInvalide(
                f"L'ID de propriété GA4 doit être un nombre (ex. 363001133), pas « {id_propriete_ga4} »."
            )
        site.id_propriete_ga4 = id_propriete_ga4
    if type_search_console is not None:
        site.type_search_console = type_search_console
        site.propriete_search_console = (
            f"sc-domain:{site.domaine}"
            if type_search_console == TypeProprieteSearchConsole.DOMAINE
            else f"https://{site.domaine}/"
        )
    session.flush()
    return {
        "domaine": site.domaine,
        "id_propriete_ga4": site.id_propriete_ga4,
        "propriete_search_console": site.propriete_search_console,
    }


def fiche_client(session: Session, nom_client: str) -> dict[str, Any]:
    client = _client_par_nom(session, nom_client)
    return {
        "nom": client.nom,
        "statut": client.statut.value,
        "modules": sorted(m.value for m in client.modules),
        "notes": client.notes,
        "sites": [
            {
                "domaine": s.domaine,
                "plateforme": s.plateforme.value,
                "ga4_configure": bool(s.id_propriete_ga4),
                "search_console_configure": bool(s.propriete_search_console),
            }
            for s in client.sites
        ],
        "comptes_pub": [
            {"plateforme": c.plateforme.value, "id_compte": c.id_compte, "nom": c.nom} for c in client.comptes_pub
        ],
        "projets": [
            {
                "id": p.id,
                "nom": p.nom,
                "type": p.type.value,
                "objectif": p.objectif,
                "taches_ouvertes": sum(1 for t in p.taches if t.statut != StatutTache.FAITE),
            }
            for p in sorted(client.projets, key=lambda p: p.cree_le, reverse=True)
        ],
    }


def creer_projet(
    session: Session,
    nom_client: str,
    nom: str,
    type_projet: TypeProjet,
    objectif: str = "",
    kpi_cibles: str = "",
) -> dict[str, Any]:
    client = _client_par_nom(session, nom_client)
    projet = Projet(client=client, nom=nom.strip(), type=type_projet, objectif=objectif, kpi_cibles=kpi_cibles)
    session.add(projet)
    session.flush()
    return {"id": projet.id, "client": client.nom, "nom": projet.nom, "type": projet.type.value}


def ajouter_tache(
    session: Session, projet_id: int, titre: str, priorite: Priorite, details: str = ""
) -> dict[str, Any]:
    projet = _projet(session, projet_id)
    tache = Tache(projet=projet, titre=titre.strip(), priorite=priorite, details=details)
    session.add(tache)
    session.flush()
    return _tache_en_dict(tache)


def lister_taches(
    session: Session, nom_client: str | None = None, inclure_faites: bool = False
) -> list[dict[str, Any]]:
    """Tâches triées par priorité (urgent d'abord), puis de la plus ancienne à la plus récente."""
    requete = select(Tache).join(Projet)
    if nom_client:
        requete = requete.where(Projet.client_id == _client_par_nom(session, nom_client).id)
    if not inclure_faites:
        requete = requete.where(Tache.statut != StatutTache.FAITE)
    taches = sorted(session.scalars(requete), key=lambda t: (ORDRE_PRIORITES.index(t.priorite), t.cree_le, t.id))
    return [_tache_en_dict(t) for t in taches]


def changer_statut_tache(session: Session, tache_id: int, statut: StatutTache) -> dict[str, Any]:
    tache = session.get(Tache, tache_id)
    if tache is None:
        raise Introuvable(f"Aucune tâche avec le numéro {tache_id}.")
    tache.statut = statut
    session.flush()
    return _tache_en_dict(tache)
