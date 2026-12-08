"""MeetRoom : API de réservation de salles de réunion."""

import socket
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, Response, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import app_version, fail_health
from app.db import Booking, Room, get_session, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="MeetRoom", version=app_version(), lifespan=lifespan)


# ------------------------------------------------------------------ schémas
class RoomIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    capacity: int = Field(gt=0, le=500)


class RoomOut(RoomIn):
    id: int


class BookingIn(BaseModel):
    room_id: int
    organizer: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=120)
    start_at: datetime
    end_at: datetime

    @model_validator(mode="after")
    def check_range(self):
        if self.end_at <= self.start_at:
            raise ValueError("end_at doit être postérieur à start_at")
        return self


class BookingOut(BookingIn):
    id: int


# ------------------------------------------------------------------ exploitation
@app.get("/health")
def health(response: Response, session: Session = Depends(get_session)):
    if fail_health():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "ko", "reason": "FAIL_HEALTH=1"}
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/version")
def version():
    # hostname = identifiant du conteneur : utile pour voir la répartition entre réplicas
    return {"version": app_version(), "hostname": socket.gethostname()}


# ------------------------------------------------------------------ salles
@app.get("/rooms", response_model=list[RoomOut])
def list_rooms(session: Session = Depends(get_session)):
    return session.scalars(select(Room).order_by(Room.id)).all()


@app.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(payload: RoomIn, session: Session = Depends(get_session)):
    room = Room(**payload.model_dump())
    session.add(room)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Une salle porte déjà ce nom") from None
    return room


# ------------------------------------------------------------------ réservations
@app.get("/bookings", response_model=list[BookingOut])
def list_bookings(room_id: int | None = None, session: Session = Depends(get_session)):
    query = select(Booking).order_by(Booking.start_at)
    if room_id is not None:
        query = query.where(Booking.room_id == room_id)
    return session.scalars(query).all()


@app.post("/bookings", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(payload: BookingIn, session: Session = Depends(get_session)):
    if session.get(Room, payload.room_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Salle inconnue")
    overlap = session.scalar(
        select(Booking.id).where(
            Booking.room_id == payload.room_id,
            Booking.start_at < payload.end_at,
            Booking.end_at > payload.start_at,
        )
    )
    if overlap is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Créneau déjà réservé pour cette salle")
    booking = Booking(**payload.model_dump())
    session.add(booking)
    session.commit()
    return booking


@app.delete("/bookings/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_booking(booking_id: int, session: Session = Depends(get_session)):
    booking = session.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Réservation inconnue")
    session.delete(booking)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/bookings/export.ics")
def export_ical(session: Session = Depends(get_session)):
    fmt = "%Y%m%dT%H%M%S"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MeetRoom//FR"]
    for b in session.scalars(select(Booking).order_by(Booking.start_at)):
        lines += [
            "BEGIN:VEVENT",
            f"UID:booking-{b.id}@meetroom",
            f"DTSTART:{b.start_at.strftime(fmt)}",
            f"DTEND:{b.end_at.strftime(fmt)}",
            f"SUMMARY:{b.title}",
            f"ORGANIZER;CN={b.organizer}:mailto:noreply@meetroom.local",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines) + "\r\n", media_type="text/calendar")
