"""Cliente HTTP fino para a Hostex Open API v3 (https://docs.hostex.io)."""

from typing import Any

import httpx

from hospedagem.providers.base import ProviderError

DEFAULT_BASE_URL = "https://api.hostex.io/v3"


class HostexClient:
    def __init__(
        self,
        access_token: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ):
        if not access_token:
            raise ValueError("access_token do Hostex é obrigatório")
        self._http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            headers={
                "Hostex-Access-Token": access_token,
                "Accept": "application/json",
            },
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "HostexClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        clean = {k: v for k, v in (params or {}).items() if v is not None}
        return self._request("GET", path, params=clean)

    def post(self, path: str, json: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", path, json=json)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            resp = self._http.request(method, path, **kwargs)
        except httpx.HTTPError as e:
            raise ProviderError(f"Falha de rede ao chamar Hostex: {e}") from e

        try:
            body = resp.json()
        except ValueError:
            body = {}

        # A Hostex responde {request_id, error_code, error_msg, data}; 200 = sucesso.
        error_code = body.get("error_code")
        if resp.is_error or (error_code is not None and error_code != 200):
            msg = body.get("error_msg") or body.get("message") or resp.text
            raise ProviderError(
                f"Hostex {method} {path} falhou: {msg}",
                status_code=resp.status_code,
                code=error_code,
            )
        return body.get("data") or {}
