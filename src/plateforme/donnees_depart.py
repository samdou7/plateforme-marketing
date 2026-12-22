"""Crée les deux premiers clients de test : Fierpapa et Freelance.

Les sites sont reliés à leur propriété GA4 et à leur propriété Search Console
(type Domaine). Relancer le script ne crée pas de doublons.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from plateforme.config import reglages
from plateforme.db import creer_moteur, creer_tables, fabrique_sessions, transaction
from plateforme.socle import services
from plateforme.socle.modeles import Client, Module, PlateformeSite, TypeProprieteSearchConsole

CLIENTS_DEPART = [
    {
        "nom": "Fierpapa",
        "modules": {Module.SEO},
        "notes": "Projet personnel de Sam. Pas de compte Google Ads.",
        "site": "fierpapa.ca",
        "ga4": "363001133",
    },
    {
        "nom": "Freelance",
        "modules": {Module.SEO, Module.CAMPAGNES},
        "notes": "Site de Sam (pages HTML publiées dans WordPress). Compte Google Ads peu actif dans la dernière année.",
        "site": "samueldoucette.ca",
        "ga4": "295761192",
    },
]


def creer_donnees_depart(session: Session) -> list[str]:
    crees = []
    for donnees in CLIENTS_DEPART:
        if session.scalar(select(Client).where(Client.nom == donnees["nom"])) is None:
            services.creer_client(session, donnees["nom"], donnees["modules"], donnees["notes"])
            services.ajouter_site(session, donnees["nom"], donnees["site"], PlateformeSite.WORDPRESS)
            crees.append(donnees["nom"])
        # Toujours réappliqué : met à jour une base créée avant l'ajout des propriétés Google.
        services.configurer_site_google(
            session, donnees["site"], donnees["ga4"], TypeProprieteSearchConsole.DOMAINE
        )
    return crees


def main() -> None:
    moteur = creer_moteur(reglages().url_base_donnees)
    creer_tables(moteur)
    with transaction(fabrique_sessions(moteur)) as session:
        crees = creer_donnees_depart(session)
    print("Clients créés : " + (", ".join(crees) if crees else "aucun (déjà présents)"))


if __name__ == "__main__":
    main()
