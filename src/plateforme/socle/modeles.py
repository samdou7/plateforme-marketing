"""Tables du socle commun.

Voir le document d'architecture : client, site, compte publicitaire, projet, rapport, tâche.
"""

from datetime import date, datetime, timezone
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from plateforme.db import Base


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


def _enum(classe: type[StrEnum]) -> Enum:
    # Stocke la valeur lisible (« gain_rapide ») plutôt que le nom Python.
    return Enum(classe, values_callable=lambda e: [m.value for m in e], native_enum=False, length=30)


class StatutClient(StrEnum):
    ACTIF = "actif"
    ARCHIVE = "archive"


class Module(StrEnum):
    CAMPAGNES = "campagnes"
    SEO = "seo"


class PlateformeSite(StrEnum):
    WORDPRESS = "wordpress"
    SHOPIFY = "shopify"
    AUTRE = "autre"


class TypeProprieteSearchConsole(StrEnum):
    DOMAINE = "domaine"
    PREFIXE_URL = "prefixe_url"


class PlateformePub(StrEnum):
    GOOGLE_ADS = "google_ads"
    META = "meta"


class TypeProjet(StrEnum):
    CAMPAGNE = "campagne"
    SEO = "seo"
    MIXTE = "mixte"


class StatutRapport(StrEnum):
    BROUILLON = "brouillon"
    ENVOYE = "envoye"


class Priorite(StrEnum):
    """Les quatre priorités de l'audit SEO, communes à toutes les tâches."""

    URGENT = "urgent"
    GAIN_RAPIDE = "gain_rapide"
    CHANTIER = "chantier"
    FINITION = "finition"


class StatutTache(StrEnum):
    A_FAIRE = "a_faire"
    EN_COURS = "en_cours"
    FAITE = "faite"


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(200), unique=True)
    statut: Mapped[StatutClient] = mapped_column(_enum(StatutClient), default=StatutClient.ACTIF)
    # Modules activés, séparés par des virgules (ex. « campagnes,seo »).
    modules_actifs: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)

    sites: Mapped[list["Site"]] = relationship(back_populates="client", cascade="all, delete-orphan")
    comptes_pub: Mapped[list["ComptePub"]] = relationship(back_populates="client", cascade="all, delete-orphan")
    projets: Mapped[list["Projet"]] = relationship(back_populates="client", cascade="all, delete-orphan")

    @property
    def modules(self) -> set[Module]:
        return {Module(m) for m in self.modules_actifs.split(",") if m}

    @modules.setter
    def modules(self, valeurs: set[Module]) -> None:
        self.modules_actifs = ",".join(sorted(m.value for m in valeurs))


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    domaine: Mapped[str] = mapped_column(String(255), unique=True)
    plateforme: Mapped[PlateformeSite] = mapped_column(_enum(PlateformeSite), default=PlateformeSite.AUTRE)
    # Ex. « 123456789 ». Vide tant que l'accès GA4 n'est pas configuré.
    id_propriete_ga4: Mapped[str] = mapped_column(String(30), default="")
    # Ex. « sc-domain:fierpapa.ca » ou « https://fierpapa.ca/ ».
    propriete_search_console: Mapped[str] = mapped_column(String(255), default="")
    type_search_console: Mapped[TypeProprieteSearchConsole | None] = mapped_column(
        _enum(TypeProprieteSearchConsole), nullable=True, default=None
    )

    client: Mapped[Client] = relationship(back_populates="sites")


class ComptePub(Base):
    __tablename__ = "comptes_pub"
    __table_args__ = (UniqueConstraint("plateforme", "id_compte"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    plateforme: Mapped[PlateformePub] = mapped_column(_enum(PlateformePub))
    id_compte: Mapped[str] = mapped_column(String(50))
    nom: Mapped[str] = mapped_column(String(200), default="")

    client: Mapped[Client] = relationship(back_populates="comptes_pub")


class Projet(Base):
    __tablename__ = "projets"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[TypeProjet] = mapped_column(_enum(TypeProjet))
    objectif: Mapped[str] = mapped_column(Text, default="")
    kpi_cibles: Mapped[str] = mapped_column(Text, default="")
    debut: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    fin: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)

    client: Mapped[Client] = relationship(back_populates="projets")
    rapports: Mapped[list["Rapport"]] = relationship(back_populates="projet", cascade="all, delete-orphan")
    taches: Mapped[list["Tache"]] = relationship(back_populates="projet", cascade="all, delete-orphan")


class Rapport(Base):
    __tablename__ = "rapports"

    id: Mapped[int] = mapped_column(primary_key=True)
    projet_id: Mapped[int] = mapped_column(ForeignKey("projets.id"))
    titre: Mapped[str] = mapped_column(String(300))
    module: Mapped[Module] = mapped_column(_enum(Module))
    periode_debut: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    periode_fin: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    lien: Mapped[str] = mapped_column(String(500), default="")
    statut: Mapped[StatutRapport] = mapped_column(_enum(StatutRapport), default=StatutRapport.BROUILLON)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)

    projet: Mapped[Projet] = relationship(back_populates="rapports")
    taches: Mapped[list["Tache"]] = relationship(back_populates="rapport")


class Tache(Base):
    __tablename__ = "taches"

    id: Mapped[int] = mapped_column(primary_key=True)
    projet_id: Mapped[int] = mapped_column(ForeignKey("projets.id"))
    rapport_id: Mapped[int | None] = mapped_column(ForeignKey("rapports.id"), nullable=True, default=None)
    titre: Mapped[str] = mapped_column(String(300))
    details: Mapped[str] = mapped_column(Text, default="")
    priorite: Mapped[Priorite] = mapped_column(_enum(Priorite))
    statut: Mapped[StatutTache] = mapped_column(_enum(StatutTache), default=StatutTache.A_FAIRE)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)

    projet: Mapped[Projet] = relationship(back_populates="taches")
    rapport: Mapped[Rapport | None] = relationship(back_populates="taches")
