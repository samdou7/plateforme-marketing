"""Connexion à la base de données."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def normaliser_url(url: str) -> str:
    """Neon donne une adresse « postgresql://… » ; SQLAlchemy veut le pilote psycopg 3."""
    for prefixe in ("postgresql://", "postgres://"):
        if url.startswith(prefixe):
            return "postgresql+psycopg://" + url.removeprefix(prefixe)
    return url


def creer_moteur(url: str) -> Engine:
    return create_engine(normaliser_url(url), pool_pre_ping=True)


def creer_tables(moteur: Engine) -> None:
    # Importé ici pour que toutes les tables soient déclarées avant la création.
    from plateforme.acces import modeles as _acces  # noqa: F401
    from plateforme.socle import modeles as _socle  # noqa: F401

    Base.metadata.create_all(moteur)


def fabrique_sessions(moteur: Engine) -> sessionmaker[Session]:
    return sessionmaker(moteur, expire_on_commit=False)


@contextmanager
def transaction(fabrique: sessionmaker[Session]) -> Iterator[Session]:
    """Ouvre une session, valide si tout va bien, annule en cas d'erreur."""
    with fabrique() as session, session.begin():
        yield session
