"""In-memory SQLite state for the mock HMS, shared across server threads under one lock."""

import sqlite3
import threading
from datetime import datetime, timedelta

from parakh.hms.seed import HmsSeed
from parakh.score.fields import FieldError, normalize_date, normalize_phone, normalize_time


class HmsError(Exception):
    """A refused request: carries the HTTP status and a one-sentence detail."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def _fmt(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class HmsStore:
    def __init__(self, seed: HmsSeed, clock: datetime) -> None:
        self._lock = threading.Lock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._slot = 30
        self._clock = clock
        self._next = 1
        self._load(seed, clock)

    def _load(self, seed: HmsSeed, clock: datetime) -> None:
        """Replace all state, or change nothing: any error rolls the transaction back."""
        if clock.utcoffset() is None:
            raise ValueError("clock needs a UTC offset")
        self._db.execute("BEGIN")
        try:
            self._db.execute("DROP TABLE IF EXISTS doctors")
            self._db.execute("DROP TABLE IF EXISTS appointments")
            self._db.execute(
                "CREATE TABLE doctors (id TEXT PRIMARY KEY, name TEXT, specialty TEXT,"
                " start TEXT, end TEXT, position INTEGER)"
            )
            self._db.execute(
                "CREATE TABLE appointments (id TEXT PRIMARY KEY, doctor_id TEXT, date TEXT,"
                " time TEXT, patient_phone TEXT, UNIQUE (doctor_id, date, time))"
            )
            for i, d in enumerate(seed.doctors):
                self._db.execute(
                    "INSERT INTO doctors VALUES (?, ?, ?, ?, ?, ?)",
                    (d.id, d.name, d.specialty, d.start, d.end, i),
                )
            for n, a in enumerate(seed.appointments, start=1):
                self._insert(f"ap-{n:03d}", a.doctor_id, a.date, a.time, a.patient_phone)
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        self._slot = seed.slot_minutes
        self._clock = clock
        self._next = len(seed.appointments) + 1

    def _insert(
        self, ap_id: str, doctor_id: str, date: str, time: str, phone: str
    ) -> dict[str, str]:
        self._db.execute(
            "INSERT INTO appointments VALUES (?, ?, ?, ?, ?)", (ap_id, doctor_id, date, time, phone)
        )
        return {
            "id": ap_id,
            "doctor_id": doctor_id,
            "date": date,
            "time": time,
            "patient_phone": phone,
        }

    def reset(self, seed: HmsSeed, clock: datetime) -> None:
        with self._lock:
            self._load(seed, clock)

    def clock(self) -> datetime:
        with self._lock:
            return self._clock

    def doctors(self) -> list[dict[str, str]]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM doctors ORDER BY position").fetchall()
        return [{k: r[k] for k in ("id", "name", "specialty", "start", "end")} for r in rows]

    def _hours(self, doctor_id: str) -> tuple[int, int]:
        row = self._db.execute(
            "SELECT start, end FROM doctors WHERE id = ?", (doctor_id,)
        ).fetchone()
        if row is None:
            ids = [r["id"] for r in self._db.execute("SELECT id FROM doctors ORDER BY position")]
            raise HmsError(404, f"unknown doctor; use {' or '.join(ids)}")
        return _minutes(row["start"]), _minutes(row["end"])

    def _is_future(self, date: str, minutes: int) -> bool:
        day = datetime.fromisoformat(date).replace(tzinfo=self._clock.tzinfo)
        return day + timedelta(minutes=minutes) > self._clock

    def slots(self, doctor_id: str, date: str) -> list[str]:
        try:
            date = normalize_date(date)
        except FieldError:
            with self._lock:
                self._hours(doctor_id)
            raise HmsError(422, "date must be YYYY-MM-DD") from None
        with self._lock:
            start, end = self._hours(doctor_id)
            taken = {
                r["time"]
                for r in self._db.execute(
                    "SELECT time FROM appointments WHERE doctor_id = ? AND date = ?",
                    (doctor_id, date),
                )
            }
            return [
                _fmt(m)
                for m in range(start, end, self._slot)
                if _fmt(m) not in taken and self._is_future(date, m)
            ]

    def book(self, doctor_id: str, date: str, time: str, phone: str) -> dict[str, str]:
        with self._lock:
            start, end = self._hours(doctor_id)
            try:
                date = normalize_date(date)
            except FieldError:
                raise HmsError(422, "date must be YYYY-MM-DD") from None
            bad_time = HmsError(
                422,
                f"time must be HH:MM on a {self._slot}-minute slot between "
                f"{_fmt(start)} and {_fmt(end)}",
            )
            try:
                time = normalize_time(time)
            except FieldError:
                raise bad_time from None
            m = _minutes(time)
            if (m - start) % self._slot != 0 or not start <= m < end:
                raise bad_time
            try:
                phone = normalize_phone(phone)
            except FieldError:
                raise HmsError(422, "phone must be exactly 10 digits") from None
            if not self._is_future(date, m):
                raise HmsError(422, "that time has already passed")
            try:
                row = self._insert(f"ap-{self._next:03d}", doctor_id, date, time, phone)
            except sqlite3.IntegrityError:
                raise HmsError(409, "time slot is already booked") from None
            self._next += 1
            return row

    def cancel(self, appointment_id: str) -> None:
        with self._lock:
            cur = self._db.execute("DELETE FROM appointments WHERE id = ?", (appointment_id,))
            if cur.rowcount == 0:
                raise HmsError(404, f"unknown appointment {appointment_id}")

    def state(self) -> dict[str, object]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM appointments ORDER BY id").fetchall()
            clock = self._clock
        return {"clock": clock.isoformat(), "appointments": [dict(r) for r in rows]}
