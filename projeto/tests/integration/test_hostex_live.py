"""Smoke test contra a API REAL do Hostex. Somente leitura — não envia mensagens.

Rodar:  uv run pytest -m integration -s
Requer: hostex.access_token em projeto/.secrets.toml
        ou HOSPEDAGEM_HOSTEX__ACCESS_TOKEN no ambiente
"""

from datetime import date, timedelta

import pytest

from hospedagem.config import settings
from hospedagem.providers.hostex import HostexProvider

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not settings.get("hostex.access_token"),
        reason="hostex.access_token não configurado (.secrets.toml ou HOSPEDAGEM_HOSTEX__ACCESS_TOKEN)",
    ),
]


@pytest.fixture(scope="module")
def provider():
    p = HostexProvider.from_settings(settings)
    yield p
    p._client.close()


@pytest.fixture(scope="module")
def property_id(provider):
    if pid := settings.get("hostex.property_id"):
        return str(pid)
    props = provider.list_properties()
    assert props, "Nenhum imóvel na conta Hostex — conecte o anúncio do Airbnb primeiro"
    return props[0].id


def test_lista_imoveis(provider):
    props = provider.list_properties()
    assert props
    print("\nImóveis:", [(p.id, p.title, [c.value for c in p.channels]) for p in props])


def test_calendario_proximos_30_dias(provider, property_id):
    start = date.today()
    days = provider.get_calendar(property_id, start, start + timedelta(days=30))
    assert days, "Calendário vazio"
    print(f"\nDias livres: {sum(d.available for d in days)}/{len(days)}")


def test_reservas(provider, property_id):
    res = provider.list_reservations(property_id=property_id, check_in_from=date.today() - timedelta(days=90))
    print("\nReservas:", [(r.code, r.channel.value, r.status.value, str(r.check_in)) for r in res])


def test_conversas_e_mensagens(provider):
    convs = provider.list_conversations(limit=5)
    print("\nConversas:", [(c.id, c.channel.value, c.guest_name) for c in convs])
    if not convs:
        pytest.skip("Conta sem conversas")
    detail = provider.get_conversation(convs[0].id)
    assert detail.id == convs[0].id
    print(f"Mensagens na conversa {detail.id}: {len(detail.messages)}")
