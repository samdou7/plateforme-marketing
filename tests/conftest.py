from collections.abc import Iterator

import pytest
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine

from plateforme.db import creer_tables, fabrique_sessions


@pytest.fixture
def fabrique() -> sessionmaker[Session]:
    # Base SQLite en mémoire, partagée entre les sessions d'un même test.
    moteur = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    creer_tables(moteur)
    return fabrique_sessions(moteur)


@pytest.fixture
def session(fabrique: sessionmaker[Session]) -> Iterator[Session]:
    with fabrique() as s, s.begin():
        yield s


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
