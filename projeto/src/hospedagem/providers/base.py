"""Contrato que todo provider (Hostex, Hospitable, Beds24, Mock...) deve cumprir."""

from datetime import date
from typing import Protocol, runtime_checkable

from hospedagem.providers.models import (
    CalendarDay,
    Conversation,
    Property,
    Reservation,
)


class ProviderError(Exception):
    """Erro vindo do channel manager (HTTP, autenticação, limite de requisições...)."""

    def __init__(self, message: str, *, status_code: int | None = None, code: int | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


@runtime_checkable
class BookingProvider(Protocol):
    def list_properties(self) -> list[Property]: ...

    def list_reservations(
        self,
        *,
        property_id: str | None = None,
        check_in_from: date | None = None,
        check_in_to: date | None = None,
        limit: int = 20,
    ) -> list[Reservation]: ...

    def get_calendar(self, property_id: str, start: date, end: date) -> list[CalendarDay]: ...

    def list_conversations(self, *, limit: int = 20) -> list[Conversation]: ...

    def get_conversation(self, conversation_id: str) -> Conversation: ...

    def send_message(self, conversation_id: str, text: str) -> None: ...
