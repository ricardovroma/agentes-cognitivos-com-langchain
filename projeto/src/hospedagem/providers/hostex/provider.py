"""Implementação de BookingProvider usando a Hostex Open API v3."""

from datetime import date

from hospedagem.providers.hostex.client import HostexClient
from hospedagem.providers.models import (
    CalendarDay,
    Channel,
    Conversation,
    Message,
    Property,
    Reservation,
    ReservationStatus,
)

_CHANNELS = {
    "airbnb": Channel.AIRBNB,
    "booking.com": Channel.BOOKING,
    "vrbo": Channel.VRBO,
    "hostex_direct": Channel.DIRECT,
    "booking_site": Channel.DIRECT,
}

_STATUS = {
    "wait_accept": ReservationStatus.PENDING,
    "wait_pay": ReservationStatus.PENDING,
    "accepted": ReservationStatus.CONFIRMED,
    "cancelled": ReservationStatus.CANCELLED,
    "denied": ReservationStatus.DECLINED,
    "timeout": ReservationStatus.DECLINED,
}


def _channel(raw: str | None) -> Channel:
    return _CHANNELS.get(raw or "", Channel.OTHER)


class HostexProvider:
    def __init__(self, client: HostexClient):
        self._client = client

    @classmethod
    def from_token(cls, access_token: str, **kwargs) -> "HostexProvider":
        return cls(HostexClient(access_token, **kwargs))

    @classmethod
    def from_settings(cls, settings=None) -> "HostexProvider":
        """Cria o provider a partir do Dynaconf (seção [hostex])."""
        if settings is None:
            from hospedagem.config import settings
        hx = settings.hostex
        return cls.from_token(
            hx.get("access_token", ""),
            base_url=hx.base_url,
            timeout=float(hx.timeout),
        )

    # --- Imóveis ---------------------------------------------------------
    def list_properties(self) -> list[Property]:
        data = self._client.get("/properties", {"offset": 0, "limit": 100})
        return [
            Property(
                id=str(p["id"]),
                title=p.get("title", ""),
                channels=sorted({_channel(c.get("channel_type")) for c in p.get("channels", [])}),
                timezone=p.get("timezone"),
            )
            for p in data.get("properties", [])
        ]

    # --- Reservas --------------------------------------------------------
    def list_reservations(
        self,
        *,
        property_id: str | None = None,
        check_in_from: date | None = None,
        check_in_to: date | None = None,
        limit: int = 20,
    ) -> list[Reservation]:
        data = self._client.get(
            "/reservations",
            {
                "property_id": property_id,
                "start_check_in_date": check_in_from.isoformat() if check_in_from else None,
                "end_check_in_date": check_in_to.isoformat() if check_in_to else None,
                "order_by": "check_in_date",
                "offset": 0,
                "limit": min(limit, 100),
            },
        )
        return [
            Reservation(
                code=r["reservation_code"],
                property_id=str(r["property_id"]),
                channel=_channel(r.get("channel_type")),
                status=_STATUS.get(r.get("status", ""), ReservationStatus.PENDING),
                check_in=r["check_in_date"],
                check_out=r["check_out_date"],
                guests=r.get("number_of_guests") or 0,
                guest_name=r.get("guest_name"),
                guest_email=r.get("guest_email"),
                guest_phone=r.get("guest_phone"),
                conversation_id=r.get("conversation_id"),
                booked_at=r.get("booked_at"),
            )
            for r in data.get("reservations", [])
        ]

    # --- Calendário ------------------------------------------------------
    def get_calendar(self, property_id: str, start: date, end: date) -> list[CalendarDay]:
        data = self._client.get(
            "/availabilities",
            {
                "property_ids": property_id,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
            },
        )
        for prop in data.get("properties") or data.get("listings") or []:
            if str(prop.get("id")) == str(property_id):
                return [
                    CalendarDay(day=a["date"], available=a["available"], note=a.get("remarks") or None)
                    for a in prop.get("availabilities", [])
                ]
        return []

    # --- Conversas -------------------------------------------------------
    def list_conversations(self, *, limit: int = 20) -> list[Conversation]:
        data = self._client.get("/conversations", {"offset": 0, "limit": min(limit, 100)})
        return [
            Conversation(
                id=c["id"],
                channel=_channel(c.get("channel_type")),
                guest_name=(c.get("guest") or {}).get("name"),
                last_message_at=c.get("last_message_at"),
                check_in=c.get("check_in_date"),
                check_out=c.get("check_out_date"),
            )
            for c in data.get("conversations", [])
        ]

    def get_conversation(self, conversation_id: str) -> Conversation:
        c = self._client.get(f"/conversations/{conversation_id}")
        activity = next(iter(c.get("activities") or []), {})
        return Conversation(
            id=c["id"],
            channel=_channel(c.get("channel_type")),
            guest_name=(c.get("guest") or {}).get("name"),
            check_in=activity.get("check_in_date"),
            check_out=activity.get("check_out_date"),
            messages=[
                Message(
                    id=str(m["id"]),
                    sender=m.get("sender_role", "guest"),
                    content=m.get("content") or "",
                    sent_at=m["created_at"],
                )
                for m in c.get("messages", [])
            ],
        )

    def send_message(self, conversation_id: str, text: str) -> None:
        if not text.strip():
            raise ValueError("mensagem vazia")
        self._client.post(f"/conversations/{conversation_id}", {"message": text})
