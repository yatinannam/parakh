"""The adapter for Parakh's mock HMS (`parakh hms serve`), over HTTP."""

from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

from parakh.adapters.base import AdapterError
from parakh.transport.ws import redact_url, redact_urls


def _one_line(text: str) -> str:
    return " ".join(text.split())


class MockHmsAdapter:
    """Reset and read the mock HMS at base_url. Every failure raises AdapterError.

    transport is for tests (an httpx.ASGITransport or MockTransport); each request opens
    and closes its own client, so nothing stays open between runs.
    """

    def __init__(
        self,
        base_url: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_s: float = 5.0,
    ) -> None:
        try:
            parts = urlsplit(base_url)
            ok = parts.scheme in ("http", "https") and bool(parts.hostname)
        except ValueError:
            ok = False
        if not ok:
            raise ValueError(f"HMS URL must be http:// or https://, got {redact_url(base_url)!r}")
        self._base = base_url.rstrip("/")
        self._shown = redact_url(self._base)
        self._transport = transport
        self._timeout = httpx.Timeout(timeout_s)

    async def check(self) -> None:
        await self._request("GET", "/state")

    async def reset(self, seed: dict[str, Any], clock: datetime) -> None:
        await self._request("POST", "/reset", {"seed": seed, "clock": clock.isoformat()})

    async def fetch_state(self) -> dict[str, Any]:
        response = await self._request("GET", "/state")
        try:
            state = response.json()
        except ValueError:
            state = None
        if not isinstance(state, dict):
            raise AdapterError(f"GET {self._shown}/state: the reply is not a JSON object")
        return state

    async def _request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> httpx.Response:
        where = f"{method} {self._shown}{path}"
        try:
            async with httpx.AsyncClient(
                base_url=self._base, transport=self._transport, timeout=self._timeout
            ) as client:
                response = await client.request(method, path, json=body)
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            reason = redact_urls(_one_line(str(exc))) or "no detail"
            raise AdapterError(f"{where}: {type(exc).__name__}: {reason}") from exc
        if not response.is_success:
            raise AdapterError(f"{where}: HTTP {response.status_code}{_detail(response)}")
        return response


def _detail(response: httpx.Response) -> str:
    """`: <detail>` from the HMS's JSON error body, or nothing."""
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        return ""
    return f": {_one_line(str(detail))[:200]}" if detail else ""
