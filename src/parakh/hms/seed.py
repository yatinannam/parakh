"""The HMS seed: doctors, their hours and any appointments already booked."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from parakh.scenario.model import ScenarioError
from parakh.score.fields import FieldError, normalize_date, normalize_phone, normalize_time


def _minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SeedDoctor(_Strict):
    id: str
    name: str
    specialty: str
    start: str
    end: str

    @model_validator(mode="after")
    def _hours(self) -> "SeedDoctor":
        try:
            self.start = normalize_time(self.start)
            self.end = normalize_time(self.end)
        except FieldError as e:
            raise ValueError(str(e)) from e
        if self.start >= self.end:
            raise ValueError(f"doctor {self.id}: start must be before end")
        return self


class SeedAppointment(_Strict):
    doctor_id: str
    date: str
    time: str
    patient_phone: str

    @model_validator(mode="after")
    def _fields(self) -> "SeedAppointment":
        try:
            self.date = normalize_date(self.date)
            self.time = normalize_time(self.time)
            self.patient_phone = normalize_phone(self.patient_phone)
        except FieldError as e:
            raise ValueError(str(e)) from e
        return self


class HmsSeed(_Strict):
    schema_version: Literal[1]
    slot_minutes: int = 30
    doctors: list[SeedDoctor]
    appointments: list[SeedAppointment] = []

    @model_validator(mode="after")
    def _consistent(self) -> "HmsSeed":
        if not 1 <= self.slot_minutes <= 240:
            raise ValueError("slot_minutes must be between 1 and 240")
        ids = [d.id for d in self.doctors]
        if len(set(ids)) != len(ids):
            raise ValueError("doctor ids must be unique")
        hours = {d.id: d for d in self.doctors}
        seen: set[tuple[str, str, str]] = set()
        for a in self.appointments:
            doc = hours.get(a.doctor_id)
            if doc is None:
                raise ValueError(f"appointment names unknown doctor {a.doctor_id!r}")
            m, lo, hi = _minutes(a.time), _minutes(doc.start), _minutes(doc.end)
            if (m - lo) % self.slot_minutes != 0 or not lo <= m < hi:
                raise ValueError(
                    f"appointment {a.doctor_id} {a.date} {a.time} is off the "
                    f"{self.slot_minutes}-minute grid or outside {doc.start}-{doc.end}"
                )
            key = (a.doctor_id, a.date, a.time)
            if key in seen:
                raise ValueError(f"two appointments for {a.doctor_id} on {a.date} at {a.time}")
            seen.add(key)
        return self


def load_seed(path: Path) -> HmsSeed:
    """Read and validate a seed file; every failure names the file."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise ScenarioError(f"cannot read HMS seed {path}: {e}") from e
    try:
        return HmsSeed.model_validate(data)
    except ValidationError as e:
        raise ScenarioError(f"invalid HMS seed {path}: {e}") from e
