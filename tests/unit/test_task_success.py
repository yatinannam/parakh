import pytest

from parakh.scenario.model import ExpectedAppointment, HmsExpect
from parakh.score.fields import FieldError, normalize_date, normalize_phone, normalize_time
from parakh.score.task import score_task

PHONE = "9845012345"


def _appt(time="10:30", phone=PHONE, doctor="dr-rao", date="2026-11-20"):
    return ExpectedAppointment(doctor_id=doctor, date=date, time=time, patient_phone=phone)


def _row(i="ap-001", time="10:30", phone=PHONE, doctor="dr-rao", date="2026-11-20"):
    return {"id": i, "doctor_id": doctor, "date": date, "time": time, "patient_phone": phone}


def _state(*rows):
    return {"clock": "2026-11-19T10:00:00+05:30", "appointments": list(rows)}


@pytest.mark.parametrize("v", ["+91 98450 12345", "098450 12345", "98450-12345", PHONE])
def test_phone_forms_normalise(v):
    assert normalize_phone(v) == PHONE


def test_time_forms_normalise():
    assert normalize_time("10.30") == "10:30"
    assert normalize_time("10:30") == "10:30"
    assert normalize_time("9:30") == "09:30"


def test_date_unchanged():
    assert normalize_date("2026-11-20") == "2026-11-20"


@pytest.mark.parametrize(
    ("fn", "v"),
    [
        (normalize_phone, "12345"),
        (normalize_phone, "abc9845012345"),
        (normalize_phone, "98450 12345 ext 4"),
        (normalize_phone, "98450+12345"),
        (normalize_time, "25:00"),
        (normalize_time, "10:3"),
        (normalize_time, "ten"),
        (normalize_date, "2026-02-30"),
        (normalize_date, "20-11-2026"),
    ],
)
def test_bad_fields_raise(fn, v):
    with pytest.raises(FieldError):
        fn(v)


def test_exact_match_passes():
    r = score_task(HmsExpect(appointments=[_appt()]), _state(_row()))
    assert r.status == "pass"
    assert r.diff == []


def test_state_fields_are_normalised():
    row = _row(time="10.30", phone="+91 98450 12345")
    assert score_task(HmsExpect(appointments=[_appt()]), _state(row)).status == "pass"


def test_bad_state_field_is_unequal_not_an_error():
    row = _row(time="ten")
    assert score_task(HmsExpect(appointments=[_appt()]), _state(row)).status == "fail"


def test_missing_appointment_fails_with_closest():
    r = score_task(HmsExpect(appointments=[_appt()]), _state(_row(time="10:00")))
    assert r.status == "fail"
    assert f"missing: dr-rao 2026-11-20 10:30 {PHONE}" in r.diff
    closest = [d for d in r.diff if d.startswith("closest:")]
    assert len(closest) == 1
    assert "time 10:00" in closest[0]


def test_missing_with_empty_state_has_no_closest():
    r = score_task(HmsExpect(appointments=[_appt()]), _state())
    assert r.status == "fail"
    assert r.diff == [f"missing: dr-rao 2026-11-20 10:30 {PHONE}"]


def test_extra_record_fails_with_exact_count():
    rows = (_row("ap-001"), _row("ap-002", time="11:00"))
    r = score_task(HmsExpect(appointments=[_appt()], exact_count=True), _state(*rows))
    assert r.status == "fail"
    assert any(d.startswith("extra:") for d in r.diff)
    assert score_task(HmsExpect(appointments=[_appt()]), _state(*rows)).status == "pass"


def test_duplicates_match_one_to_one():
    expect = HmsExpect(appointments=[_appt(), _appt()])
    assert score_task(expect, _state(_row())).status == "fail"
    assert score_task(expect, _state(_row("ap-001"), _row("ap-002"))).status == "pass"


def test_cancel_then_rebook_passes():
    expect = HmsExpect(appointments=[_appt(time="11:00")], exact_count=True)
    assert score_task(expect, _state(_row("ap-002", time="11:00"))).status == "pass"


def test_empty_expect_with_exact_count():
    expect = HmsExpect(appointments=[], exact_count=True)
    assert score_task(expect, _state()).status == "pass"
    assert score_task(expect, _state(_row())).status == "fail"
