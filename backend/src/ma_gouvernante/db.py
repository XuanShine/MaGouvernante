from collections.abc import Generator
from datetime import UTC, datetime
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import DateTime, Engine, TypeDecorator, event
from sqlalchemy import Enum as EnumSql
from sqlalchemy.engine import make_url
from sqlmodel import Session, create_engine

from ma_gouvernante.config import lire_reglages


def maintenant() -> datetime:
    return datetime.now(UTC)


class DateHeureUTC(TypeDecorator):
    """Date et heure toujours en UTC et toujours avec fuseau, y compris sous SQLite qui ne le stocke pas."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Date sans fuseau horaire")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def colonne_enum(classe: type[StrEnum]) -> EnumSql:
    """Texte en base, énumération en Python. Ajouter une valeur ne demande pas de migration."""
    return EnumSql(classe, native_enum=False, length=32, values_callable=lambda c: [m.value for m in c])


def creer_moteur(url: str) -> Engine:
    adresse = make_url(url)
    if adresse.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True)

    if adresse.database and adresse.database != ":memory:":
        Path(adresse.database).parent.mkdir(parents=True, exist_ok=True)
    moteur = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(moteur, "connect")
    def _regler_sqlite(connexion, _enregistrement) -> None:
        curseur = connexion.cursor()
        curseur.execute("PRAGMA foreign_keys=ON")
        curseur.execute("PRAGMA journal_mode=WAL")
        curseur.execute("PRAGMA synchronous=NORMAL")
        curseur.execute("PRAGMA busy_timeout=5000")
        curseur.close()

    return moteur


@lru_cache
def moteur() -> Engine:
    return creer_moteur(lire_reglages().DATABASE_URL)


def nouvelle_session() -> Session:
    return Session(moteur(), expire_on_commit=False)


def _session_de_requete() -> Generator[Session]:
    with nouvelle_session() as session:
        yield session


# scope="function" : la connexion est rendue avant l'envoi de la réponse, pas après.
SessionDb = Annotated[Session, Depends(_session_de_requete, scope="function")]
