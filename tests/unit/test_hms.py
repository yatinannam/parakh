"""The mock HMS: routes, rules, seed loading and the serve command."""

import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from parakh.cli import app
from parakh.hms.app import create_app
from parakh.hms.seed import HmsSeed, SeedAppointment, load_seed
from parakh.hms.store import HmsStore
from parakh.scenario import ScenarioError

SEED = Path(__file__).resolve().parents[2] / "seeds" / "clinic_basic.yaml"
CLOCK = "2026-11-19T10:00:00+05:30"


def _client(seed: HmsSeed | None = None) -> TestClient:
    return TestClient(create_app(seed or load_seed(SEED), datetime.fromisoformat(CLOCK)))


def _book(
    c: TestClient,
    doctor: str = "dr-rao",
    date: str = "2026-11-20",
    time: str = "09:00",
    phone: str = "9845012345",
):
    body = {"doctor_id": doctor, "date": date, "time": time, "patient_phone": phone}
    return c.post("/appointments", json=body)


def test_slots_hide_booked_and_past() -> None:
    c = _client()
    r = c.get("/slots", params={"doctor_id": "dr-rao", "date": "2026-11-19"})
    assert r.json()["slots"] == ["10:30", "11:00", "11:30"]
    assert _book(c, date="2026-11-19", time="10:30").status_code == 201
    r = c.get("/slots", params={"doctor_id": "dr-rao", "date": "2026-11-19"})
    assert r.json()["slots"] == ["11:00", "11:30"]
    r = c.get("/slots", params={"doctor_id": "dr-rao", "date": "2026-11-20"})
    assert r.json()["slots"] == ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]


def test_hms_stores_normalised_fields() -> None:
    c = _client()
    r = _book(c, time="10.30", phone="+91 98450 12345")
    assert r.status_code == 201
    assert r.json() == {
        "id": "ap-001",
        "doctor_id": "dr-rao",
        "date": "2026-11-20",
        "time": "10:30",
        "patient_phone": "9845012345",
    }
    assert c.get("/state").json()["appointments"] == [r.json()]


def test_booking_rules() -> None:
    c = _client()
    r = _book(c, doctor="dr-x")
    assert r.status_code == 404
    assert r.json() == {"detail": "unknown doctor; use dr-rao or dr-iyer"}
    assert _book(c).status_code == 201
    r = _book(c)
    assert (r.status_code, r.json()) == (409, {"detail": "time slot is already booked"})
    r = _book(c, time="12:00")
    assert r.status_code == 422
    assert r.json()["detail"] == "time must be HH:MM on a 30-minute slot between 09:00 and 12:00"
    assert _book(c, time="10:15").status_code == 422
    r = _book(c, date="2026-11-19", time="09:30")
    assert (r.status_code, r.json()) == (422, {"detail": "that time has already passed"})
    r = _book(c, phone="984501234")
    assert (r.status_code, r.json()) == (422, {"detail": "phone must be exactly 10 digits"})
    r = _book(c, date="20-11-2026")
    assert (r.status_code, r.json()) == (422, {"detail": "date must be YYYY-MM-DD"})
    assert c.get("/slots", params={"doctor_id": "dr-x", "date": "2026-11-20"}).status_code == 404
    assert c.get("/slots", params={"doctor_id": "dr-rao", "date": "bad"}).status_code == 422


def test_cancelled_appointment_leaves_state() -> None:
    c = _client()
    assert _book(c).json()["id"] == "ap-001"
    assert c.delete("/appointments/ap-001").status_code == 204
    assert c.get("/state").json()["appointments"] == []
    assert c.delete("/appointments/ap-001").status_code == 404
    assert _book(c).json()["id"] == "ap-002"


def test_reset_replaces_state() -> None:
    c = _client()
    _book(c)
    seed = load_seed(SEED).model_dump()
    new_clock = "2026-11-21T08:00:00+05:30"
    assert c.post("/reset", json={"seed": seed, "clock": new_clock}).json() == {"ok": True}
    assert c.get("/state").json()["appointments"] == []
    assert datetime.fromisoformat(c.get("/clock").json()["clock"]) == datetime.fromisoformat(
        new_clock
    )
    assert _book(c, date="2026-11-22").json()["id"] == "ap-001"
    r = c.post("/reset", json={"seed": seed, "clock": "2026-11-21T08:00:00"})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)
    assert len(c.get("/state").json()["appointments"]) == 1
    r = c.post("/reset", json={"seed": {"schema_version": 2}, "clock": new_clock})
    assert r.status_code == 422


def test_seed_appointments_are_booked() -> None:
    data = load_seed(SEED).model_dump()
    data["appointments"] = [
        {
            "doctor_id": "dr-rao",
            "date": "2026-11-20",
            "time": "09:00",
            "patient_phone": "9845012345",
        }
    ]
    seed = HmsSeed.model_validate(data)
    c = _client(seed)
    slots = c.get("/slots", params={"doctor_id": "dr-rao", "date": "2026-11-20"}).json()["slots"]
    assert "09:00" not in slots
    assert _book(c).status_code == 409
    assert c.get("/state").json()["appointments"][0]["id"] == "ap-001"


def test_load_seed_errors(tmp_path: Path) -> None:
    missing = tmp_path / "no such seed.yaml"
    with pytest.raises(ScenarioError, match="no such seed.yaml"):
        load_seed(missing)
    bad = tmp_path / "bad seed.yaml"
    bad.write_text("schema_version: 1\nsurprise: 1\ndoctors: []\n", encoding="utf-8")
    with pytest.raises(ScenarioError, match="bad seed.yaml"):
        load_seed(bad)


def test_doctors_route() -> None:
    docs = _client().get("/doctors").json()
    assert [d["id"] for d in docs] == ["dr-rao", "dr-iyer"]
    assert docs[0]["start"] == "09:00"


def test_hms_serve_help() -> None:
    result = CliRunner().invoke(app, ["hms", "serve", "--help"])
    assert result.exit_code == 0
    plain = re.sub(chr(27) + r"\[[0-9;]*m", "", result.output)
    assert "--seed" in plain
    assert "--port" in plain


def _appt(time: str, date: str = "2026-11-20") -> dict[str, str]:
    return {"doctor_id": "dr-rao", "date": date, "time": time, "patient_phone": "9845012345"}


def test_reset_rejects_conflicting_seed() -> None:
    c = _client()
    assert _book(c).status_code == 201
    seed = load_seed(SEED).model_dump()
    seed["appointments"] = [_appt("09:00"), _appt("09:00")]
    r = c.post("/reset", json={"seed": seed, "clock": "2026-11-21T08:00:00+05:30"})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)
    assert [a["id"] for a in c.get("/state").json()["appointments"]] == ["ap-001"]
    assert c.get("/clock").json()["clock"].startswith("2026-11-19T10:00")


def test_seed_appointment_off_grid_rejected(tmp_path: Path) -> None:
    for time in ("13:07", "10:15", "12:00"):
        data = load_seed(SEED).model_dump()
        data["appointments"] = [_appt(time)]
        path = tmp_path / f"seed {time.replace(':', '')}.yaml"
        path.write_text(yaml.safe_dump(data), encoding="utf-8")
        with pytest.raises(ScenarioError, match="seed"):
            load_seed(path)
    dup = load_seed(SEED).model_dump()
    dup["appointments"] = [_appt("09:00"), _appt("09:00")]
    path = tmp_path / "dup seed.yaml"
    path.write_text(yaml.safe_dump(dup), encoding="utf-8")
    with pytest.raises(ScenarioError, match="dup seed.yaml"):
        load_seed(path)


def test_failed_load_keeps_old_state() -> None:
    store = HmsStore(load_seed(SEED), datetime.fromisoformat(CLOCK))
    store.book("dr-rao", "2026-11-20", "09:00", "9845012345")
    bad = load_seed(SEED).model_copy(
        update={
            "appointments": [SeedAppointment(**_appt("09:00")), SeedAppointment(**_appt("09:00"))]
        }
    )
    with pytest.raises(sqlite3.IntegrityError):
        store.reset(bad, datetime.fromisoformat("2026-11-25T08:00:00+05:30"))
    state = store.state()
    assert [a["id"] for a in state["appointments"]] == ["ap-001"]  # type: ignore[attr-defined]
    assert str(state["clock"]).startswith("2026-11-19T10:00")
    assert store.book("dr-rao", "2026-11-20", "09:30", "9845012345")["id"] == "ap-002"
