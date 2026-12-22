"""Tables de la connexion : clients OAuth (Claude, ChatGPT), demandes en cours, codes et jetons.

Les codes et jetons ne sont jamais stockés en clair : seule leur empreinte SHA-256 est gardée.
Le jeton Google de Sam est chiffré.
"""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from plateforme.db import Base


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


class ClientOAuth(Base):
    """Application inscrite auprès du serveur (ex. le connecteur Claude ou ChatGPT)."""

    __tablename__ = "acces_clients"

    client_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    infos: Mapped[str] = mapped_column(Text)  # OAuthClientInformationFull en JSON


class DemandeAutorisation(Base):
    """Demande de connexion en attente du retour de Google."""

    __tablename__ = "acces_demandes"

    etat_google: Mapped[str] = mapped_column(String(100), primary_key=True)
    client_id: Mapped[str] = mapped_column(String(100))
    parametres: Mapped[str] = mapped_column(Text)  # AuthorizationParams en JSON
    expire_le: Mapped[float] = mapped_column(Float)


class CodeAutorisation(Base):
    __tablename__ = "acces_codes"

    empreinte: Mapped[str] = mapped_column(String(64), primary_key=True)
    donnees: Mapped[str] = mapped_column(Text)  # AuthorizationCode en JSON, sans le code


class Jeton(Base):
    __tablename__ = "acces_jetons"

    empreinte: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(20))  # « acces » ou « actualisation »
    client_id: Mapped[str] = mapped_column(String(100))
    portees: Mapped[str] = mapped_column(String(500), default="")
    expire_le: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ressource: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sujet: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Empreinte du jeton jumeau (accès <-> actualisation), pour tout révoquer d'un coup.
    jumeau: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ConnexionGoogle(Base):
    """Le jeton d'actualisation Google de Sam (une seule ligne)."""

    __tablename__ = "acces_connexion_google"

    id: Mapped[int] = mapped_column(primary_key=True)
    courriel: Mapped[str] = mapped_column(String(255))
    jeton_chiffre: Mapped[str] = mapped_column(Text)
    mis_a_jour_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)
