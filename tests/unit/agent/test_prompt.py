import pytest

from agents.clinic_agent.config import load_config
from agents.clinic_agent.prompt import system_prompt


def test_prompt_rules_and_date() -> None:
    prompt = system_prompt(load_config())
    assert (
        "You answer the phone, so open the call yourself: greet the caller and ask how you "
        "can help." in prompt
    )
    assert (
        "Never end the call before the caller has spoken, and end it only after the booking "
        "is confirmed or the caller says goodbye." in prompt
    )
    assert "2026-11-19" in prompt
    assert "Doctor Rao" in prompt
    assert "Doctor Iyer" in prompt
    assert "Parakh Clinic" in prompt


def test_prompt_spells_doctor_in_full() -> None:
    assert (
        "Always write the word Doctor in full, in every language and script; never abbreviate "
        "it as Dr. or डॉ." in system_prompt(load_config())
    )


def test_prompt_has_no_dr_outside_the_rule() -> None:
    from agents.clinic_agent.prompt import DOCTOR_RULE

    assert "Dr." not in system_prompt(load_config()).replace(DOCTOR_RULE, "")


@pytest.mark.parametrize(
    ("profile", "phrase"),
    [
        ("hi", "English, Hindi or Hinglish"),
        ("kn", "English, Kannada or Kannada-English"),
        ("ta", "English, Tamil or Tamil-English"),
    ],
)
def test_prompt_replies_in_profile_languages(profile: str, phrase: str) -> None:
    prompt = system_prompt(load_config(profile=profile))
    assert f"Reply in the caller's language style: {phrase}, matching" in prompt
    if profile != "hi":
        assert "Hindi" not in prompt


@pytest.mark.parametrize(
    ("profile", "scripts"),
    [
        ("hi", "Devanagari or Latin script"),
        ("kn", "Kannada or Latin script"),
        ("ta", "Tamil or Latin script"),
    ],
)
def test_prompt_keeps_replies_in_the_voice_scripts(profile: str, scripts: str) -> None:
    # M3b: Whisper wrote "Seri, thank you, bye" in Urdu script under the ta hint, the LLM
    # replied in Hindi, and the Tamil voice returned no audio (EC-92).
    prompt = system_prompt(load_config(profile=profile))
    assert f"Write every reply in {scripts} only, because the voice cannot read other " in prompt
    assert (
        "If the caller's words reach you in another script, such as Arabic, treat it as a "
        f"transcription error and still reply in {scripts}." in prompt
    )


def test_prompt_has_cancel_rule() -> None:
    assert (
        "If the caller changes a detail after you booked, cancel that booking with "
        "cancel_appointment, using the id book_appointment returned, then book again."
        in system_prompt(load_config())
    )
