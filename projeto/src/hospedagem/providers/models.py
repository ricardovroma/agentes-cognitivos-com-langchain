"""Modelos de domínio, independentes do channel manager e do canal (Airbnb, Booking...)."""

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel


class Channel(StrEnum):
    AIRBNB = "airbnb"
    BOOKING = "booking"
    VRBO = "vrbo"
    DIRECT = "direct"
    OTHER = "other"


class ReservationStatus(StrEnum):
    PENDING = "pending"  # aguardando aceite/pagamento
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    DECLINED = "declined"  # recusada ou expirada


class Property(BaseModel):
    id: str
    title: str
    channels: list[Channel] = []
    timezone: str | None = None


class Reservation(BaseModel):
    code: str
    property_id: str
    channel: Channel
    status: ReservationStatus
    check_in: date
    check_out: date
    guests: int
    guest_name: str | None = None
    guest_email: str | None = None
    guest_phone: str | None = None
    conversation_id: str | None = None
    booked_at: datetime | None = None


class CalendarDay(BaseModel):
    day: date
    available: bool
    note: str | None = None


class Message(BaseModel):
    id: str
    sender: str  # "host" | "guest"
    content: str
    sent_at: datetime


class Conversation(BaseModel):
    id: str
    channel: Channel
    guest_name: str | None = None
    last_message_at: datetime | None = None
    check_in: date | None = None
    check_out: date | None = None
    messages: list[Message] = []
