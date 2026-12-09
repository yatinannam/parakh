"""MockHmsAdapter against the mock HMS app in process, and how it reports failures."""

from datetime import datetime
from pathlib import Path

import httpx
import pytest

from parakh.adapters.base import AdapterError
from parakh.adapters.mock_hms import MockHmsAdapter
from parakh.hms.app import create_app
from parakh.hms.seed import load_seed

SEED = Path(__file__).resolve().parents[2] / "seeds" / "clinic_basic.yaml"
CLOCK = datetime.fromisoformat("2026-11-19T10:00:00+05:30")
BASE = "http://hms.test"
BOOKING = {
    "doctor_id": "dr-rao",
    "date": "2026-11-20",
    "time": "10:30",
    "patient_phone": "9845012345",
}


async def test_adapter_reset_and_state() -> None:
    seed = load_seed(SEED)
    transport = httpx.ASGITransport(app=create_app(seed, CLOCK))
    adapter = MockHmsAdapter(BASE, transport=transport)
    await adapter.check()
    async with httpx.AsyncClient(transport=transport, base_url=BASE) as client:
        assert (await client.post("/appointments", json=BOOKING)).status_code == 201
    state = await adapter.fetch_state()
    assert [a["time"] for a in state["appointments"]] == ["10:30"]

    later = datetime.fromisoformat("2026-11-20T09:00:00+05:30")
    seeded = seed.model_dump(mode="json")
    seeded["appointments"] = [{**BOOKING, "time": "11:00"}]
    await adapter.reset(seeded, later)
    state = await adapter.fetch_state()
    assert state["clock"] == later.isoformat()
    assert [(a["doctor_id"], a["time"]) for a in state["appointments"]] == [("dr-rao", "11:00")]


async def test_adapter_errors_become_adapter_error() -> None:
    transport = httpx.ASGITransport(app=create_app(load_seed(SEED), CLOCK))
    adapter = MockHmsAdapter(BASE, transport=transport)
    with pytest.raises(AdapterError) as bad_seed:
        await adapter.reset({"schema_version": 1}, CLOCK)
    assert "422" in str(bad_seed.value)
    assert "\n" not in str(bad_seed.value)
    # The old state survives a refused reset.
    assert (await adapter.fetch_state())["clock"] == CLOCK.isoformat()

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    down = MockHmsAdapter(BASE, transport=httpx.MockTransport(refuse))
    for call in (down.check, down.fetch_state, lambda: down.reset({}, CLOCK)):
        with pytest.raises(AdapterError) as err:
            await call()
        assert "ConnectError" in str(err.value)
        assert BASE in str(err.value)
        assert "\n" not in str(err.value)

    def not_json(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not an HMS</html>")

    odd = MockHmsAdapter(BASE, transport=httpx.MockTransport(not_json))
    with pytest.raises(AdapterError, match="JSON object"):
        await odd.fetch_state()


def test_adapter_refuses_non_http_url() -> None:
    with pytest.raises(ValueError, match="http"):
        MockHmsAdapter("ws://127.0.0.1:8770")
