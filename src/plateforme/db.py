"""Connexion à la base de données."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def creer_moteur(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def creer_tables(moteur: Engine) -> None:
    # Importé ici pour que toutes les tables soient déclarées avant la création.
    from plateforme.socle import modeles  # noqa: F401

    Base.metadata.create_all(moteur)


def fabrique_sessions(moteur: Engine) -> sessionmaker[Session]:
    return sessionmaker(moteur, expire_on_commit=False)


@contextmanager
def transaction(fabrique: sessionmaker[Session]) -> Iterator[Session]:
    """Ouvre une session, valide si tout va bien, annule en cas d'erreur."""
    with fabrique() as session, session.begin():
        yield session
