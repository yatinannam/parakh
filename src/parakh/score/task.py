"""Deterministic task success: compare the HMS final state with the expected bookings."""

from __future__ import annotations

from typing import Any

from parakh.report.model import TaskResult
from parakh.scenario.model import ExpectedAppointment, HmsExpect
from parakh.score.fields import FieldError, normalize_date, normalize_phone, normalize_time

_FIELDS = ("doctor_id", "date", "time", "patient_phone")
Key = tuple[str, str, str, str]


def _state_key(row: Any) -> Key | None:
    """Normalised key of a state row, or None when a field is missing or malformed."""
    try:
        return (
            str(row["doctor_id"]),
            normalize_date(str(row["date"])),
            normalize_time(str(row["time"])),
            normalize_phone(str(row["patient_phone"])),
        )
    except (KeyError, TypeError, FieldError):
        return None


def _fmt(key: Key) -> str:
    return " ".join(key)


def _expected_key(a: ExpectedAppointment) -> Key:
    return (a.doctor_id, a.date, a.time, a.patient_phone)


def score_task(expect: HmsExpect, state: dict[str, Any]) -> TaskResult:
    """Match each expected appointment one-to-one, greedily, against the state."""
    rows = state.get("appointments", [])
    keys = [_state_key(r) for r in rows] if isinstance(rows, list) else []
    unmatched = list(range(len(keys)))
    diff: list[str] = []
    for appt in expect.appointments:
        want = _expected_key(appt)
        hit = next((i for i in unmatched if keys[i] == want), None)
        if hit is not None:
            unmatched.remove(hit)
            continue
        diff.append(f"missing: {_fmt(want)}")
        best: tuple[int, Key] | None = None
        for i in unmatched:
            k = keys[i]
            if k is None:
                continue
            score = sum(a == b for a, b in zip(k, want, strict=True))
            if best is None or score > best[0]:
                best = (score, k)
        if best is not None:
            wrong = ", ".join(
                f"{f} {a}" for f, a, b in zip(_FIELDS, best[1], want, strict=True) if a != b
            )
            diff.append(f"closest: {_fmt(best[1])} ({wrong})")
    if expect.exact_count:
        for i in unmatched:
            k = keys[i]
            diff.append(f"extra: {_fmt(k)}" if k is not None else f"extra: unreadable {rows[i]!r}")
    return TaskResult(status="fail" if diff else "pass", diff=diff)
