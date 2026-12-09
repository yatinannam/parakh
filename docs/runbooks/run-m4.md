# M4 run: mock HMS, task success, thresholds and the e2e workflow

This runbook covers:
- Starting the mock hospital management system (HMS) and the clinic agent with the HMS as its booking backend.
- Running scenarios with `--hms`, so each report gets a deterministic task success result.
- The threshold flags that set exit code 1 (D12).
- The `e2e` GitHub Actions workflow.
- What the first pack run with the HMS showed.

Plan: [`../superpowers/plans/2026-12-09-m4-hms-and-e2e.md`](../superpowers/plans/2026-12-09-m4-hms-and-e2e.md).

## 1. Start the HMS and the agent

Each command runs in its own terminal, from the repository root:

1. `uv run parakh hms serve`. It prints `mock HMS on http://127.0.0.1:8770`. It loads `seeds/clinic_basic.yaml`: Doctor Rao, 09:00 to 12:00, and Doctor Iyer, 14:00 to 17:00, in 30-minute slots. Its clock starts at the current IST time. Parakh resets the seed and the clock before every run, so neither matters for runs.
2. `uv run --group agent python -m agents.clinic_agent --hms http://127.0.0.1:8770`. Add `--profile kn` or `--profile ta` for the Kannada or Tamil pack. With `--hms`, the agent's three tools (`available_slots`, `book_appointment`, `cancel_appointment`) call the HMS, and `agent_info` reports `"backend": "hms"` and the agent's clock. Without `--hms`, the agent books into its own in-memory store as before, and Parakh cannot see those bookings.

The HMS has no authentication and binds to loopback by default. Keep it that way.

## 2. Run with task success

```
uv run parakh run scenarios/hinglish --agent ws://127.0.0.1:8765 --hms http://127.0.0.1:8770 --runs-dir runs/m4-pack
```

`parakh run` takes one or more paths (files or directories, mixed), so a subset is `parakh run <file-1> <file-2> --agent ...`.

For each run, Parakh:
1. resets the HMS with the scenario's `hms_seed` and `clock` before the call;
2. reads `GET /state` after the call;
3. compares the final state with the scenario's `expect`, after normalising phone numbers, dates and times.

The result goes in `report.json` as `task_success` (`pass`, `fail` or `error`, with diff lines). It also shows in `report.html` and as a "task success" row in `compare.html`. Each run's summary prints `task: ...`, and `task diff: ...` for a failure.

Diff lines:
- `missing: <doctor> <date> <time> <phone>`: the expected appointment is not in the final state.
- `closest: ... (<field> <actual>)`: the booking that came nearest, and the fields that differ.
- `extra: ...`: a booking the scenario did not expect. With `exact_count: true`, an extra booking fails the task.

Without `--hms`, `task_success` stays null, and a scenario with an `expect` gets the warning `task success not scored: no HMS (--hms)`.

## 3. Thresholds (D12)

All three are optional, and each sets exit code 1 when it fails:
- `--max-p95-ms 1500`: the run's p95 response latency must not exceed 1500 ms.
- `--max-loose-wer 0.30`: loose WER must not exceed 0.30. The value is a fraction; `30` exits 2 with a message.
- `--require-task-success`: the task must pass.

`--resume` skips pairs whose newest report exited 0, so a resumed batch with stricter thresholds does not re-check those runs. Re-run them without `--resume` to apply new thresholds.

A threshold whose metric is missing also fails, so a run cannot pass silently: `latency p95 unavailable`, `loose WER unavailable`, `task success not scored`. Infrastructure problems stay exit 2 and win over 1: `hms_error`, a failed HMS state read, a timeout, or unreliable timing. A value equal to the limit passes.

## 4. The `e2e` workflow

`.github/workflows/e2e.yml` runs on `main` only: by hand (`gh workflow run e2e.yml --ref main`), and nightly at 20:30 UTC (02:00 IST). It never runs on pull requests.

It needs the repository secret `GROQ_API_KEY`: Settings, then Secrets and variables, then Actions. The smoke plan is `clinic-book-hinglish-01` and `clinic-bargein-hinglish-01` under `clean` and `phone`: 4 runs, with the judge off.

The job ends in one of these ways:

| Summary line | Meaning | Job |
|---|---|---|
| `skipped: GROQ_API_KEY is not set` | No secret. | Green |
| `skipped: Groq budget low` | Fewer than 3 times the plan's estimated LLM requests remain today, read from `x-ratelimit-remaining-requests`. Groq exposes no tokens-per-day header, so the token limit is not checked. | Green |
| `skipped_infra: edge-tts unreachable` | `tts build` failed, or the live uncached probe failed. The agent speaks through edge-tts too, so a cache hit is not enough. | Green |
| (check output) | `tools/e2e_check.py` passed: 4 reports, none in an infrastructure status, task success scored `pass` or `fail`, and the agent reported the HMS backend. | Green |
| (check output) | Any check failed. This includes: no run `completed` (every call timed out or disconnected), and any run `rate_limited` (`rate limited: Groq budget exhausted`). | Red |
| (step error) | The budget request itself failed (exit 2): a missing key, a missing `x-ratelimit-remaining-requests` header, or an HTTP error. | Red |
| `port <n> did not open within 60 s` | The HMS (8770) or the agent (8765) did not start in time; the last 30 log lines are printed. | Red |
| `failed: a log held the API key; artifacts withheld` | The log check found the key in a log file, deleted `runs/e2e` and `runs/e2e-logs`, and failed before the upload. | Red |

The job does not require a passing task or any latency value (D23, EC-74). The scripted caller cannot adapt to the agent, so a nightly that required booking success would fail most nights (section 5).

Artifacts (`e2e-reports`) hold the reports' HTML and JSON and the HMS and agent logs, and no audio (D9).

**Hosted runs skip (2026-12-09).** edge-tts returns `NoAudioReceived` to GitHub's runners, so every hosted run so far has ended `skipped_infra`. Until that changes, run the same plan on the laptop (D24):
1. Start the HMS and the agent (section 1).
2. `uv run parakh run scenarios/hinglish/clinic-book-hinglish-01.yaml scenarios/hinglish/clinic-bargein-hinglish-01.yaml --agent ws://127.0.0.1:8765 --preset clean --preset phone --hms http://127.0.0.1:8770 --no-judge --runs-dir runs/e2e-local`
3. `uv run python -m tools.e2e_check runs/e2e-local --expect-runs 4`

## 5. What the first HMS pack run showed

On 2026-12-09, Parakh `0c45666` ran batch `c206d524`: the 14 Hinglish scenarios under `clean`, with the `hi` agent (`openai/gpt-oss-20b`), the HMS, and the judge on. Chrome stayed open, with 3.86 GB free.

| Scenario | Status | Task | Diff (beyond `missing:`) | Judge task progress |
|---|---|---|---|---|
| bargein | completed | fail | nothing booked | 1 |
| bargein-correction | completed | fail | nothing booked | 1 |
| book | completed | fail | nothing booked | 1 |
| book-iyer | completed | fail | booked 14:00, expected 16:00 | 3 |
| correction | completed | fail | nothing booked | 1 |
| devanagari | completed | **pass** | | 5 |
| double-digits | completed | fail | booked 10:00, expected 10:30 | 2 |
| english-heavy | completed | fail | booked with phone `1234567890`, a number the caller never gave | 2 |
| fast-caller | completed | fail | nothing booked | 1 |
| hindi-numbers | completed | fail | nothing booked | 1 |
| out-of-hours | completed | fail | booked 11:00, expected 11:30 | 2 |
| slots-query | turn_timeout | fail | nothing booked (see below) | 1 |
| slow-caller | completed | fail | nothing booked | 2 |
| unknown-doctor | completed | fail | booked 2026-11-19 11:00 (today), expected 2026-11-20 (kal) | 3 |

Findings:
- **Task success: 1 of 14.** Only the Devanagari scenario booked the right appointment. In M3a, too, it was the only scenario the judge rated as reaching its goal.
- **The judge and the end state agree on the ordering.** The passing call got task progress 5. The failures got 1 to 3. Every failed call that booked something got 2 or 3. Of the 8 that booked nothing, 7 got 1 and `slow-caller` got 2.
- **The end state catches what a transcript reading misses.** Five calls booked a wrong slot, a wrong date, or an invented phone number. In `english-heavy`, the LLM put `1234567890` in the booking, a number the caller never said.
- **Most failures never reach a booking.** In 8 calls nothing was booked. The agent keeps asking for the phone number (for example, "Could you please give me a 10-digit phone number?" in `bargein-correction`), or the scripted caller's next line does not answer its question. The scripted caller cannot adapt, so this is the expected ceiling of a fixed script, not a Parakh fault (D23).
- **The HMS refused bad bookings, as it should.** It refused Doctor Rao at 15:00 (`time must be HH:MM on a 30-minute slot between 09:00 and 12:00`) and a 9-digit phone number. The agent used `cancel_appointment` in at least one call.
- **`slots-query` ended `turn_timeout`.** Groq rejected the LLM's tool call: `attempted to call tool 'book_appointment<|channel|>commentary' which was not in request.tools`. This is the known `openai/gpt-oss-20b` malformed tool call, seen once in M3b. Re-run it with `--resume`.
- **No backend or clock warnings appeared.** The agent reported `backend: hms` and the scenario clock.
- **Usage:** about 96,900 agent tokens for 14 calls. There was no 429 or 402.
- **The batch exited 2,** because of the `turn_timeout`.

## Troubleshooting

- **`hms_error` with `HMS reset failed: ...`.** The HMS is not running, or not on that URL. Start `parakh hms serve` and check the port. A batch checks the HMS once before the first call and stops with exit 2 if it is unreachable.
- **`warning: agent does not report an HMS backend`.** The agent was started without `--hms`, so its bookings stay in its own memory and every task fails as `missing`. Restart it with `--hms`. The warning appears only with `--hms`, a scenario that has `hms_seed`, and an agent that sent `agent_info`. A run with `agent_unreachable` has no task success (null) and no such warning: fix the agent URL first.
- **`warning: agent clock <x> does not match scenario clock <y>`.** The agent's `config.yaml` clock differs from the scenario's. Dates such as "kal" will then resolve differently from the expected booking.
- **Port 8770 in use.** Another HMS is still running. Stop it, or pass `--port` to `hms serve` and the same URL to the agent and to `parakh run`.
- **`task: error (HMS state read failed: ...)`.** The HMS stopped during the call. The run exits 2; re-run it.
- **Every task fails with `missing:` and the agent log shows tool calls.** Check that the agent and `parakh run` point at the same HMS URL.

## Run log

**2026-12-09, Parakh `0c45666`**, agent `openai/gpt-oss-20b` with `--hms`, judge `openai/gpt-oss-120b`, `clean`:
- `c206d524`: the 14 Hinglish scenarios. 13 completed and 1 ended `turn_timeout` (`slots-query`, Groq tool-call validation). Task success 1 of 14 (`devanagari`). About 96,900 agent tokens.
- e2e workflow, run `48357043911` (manual, run twice): the budget check passed (`remaining 914, needed 156`), then `tts build failed: NoAudioReceived: No audio was received.` Both ended `skipped_infra`. edge-tts refuses GitHub's runners (EC-73, D24).
- Local smoke plan, batch `a267cb26` (the workflow's plan and checker, run on the laptop): `clinic-book` `clean` completed, task fail; `clinic-book` `phone` completed, task fail; `clinic-bargein` `clean` completed, task pass; `clinic-bargein` `phone` ended `turn_timeout`, task fail. `tools/e2e_check.py runs/e2e-local --expect-runs 4` passed. The first attempt stopped at once, because `parakh run` took a single path; fixed in `7883781`.
