"""Crée les deux premiers clients de test : Fierpapa et Freelance.

Les ID GA4 et Search Console restent vides : on les ajoutera une fois
l'accès Google Cloud configuré. Relancer le script ne crée pas de doublons.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from plateforme.config import reglages
from plateforme.db import creer_moteur, creer_tables, fabrique_sessions, transaction
from plateforme.socle import services
from plateforme.socle.modeles import Client, Module, PlateformeSite

CLIENTS_DEPART = [
    {
        "nom": "Fierpapa",
        "modules": {Module.SEO},
        "notes": "Projet personnel de Sam. Pas de compte Google Ads.",
        "site": "fierpapa.ca",
    },
    {
        "nom": "Freelance",
        "modules": {Module.SEO, Module.CAMPAGNES},
        "notes": "Site de Sam (pages HTML publiées dans WordPress). Compte Google Ads peu actif dans la dernière année.",
        "site": "samueldoucette.ca",
    },
]


def creer_donnees_depart(session: Session) -> list[str]:
    crees = []
    for donnees in CLIENTS_DEPART:
        if session.scalar(select(Client).where(Client.nom == donnees["nom"])) is not None:
            continue
        services.creer_client(session, donnees["nom"], donnees["modules"], donnees["notes"])
        services.ajouter_site(session, donnees["nom"], donnees["site"], PlateformeSite.WORDPRESS)
        crees.append(donnees["nom"])
    return crees


def main() -> None:
    moteur = creer_moteur(reglages().url_base_donnees)
    creer_tables(moteur)
    with transaction(fabrique_sessions(moteur)) as session:
        crees = creer_donnees_depart(session)
    print("Clients créés : " + (", ".join(crees) if crees else "aucun (déjà présents)"))


if __name__ == "__main__":
    main()
