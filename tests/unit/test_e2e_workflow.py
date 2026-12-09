from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "e2e.yml"
# Only these steps may receive the Groq secret.
SECRET_STEPS = {
    "Check the secret",
    "Check the Groq budget",
    "Start the HMS and the agent",
    "Check logs hold no key",
}


def _wf() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _job() -> dict:
    jobs = _wf()["jobs"]
    assert len(jobs) == 1
    return next(iter(jobs.values()))


def test_triggers_are_dispatch_and_schedule_only():
    triggers = _wf()[True]  # PyYAML reads the key `on` as True
    assert set(triggers) == {"workflow_dispatch", "schedule"}
    assert triggers["schedule"] == [{"cron": "30 20 * * *"}]


def test_job_runs_on_main_only():
    job = _job()
    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["runs-on"] == "ubuntu-latest"
    assert job["timeout-minutes"] == 30


def test_permissions_read_only():
    wf = _wf()
    assert wf["permissions"] == {"contents": "read"}
    assert "permissions" not in _job() or _job()["permissions"] == {"contents": "read"}


def test_secret_only_in_named_steps():
    assert "secrets." not in str({k: v for k, v in _job().items() if k != "steps"})
    with_secret = set()
    for step in _job()["steps"]:
        if "secrets.GROQ_API_KEY" in str(step):
            with_secret.add(step["name"])
            assert step.get("env", {}).get("GROQ_API_KEY") == "${{ secrets.GROQ_API_KEY }}"
            assert "secrets." not in str(step.get("run", ""))
    assert with_secret == SECRET_STEPS
    assert "secrets." not in str({k: v for k, v in _wf().items() if k != "jobs"})


def test_no_audio_uploaded():
    uploads = [s for s in _job()["steps"] if "upload-artifact" in str(s.get("uses", ""))]
    assert uploads
    for step in uploads:
        for line in str(step["with"]["path"]).splitlines():
            path = line.strip()
            if path:
                assert not path.endswith((".wav", ".mp3"))
                assert path not in ("**", "runs/e2e/**", "runs/**")
                assert path.endswith((".html", ".json", ".log"))


def test_steps_after_secret_check_are_gated():
    steps = _job()["steps"]
    start = next(i for i, s in enumerate(steps) if s.get("id") == "secret")
    for step in steps[start + 1 :]:
        cond = str(step.get("if", ""))
        assert ".outputs.go" in cond or "always()" in cond, step["name"]
    for step in steps:
        uses = str(step.get("uses", ""))
        if "upload-artifact" in uses or "cache/save" in uses:
            assert "always()" in step["if"]


def test_log_check_precedes_upload_and_is_gated():
    steps = _job()["steps"]
    names = [s.get("name") for s in steps]
    check = steps[names.index("Check logs hold no key")]
    upload = next(s for s in steps if "upload-artifact" in str(s.get("uses", "")))
    assert names.index("Check logs hold no key") < steps.index(upload)
    assert check["if"] == upload["if"]
    assert "grep -rqF" in check["run"]


def test_smoke_run_step_has_no_secret():
    step = next(s for s in _job()["steps"] if s.get("name") == "Run the smoke plan")
    assert "GROQ_API_KEY" not in str(step.get("env", {}))
    assert "--no-judge" in step["run"]


def test_hms_started_without_the_key():
    step = next(s for s in _job()["steps"] if s.get("name") == "Start the HMS and the agent")
    assert "env -u GROQ_API_KEY" in step["run"]
