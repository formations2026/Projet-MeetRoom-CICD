"""Accès à la base : SQLite en local et en CI, PostgreSQL dans Docker."""

import logging
import time
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.config import database_url, seed_enabled

log = logging.getLogger("meetroom")


class Base(DeclarativeBase):
    pass


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    organizer: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(120))
    start_at: Mapped[datetime] = mapped_column(DateTime)
    end_at: Mapped[datetime] = mapped_column(DateTime)


_url = database_url()
_connect_args = {"check_same_thread": False} if _url.startswith("sqlite") else {}
engine = create_engine(_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

SEED_ROOMS = [("Salle Montréal", 12), ("Salle Québec", 6), ("Salle Gaspé", 4)]


def init_db(attempts: int = 30, delay: float = 2.0) -> None:
    """Crée les tables. Réessaie tant que la base n'est pas joignable :
    dans Docker, l'API peut démarrer avant PostgreSQL."""
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(engine)
            break
        except Exception as exc:  # base pas encore prête, ou création concurrente
            log.warning("Base indisponible (tentative %s/%s) : %s", attempt, attempts, exc)
            if attempt == attempts:
                raise
            time.sleep(delay)
    if seed_enabled():
        _seed()


def _seed() -> None:
    with SessionLocal() as session:
        if session.scalar(select(Room.id).limit(1)) is not None:
            return
        session.add_all(Room(name=n, capacity=c) for n, c in SEED_ROOMS)
        try:
            session.commit()
        except Exception:  # un autre réplica a inséré les salles en même temps
            session.rollback()


def get_session():
    with SessionLocal() as session:
        yield session
