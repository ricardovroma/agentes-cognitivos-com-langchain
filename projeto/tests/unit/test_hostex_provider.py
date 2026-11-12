"""Testes do HostexProvider com HTTP simulado (respx) — rodam offline, sem token real."""

import json
from datetime import date

import httpx
import pytest
import respx

from hospedagem.providers import BookingProvider, Channel, ProviderError, ReservationStatus
from hospedagem.providers.hostex import HostexProvider

BASE = "https://api.hostex.io/v3"
TOKEN = "token-de-teste"


@pytest.fixture
def provider():
    p = HostexProvider.from_token(TOKEN)
    yield p
    p._client.close()


@pytest.fixture
def api():
    with respx.mock(base_url=BASE, assert_all_called=True) as mock:
        yield mock


def test_cumpre_contrato_booking_provider(provider):
    assert isinstance(provider, BookingProvider)


def test_envia_token_no_header(provider, api, load_fixture):
    route = api.get("/properties").respond(json=load_fixture("hostex/properties.json"))
    provider.list_properties()
    assert route.calls.last.request.headers["Hostex-Access-Token"] == TOKEN


def test_list_properties_mapeia_canais(provider, api, load_fixture):
    api.get("/properties").respond(json=load_fixture("hostex/properties.json"))
    [prop] = provider.list_properties()
    assert prop.id == "12345"
    assert prop.title == "Apto Praia"
    assert set(prop.channels) == {Channel.AIRBNB, Channel.BOOKING}


def test_list_reservations_airbnb_e_booking(provider, api, load_fixture):
    route = api.get("/reservations").respond(json=load_fixture("hostex/reservations.json"))
    res = provider.list_reservations(property_id="12345", check_in_from=date(2026, 12, 1))

    params = route.calls.last.request.url.params
    assert params["property_id"] == "12345"
    assert params["start_check_in_date"] == "2026-12-01"
    assert "end_check_in_date" not in params  # None não é enviado

    airbnb, booking = res
    assert airbnb.channel is Channel.AIRBNB
    assert airbnb.status is ReservationStatus.CONFIRMED
    assert airbnb.check_in == date(2026, 12, 20)
    assert airbnb.guests == 4
    assert airbnb.conversation_id == "conv-1"
    assert booking.channel is Channel.BOOKING
    assert booking.status is ReservationStatus.PENDING


def test_get_calendar(provider, api, load_fixture):
    route = api.get("/availabilities").respond(json=load_fixture("hostex/availabilities.json"))
    days = provider.get_calendar("12345", date(2026, 12, 19), date(2026, 12, 20))

    params = route.calls.last.request.url.params
    assert params["property_ids"] == "12345"
    assert params["start_date"] == "2026-12-19"
    assert [d.available for d in days] == [True, False]
    assert days[0].note is None
    assert days[1].note == "Reserva Airbnb"


def test_list_conversations(provider, api, load_fixture):
    api.get("/conversations").respond(json=load_fixture("hostex/conversations.json"))
    [conv] = provider.list_conversations()
    assert conv.id == "conv-1"
    assert conv.channel is Channel.AIRBNB
    assert conv.guest_name == "Maria Silva"


def test_get_conversation_com_mensagens(provider, api, load_fixture):
    api.get("/conversations/conv-1").respond(json=load_fixture("hostex/conversation_detail.json"))
    conv = provider.get_conversation("conv-1")
    assert conv.check_in == date(2026, 12, 20)
    assert [m.sender for m in conv.messages] == ["guest", "host"]
    assert conv.messages[0].content == "Olá! Tem estacionamento?"


def test_send_message(provider, api):
    route = api.post("/conversations/conv-1").respond(
        json={"request_id": "r6", "error_code": 200, "error_msg": "Done."}
    )
    provider.send_message("conv-1", "Check-in a partir das 15h.")
    assert json.loads(route.calls.last.request.content) == {"message": "Check-in a partir das 15h."}


def test_send_message_vazia_nao_chama_api(provider):
    with respx.mock(base_url=BASE) as mock:
        with pytest.raises(ValueError):
            provider.send_message("conv-1", "   ")
        assert not mock.calls


def test_token_invalido_gera_provider_error(provider, api):
    api.get("/properties").respond(401, json={"error_code": 401, "error_msg": "Unauthorized"})
    with pytest.raises(ProviderError) as exc:
        provider.list_properties()
    assert exc.value.status_code == 401
    assert "Unauthorized" in str(exc.value)


def test_erro_de_negocio_com_http_200(provider, api):
    """A Hostex pode responder HTTP 200 com error_code != 200 no corpo."""
    api.get("/properties").respond(200, json={"error_code": 400, "error_msg": "Invalid params"})
    with pytest.raises(ProviderError) as exc:
        provider.list_properties()
    assert exc.value.code == 400


def test_falha_de_rede(provider, api):
    api.get("/properties").mock(side_effect=httpx.ConnectError("sem rede"))
    with pytest.raises(ProviderError, match="rede"):
        provider.list_properties()


def test_token_obrigatorio():
    with pytest.raises(ValueError):
        HostexProvider.from_token("")


def test_from_settings_usa_dynaconf(api, load_fixture):
    from dynaconf import Dynaconf

    cfg = Dynaconf(environments=False)
    cfg.set("hostex", {"access_token": "tok-cfg", "base_url": BASE, "timeout": 5})
    route = api.get("/properties").respond(json=load_fixture("hostex/properties.json"))

    p = HostexProvider.from_settings(cfg)
    p.list_properties()
    assert route.calls.last.request.headers["Hostex-Access-Token"] == "tok-cfg"
    p._client.close()
