"""Async client for the mock hospital management system, with BookingStore's result shapes."""

from typing import Any
from urllib.parse import quote

import httpx
from loguru import logger

UNAVAILABLE = "the booking system is unavailable"


def _unavailable() -> dict[str, Any]:
    return {"ok": False, "error": UNAVAILABLE}


def _detail(response: httpx.Response) -> str:
    try:
        return str(response.json()["detail"])
    except (ValueError, KeyError, TypeError):
        return f"request refused ({response.status_code})"


class HmsClient:
    """One httpx client for the agent's lifetime; never raises into the pipeline."""

    def __init__(
        self,
        base_url: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_s: float = 5.0,
    ) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, transport=transport, timeout=timeout_s)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def available_slots(self, doctor: str, date: str) -> list[str]:
        try:
            response = await self._http.get("/slots", params={"doctor_id": doctor, "date": date})
            if response.status_code != 200:
                if response.status_code >= 500:
                    logger.warning("HMS slots request returned {}", response.status_code)
                return []
            return [str(slot) for slot in response.json()["slots"]]
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError) as exc:
            logger.warning("HMS slots request failed: {}", type(exc).__name__)
            return []

    async def book_appointment(
        self, doctor: str, date: str, time: str, phone: str
    ) -> dict[str, Any]:
        body = {"doctor_id": doctor, "date": date, "time": time, "patient_phone": phone}
        try:
            response = await self._http.post("/appointments", json=body)
            if response.status_code >= 500:
                return _unavailable()
            if response.status_code >= 400:
                return {"ok": False, "error": _detail(response)}
            return {"ok": True, "id": str(response.json()["id"])}
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError) as exc:
            logger.warning("HMS booking request failed: {}", type(exc).__name__)
            return _unavailable()

    async def cancel_appointment(self, id: str) -> dict[str, Any]:  # noqa: A002
        try:
            response = await self._http.delete(f"/appointments/{quote(str(id), safe='')}")
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError) as exc:
            logger.warning("HMS cancel request failed: {}", type(exc).__name__)
            return _unavailable()
        if response.status_code >= 500:
            return _unavailable()
        if response.status_code == 404:
            return {"ok": False, "error": "no booking with that id"}
        if response.status_code >= 400:
            return {"ok": False, "error": _detail(response)}
        return {"ok": True}
