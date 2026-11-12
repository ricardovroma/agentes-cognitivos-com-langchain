"""Providers: adaptadores para channel managers que dão acesso ao Airbnb/Booking.com."""

from hospedagem.providers.base import BookingProvider, ProviderError
from hospedagem.providers.models import (
    CalendarDay,
    Channel,
    Conversation,
    Message,
    Property,
    Reservation,
    ReservationStatus,
)

__all__ = [
    "BookingProvider",
    "ProviderError",
    "CalendarDay",
    "Channel",
    "Conversation",
    "Message",
    "Property",
    "Reservation",
    "ReservationStatus",
]
