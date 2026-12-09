from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from agents.clinic_agent.hms_client import HmsClient
from agents.clinic_agent.tools import BookingStore
from parakh.hms.app import create_app
from parakh.hms.seed import load_seed

SEED = Path("seeds/clinic_basic.yaml")
CLOCK = datetime.fromisoformat("2026-11-19T10:00:00+05:30")
BASE = "http://hms.test"


def _client() -> HmsClient:
    transport = httpx.ASGITransport(app=create_app(load_seed(SEED), CLOCK))
    return HmsClient(BASE, transport=transport)


def _strip_id(result: Any) -> Any:
    if isinstance(result, dict) and "id" in result:
        return {**result, "id": "<id>"}
    return result


async def test_hms_client_books_and_lists() -> None:
    client = _client()
    slots = await client.available_slots("dr-rao", "2026-11-20")
    assert slots[0] == "09:00"
    assert slots[-1] == "11:30"
    booked = await client.book_appointment("dr-rao", "2026-11-20", "09:30", "9845012345")
    assert booked["ok"] is True
    assert booked["id"].startswith("ap-")
    assert "09:30" not in await client.available_slots("dr-rao", "2026-11-20")
    assert await client.available_slots("dr-x", "2026-11-20") == []


async def test_hms_client_matches_booking_store() -> None:
    client = _client()
    store = BookingStore()
    steps: list[tuple[str, tuple[str, ...]]] = [
        ("available_slots", ("dr-rao", "2026-11-20")),
        ("book_appointment", ("dr-rao", "2026-11-20", "10:00", "98450 12345")),
        ("book_appointment", ("dr-rao", "2026-11-20", "10:00", "9845012345")),
        ("book_appointment", ("dr-rao", "2026-11-20", "10:15", "9845012345")),
        ("book_appointment", ("dr-x", "2026-11-20", "10:00", "9845012345")),
        ("book_appointment", ("dr-rao", "20-11-2026", "10:00", "9845012345")),
        ("book_appointment", ("dr-rao", "2026-11-20", "10:30", "12345")),
        ("available_slots", ("dr-rao", "2026-11-20")),
        ("available_slots", ("dr-iyer", "2026-11-21")),
        ("available_slots", ("dr-x", "2026-11-21")),
    ]
    for name, args in steps:
        expected = await _call(store, name, args)
        actual = await _call(client, name, args)
        assert _strip_id(actual) == _strip_id(expected), (name, args)
    # cancel, then the slot is free again, on both
    for backend in (store, client):
        booked = await _call(
            backend, "book_appointment", ("dr-iyer", "2026-11-21", "14:00", "9845012345")
        )
        assert booked["ok"] is True
        assert await _call(backend, "cancel_appointment", (booked["id"],)) == {"ok": True}
        assert await _call(backend, "cancel_appointment", (booked["id"],)) == {
            "ok": False,
            "error": "no booking with that id",
        }
    assert await _call(client, "available_slots", ("dr-iyer", "2026-11-21")) == await _call(
        store, "available_slots", ("dr-iyer", "2026-11-21")
    )


async def _call(backend: Any, name: str, args: tuple[str, ...]) -> Any:
    result = getattr(backend, name)(*args)
    if hasattr(result, "__await__"):
        result = await result
    return result


async def test_hms_down_returns_unavailable() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    client = HmsClient(BASE, transport=httpx.MockTransport(refuse))
    down = {"ok": False, "error": "the booking system is unavailable"}
    assert await client.available_slots("dr-rao", "2026-11-20") == []
    assert await client.book_appointment("dr-rao", "2026-11-20", "10:00", "9845012345") == down
    assert await client.cancel_appointment("ap-001") == down

    broken = HmsClient(BASE, transport=httpx.MockTransport(lambda _r: httpx.Response(503)))
    assert await broken.book_appointment("dr-rao", "2026-11-20", "10:00", "9845012345") == down
    assert await broken.cancel_appointment("ap-001") == down
    assert await broken.available_slots("dr-rao", "2026-11-20") == []


async def test_cancel_tool_frees_slot() -> None:
    for backend in (BookingStore(), _client()):
        first = await _call(
            backend, "book_appointment", ("dr-rao", "2026-11-20", "09:00", "9845012345")
        )
        again = await _call(
            backend, "book_appointment", ("dr-rao", "2026-11-20", "09:00", "9845012345")
        )
        assert again == {"ok": False, "error": "time slot is already booked"}
        assert await _call(backend, "cancel_appointment", (first["id"],)) == {"ok": True}
        assert "09:00" in await _call(backend, "available_slots", ("dr-rao", "2026-11-20"))
        rebook = await _call(
            backend, "book_appointment", ("dr-rao", "2026-11-20", "09:00", "9845012345")
        )
        assert rebook["ok"] is True
