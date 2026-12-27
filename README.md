# Parakh

[![CI](https://github.com/yatinannam/parakh/actions/workflows/ci.yml/badge.svg)](https://github.com/yatinannam/parakh/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](.python-version)

A test harness for voice agents that serve Indian callers: Hinglish, Kannada-English and Tamil-English code-mixing, phone-quality audio and interruptions.

Voice agents built for Indian callers break in ways that generic tests do not show. Callers mix Hindi, Kannada or Tamil with English in one sentence, they call over narrowband phone lines, and they cut in. Generic scoring also misreports what does work: an agent whose speech-to-text writes a correct Hinglish turn in Devanagari gets a word error rate of about 100 % against a Roman-script reference. Parakh plays a scripted synthetic caller to an agent in real time over a simulated phone line, records both directions, and scores the call. It runs on a CPU-only laptop and uses free API tiers only.

![Parakh comparison page: one Hinglish booking call under five phone-line presets](docs/images/compare.png)

*One Hinglish booking call against the clinic test agent, from a clean line to a bad one. WER is the word error rate: loose WER accepts either script, strict WER does not. The booking fails in every column, because the agent booked wrong details or nothing.*

## What Parakh measures

| Measure | How |
|---|---|
| Recognition accuracy | Word error rate on the agent's own transcript of the caller, strict and script-tolerant (Devanagari, Kannada or Tamil script against Roman, number words against digits, spelling variants). |
| Response latency | Per turn, from the caller's speech end to the agent's first audible audio: the median (p50), p90, p95 and maximum. |
| Interruptions | How long the agent keeps talking after the caller cuts in, whether it yields at all, and false barge-ins. |
| Task success | The appointment the agent really booked in a mock hospital system, compared with the one the caller asked for. |
| Conversation quality | An advisory LLM judge: understanding, language match, interruption handling, task progress, politeness. |

Each call runs under one of five presets, from `clean` to `bad_line`, and every result is written as JSON and as a self-contained HTML report ([example](docs/images/report.png)).

## Comparison run

The clinic test agent ran with two speech-to-text setups: Groq's hosted `whisper-large-v3-turbo`, and faster-whisper `small` on the laptop's CPU. Everything else was the same. Four Hinglish scenarios ran once under each preset:

| Preset | Groq Whisper: completed | Loose WER | Latency p50 | Local Whisper: completed | Loose WER | Latency p50 |
|---|---|---|---|---|---|---|
| `clean` | 4 of 4 | 2.5 % | 3.8 s | 4 of 4 | 32.1 % | 4.5 s |
| `phone` | 3 of 4 | 6.9 % | 3.1 s | 4 of 4 | 37.9 % | 5.4 s |
| `phone_lossy` | 3 of 4 | 17.0 % | 2.9 s | 4 of 4 | 42.4 % | 5.8 s |
| `phone_noisy` | 2 of 4 | 90.5 % | 3.5 s | 1 of 4 | 66.7 % | 7.3 s |
| `bad_line` | 1 of 4 | 97.1 % | 8.7 s | 3 of 4 | 99.5 % | 5.2 s |

- **The phone line matters more as it gets worse.** With Groq, loose WER goes from 2.5 % on a clean line to 17.0 % with 3 % packet loss. On `bad_line` neither setup recognises the caller.
- **Background voices stop this agent.** Under `phone_noisy`, 8 of 12 calls across all languages ended before the caller's first turn, because the agent's voice detection takes the babble for speech.
- **The agent almost never books the right appointment.** In one of 60 calls the clinic's system held the right appointment at the end. Seven booked wrong details, and the rest booked nothing. The scripted caller cannot adapt, so this rate is partly the script's doing.
- **Slow speech-to-text makes the agent interrupt itself.** 27 of 30 local calls have false barge-ins, against 6 of 30 with Groq.

Loose WER is the mean over completed calls, so rows with few completed calls compare different scenarios. Latency p50 is the median over every answered turn, including turns of calls that did not complete. Each cell is one run per scenario. The figures describe one agent on one laptop against free tiers, not any provider.

The [results page](docs/results/README.md) has the Kannada and Tamil tables, every earlier result and the caveats. The [M5 runbook](docs/runbooks/run-m5.md) lists every run.

## Quick start

Prerequisites:

- Windows 10 or 11, or Linux. CI runs on `windows-latest` and `ubuntu-latest`.
- Python 3.11 (pinned in `.python-version`) and [uv](https://docs.astral.sh/uv/) 0.11 or later.
- ffmpeg on `PATH`. Parakh refuses to run without it.
- A free [Groq](https://console.groq.com/) API key for the test agent and the judge. A free Gemini key is optional: it is only the judge's fallback. No credit or debit card is needed anywhere in this project.

Install, including the test agent's dependency group:

```
git clone https://github.com/yatinannam/parakh.git
cd parakh
uv sync --all-groups
```

Put the key in `.env`, which is gitignored. Copy `.env.example` to `.env` (`cp .env.example .env`, or `Copy-Item .env.example .env` in PowerShell), set `GROQ_API_KEY`, then check it. The check only lists models and never prints the key ([API keys runbook](docs/runbooks/api-keys.md)).

```
uv run python -m tools.check_keys
```

Start the clinic test agent in one terminal. It checks the key and its configured Groq models, loads the voice-activity detector (Silero VAD), and is ready when the log shows `Starting websocket server on 127.0.0.1:8765` and `pipeline is now ready` (about 10 s on the first start).

```
uv run --group agent python -m agents.clinic_agent --port 8765
```

Run the Hinglish scenario from a second terminal. The call takes about 70 s.

```
uv run parakh run scenarios/hinglish/clinic-book-hinglish-01.yaml --agent ws://127.0.0.1:8765 --preset clean
```

```
run dir: runs\bf56a59f
status: completed
latency p50/p95: 3278 / 4936 ms
loose WER: 3.3%
warning: task success not scored: no HMS (--hms)
task: not scored
judge: ok, mean 2.5 (groq openai/gpt-oss-120b)
```

Open the report: `start runs\<id>\report.html` on Windows, `xdg-open runs/<id>/report.html` on Linux. The run directory also holds `report.json`, `events.jsonl` and the two audio tracks `caller.wav` and `agent.wav`, which start at the same instant. `runs/` is gitignored. The [M1 runbook](docs/runbooks/run-m1.md) covers the Groq budget, troubleshooting and how to read the report.

To run the scenario under every preset and compare them, repeat `--preset` or pass `all`:

```
uv run parakh run scenarios/hinglish/clinic-book-hinglish-01.yaml --agent ws://127.0.0.1:8765 --preset all
```

That writes one run directory per preset under `runs/<batch_id>/` and `runs/<batch_id>/compare.html`. The [M2 runbook](docs/runbooks/run-m2.md) covers batches, the comparison page and the run log.

For the Kannada-English or Tamil-English pack, start the agent with the matching profile, which sets its speech-to-text language hint and its voice. One agent process serves one language; a run against the wrong profile proceeds with the warning `agent language hi does not match scenario language kn-en`.

```
uv run --group agent python -m agents.clinic_agent --profile kn --port 8765
uv run parakh run scenarios/kannada_en --agent ws://127.0.0.1:8765 --preset clean
```

To score task success as well, start the mock hospital management system (HMS) and start the agent with `--hms`, so its booking tools call the HMS. Then run with `--hms`. The HMS has no authentication and binds to loopback; keep it that way. The [M4 runbook](docs/runbooks/run-m4.md) covers the details.

```
uv run parakh hms serve
uv run --group agent python -m agents.clinic_agent --port 8765 --hms http://127.0.0.1:8770
uv run parakh run scenarios/hinglish --agent ws://127.0.0.1:8765 --hms http://127.0.0.1:8770
```

**Free-tier limits.** Groq changes its free limits without notice. On 2026-12-23 it allowed 100 requests a day for each model this project uses, refilled at one request every 14 minutes. One call against the clinic agent takes about 8 LLM requests and about as many speech-to-text requests, so plan on about 12 calls a day. `parakh budget` estimates a batch before you run it. A run that hits the limit ends `rate_limited`, and `--resume` finishes the batch later.

## Scenario pack

[`scenarios/`](scenarios/README.md) holds 26 synthetic clinic-booking calls: 14 Hinglish, 6 Kannada-English and 6 Tamil-English. They cover plain bookings, a second doctor, spoken corrections, "double" and "triple" digits, phone numbers in Hindi, Kannada and Tamil number words, native-script lines, English-heavy callers, fast and slow callers, barge-ins, out-of-hours requests and a doctor the clinic does not have. Each scenario states its goal and the appointment the call should produce. The [index](scenarios/README.md) lists every scenario.

The pack is text, seeds and build instructions, under MIT. It ships no audio, because the terms for redistributing edge-tts audio are unclear; `uv run parakh tts build scenarios` builds the audio locally. Each release attaches the pack as `parakh-scenarios-<version>.zip`.

Run a pack in batches of 4 or 5 scenarios. `--resume runs/<batch_id>` skips every (scenario, preset) pair that already completed and runs the rest, for example after `rate_limited`, Ctrl+C or a laptop that slept mid-call. `parakh compare <run dir>... --out <dir>` joins runs from several batches in one page.

**Your own voice.** Synthetic caller audio is cleaner than real speech, so Parakh can also play recordings of you reading the scripted lines, with `--real`. That audio never leaves the machine: Parakh sends it only to an agent on this machine that proves it uses local speech-to-text, and the judge is skipped. The [real recordings runbook](docs/runbooks/record-real.md) has the steps and the privacy rules.

## Degradation presets and barge-in

Each preset adds one factor to the one before it. The seed is the sha256 of the scenario id and the preset, so a rerun degrades the same way.

| Preset | What the caller's line adds |
|---|---|
| `clean` | Nothing: the clip resampled to the agent's rate. |
| `phone` | 300-3400 Hz band-pass, 8 kHz, G.711 mu-law, back up to the agent's rate. |
| `phone_noisy` | `phone` plus babble (six own-TTS talkers of invented text) at 10 dB SNR. |
| `phone_lossy` | `phone` plus 3 % packet loss (independent 20 ms frames, zero-filled). |
| `bad_line` | `phone` plus pink noise at 5 dB SNR, 5 % loss in bursts (mean 3 frames) and a hard clip at -10 dBFS. |

The stages run in this order: peak-normalise to -3 dBFS, add noise, hard clip, telephone band-pass, 8 kHz resample and mu-law, packet loss, resample to the agent's rate. The mu-law codec is written from the G.711 algorithm and matches `ffmpeg -c:a pcm_mulaw` byte for byte on every input. SNR is speech-active RMS against noise RMS, set and measured on 16 kHz audio at the mixing point; the noise level is set once per call, so the line keeps one noise floor during turns and between them (a noise bed streams in the gaps). Every turn's measured SNR, lost frames and clipped samples appear in `report.html`. Noise is synthetic white, pink and brown noise and Parakh's own babble; no noise dataset is downloaded.

To hear a preset on one clip: `uv run parakh degrade clip.wav --preset bad_line` writes `clip.bad_line.wav` and prints the SNR, lost frames and clipped samples.

**Barge-in.** A turn with `barge_in: { after_agent_ms: N }` starts N ms into the agent's reply, on the playback clock. Parakh then measures:

- **Stop latency**: from the caller's first frame to the first of the agent's interruption frame and the end of its last audio before 800 ms of quiet (or 500 ms of quiet that holds the caller's speech end, if that comes first); shorter pauses are part of the reply. Above 2000 ms the turn is `did_not_yield`; if the reply ended before the barge-in point, the turn is `agent_finished_first`.
- **Response latency of that turn**, counted from the moment the agent yielded, so its own tail of speech is not counted as slowness.
- **False barge-ins**: interruptions or `user-started-speaking` messages from the agent while the caller was silent.

**Comparison page.** `compare.html` has one table per scenario with a column per preset (status, strict and loose WER, latency p50 and p95, stop latency, did-not-yield count, false barge-ins and a link to the run's report) and bar charts of loose WER and latency p50 by preset. It is rewritten after every run of a batch, so a stopped batch still leaves a page. `compare.json` holds the same numbers.

## Task success

The judge rates a call, but only the end state shows whether the booking happened. With `--hms`, Parakh resets a mock HMS before each call and compares its final state with the scenario's `expect` (doctor, date, time and phone, normalised) after it. The result is `pass`, `fail` or `error`, with a diff of `missing:`, `closest:` and `extra:` lines, and it appears in `report.json`, `report.html` and the comparison page. Only the final state counts, so a booking that is cancelled and rebooked passes. Without `--hms`, task success is not scored.

## LLM judge (advisory)

Parakh asks an LLM to rate each call, because WER and latency cannot show whether the agent did its job. The judge is advisory: it never changes a run's status or the exit code.

- **Free tiers, synthetic data only.** The judge calls Groq `openai/gpt-oss-120b` first, which has its own free per-model limits apart from the agent's model. Gemini `gemini-flash-lite-latest` is the fallback, used only if `GEMINI_API_KEY` is set. Both are configured in `src/parakh/judge/judge.yaml`. The payload holds only the scenario goal, the scripted lines, the agent's transcript of them, the agent's replies, barge-in results and the run status. It never holds paths, URLs, agent info or warnings.
- **Data note.** The judge sends the scenario goal, the scripted lines, the agent's transcript of them and the agent's replies to Groq (or Gemini). With an agent other than the synthetic clinic agent, check that its replies carry no real data, or pass `--no-judge`.
- **Scores and flags.** Five scores from 1 to 5: understanding, language match, interruption handling (null without a barge-in), task progress and politeness. Also a short rationale and flags such as `wrong_details`, `no_confirmation`, `repeated_question` and `ignored_interruption`. Hinglish in either script counts as a correct register.
- **Robust to bad replies.** The judge runs in JSON object mode at temperature 0. An invalid reply is retried (4 attempts per provider), then the next provider is tried, then the result is `judge_error` with a reason that names the failing field. A transcript that contains instructions is treated as data and flagged.
- **Statuses.** `ok`, `skipped` (nothing to judge, or no key), `judge_error` and `rate_limited`.
- **Cached and reproducible.** Verdicts are cached in `.cache/judge/` by provider, model, prompt version and payload, and the report records the model id, the model version and the prompt version (`judge-v1`).
- **Never on real recordings.** A `--real` run's judge is `skipped` before any request.
- **Quota guard.** A token bucket and a daily counter per model keep Parakh inside the free limits, for requests and, on Groq, for tokens (8,000 a minute and 200,000 a day for the judge model). On HTTP 429 it honours `Retry-After` (and gives up at once if that is over 60 s); on HTTP 402 it disables the provider and never retries.

`parakh run` judges by default; pass `--no-judge` to skip it. `parakh judge <run dir>...` rates finished runs, or re-rates them after a rubric change (`--force` ignores the cache). It exits 2 when any report ends `judge_error` or `rate_limited`.

## CLI reference

| Command | What it does | Options |
|---|---|---|
| `parakh run PATH... --agent URL` | Takes one or more scenario files or directories (mixed; each directory expands in sorted order, and the batch follows argument order). Synthesises the caller audio (cached), runs real-time calls for each scenario and preset, scores them, and writes `report.json` and `report.html` to a new run directory per run. More than one run (several presets, several scenarios, or a scenario directory) is a batch: runs go in `runs/<batch_id>/` and `compare.html` and `compare.json` are rewritten after every run. | `--agent` ws:// or wss:// URL (required). `--preset` (repeatable, or `all`; default `clean`): `clean`, `phone`, `phone_noisy`, `phone_lossy`, `bad_line`. `--runs-dir` (default `runs`). `--agent-rate` sample rate sent to the agent (default 16000). `--cache-dir` (default `.cache/tts`). `--judge/--no-judge` (default on) rates each run with the advisory judge. `--resume BATCH_DIR` skips the pairs that already completed in that batch. `--real` plays your recordings from `data/real/` instead of synthetic audio, only to a local agent with local speech-to-text, and skips the judge. `--hms URL` resets a mock HMS before each run and scores task success after it. `--max-p95-ms N` fails the run (exit 1) when latency p95 is above N ms. `--max-loose-wer F` fails it when loose WER is above F, a fraction from 0 to 1 (`30` exits 2). `--require-task-success` fails it unless the task passed. A missing metric also fails a threshold. |
| `parakh hms serve` | Starts the mock hospital management system, a local FastAPI service with in-memory SQLite that the agent books into (`--hms` on the agent). | `--host` (default `127.0.0.1`). `--port` (default 8770). `--seed` (default `seeds/clinic_basic.yaml`). `--clock` ISO time for the HMS clock (default now, IST); `parakh run --hms` resets it per run. |
| `parakh recordings status PATH...` | For scenario files or directories, lists each turn's recording as found or missing, and the files that match no turn. Decodes each recording on this machine: `ERROR` for a silent or undecodable file, `CHECK` for a clip far too short or too long for its line. Exits 2 when a turn is missing, silent or undecodable; `CHECK` is advice only. | `--real-dir` (default `data/real`). |
| `parakh heavy run OWNER -- CMD...` | Runs a command while holding the heavy-model lock, so Parler and Whisper never load together. Exits with the command's code, or 2 when the lock is held (the message names the holder and its PID). | |
| `parakh degrade CLIP --preset P` | Degrades one 16-bit mono WAV with a preset and writes `<clip>.<preset>.wav`; prints the SNR, lost frames and clipped samples. | `--preset` (required). `--out` output path. `--rate` output sample rate (default 16000). `--seed` (default 0). `--cache-dir` (default `.cache/tts`). |
| `parakh compare RUN_DIR...` | Builds `compare.html` and `compare.json` from existing run directories, for example to join runs from several batches. | `--out` directory for the page (default: the common parent of the run directories). |
| `parakh summary PATH...` | Aggregates finished runs by agent setup, scenario language and preset, and writes `summary.json` and `summary.md`: completed runs, mean loose WER, pooled latency p50 and p95, stop latency, task passes and judge mean. Finds every `report.json` under each path and uses the newest per scenario, preset and setup. | `--out` directory (required). |
| `parakh judge RUN_DIR...` | Rates finished runs with the advisory judge, then rewrites `report.json` and `report.html`. Exits 2 when any report ends `judge_error` or `rate_limited`. | `--force` asks again even when a verdict is cached. |
| `parakh rescore RUN_DIR...` | Recomputes WER from each run's stored transcripts and the scenarios' current references, then rewrites `report.json` and `report.html`. Prints `<run_dir>: loose WER <old> -> <new>`. Exits 2 on an unreadable report or a scenario id not found. | `--scenarios DIR` (default `scenarios/`, searched recursively by `id`). |
| `parakh tts build PATH...` | Synthesises and caches the caller audio for scenario files or directories, and prints how many clips were built or cached. | `--cache-dir` (default `.cache/tts`). |
| `parakh report RUN_DIR` | Re-renders `report.html` from the run's `report.json`. | |
| `parakh budget PATH...` | Estimates Groq STT and LLM requests and audio seconds for scenario files or directories, against the free-tier limits. Exits 2 if over. | `--preset` (repeatable, or `all`), because the estimate scales with the number of runs. |
| `parakh version` | Prints the Parakh version. | |

The estimate counts 3 STT and 3 LLM requests per caller turn, plus one LLM request for the agent's greeting, times the number of presets. It also gives agent LLM tokens (900 per request, measured at 811 in M3a and 874 in M3b), one judge call per run, and judge tokens (1,100 per call). That is a guide, not a bound: the clinic agent's STT runs once per VAD segment, tool calls add LLM turns, and noise presets can add STT requests when the agent's VAD reacts to noise. The seven M2 runs used 54 STT and 63 LLM requests against an estimate of 84 and 91.

Exit codes of `parakh run`; a batch exits with the highest code of its runs. Every status still writes `report.json` and `report.html`. Barge-in results do not change the exit code. The optional thresholds (`--max-p95-ms`, `--max-loose-wer`, `--require-task-success`) set exit 1 when a run that is otherwise `completed` misses one; infrastructure exit 2 always wins. A failing task without `--require-task-success` is reported but exits 0.

| Exit | Status |
|---|---|
| 0 | `completed`: every caller turn was played and answered, or the agent hung up after answering the last one, and no threshold failed. |
| 1 | `agent_hung_up_early`: the agent closed the socket before the first caller turn. Or a `completed` run missed a threshold. |
| 2 | `hms_error` (the HMS reset failed, so no call was made), a failed HMS state read (`task_success` status `error`), `turn_timeout`, `call_timeout`, `agent_disconnected`, `agent_unreachable` (no task success is scored for it), `protocol_error`, `internal_error`, `rate_limited` (the agent reported a 429; resumable), `interrupted` (Ctrl+C: the partial report and the comparison are written first), `real_data_refused` (a `--real` run whose agent did not prove local speech-to-text; no recorded audio was sent), or any status when the caller could not keep its 20 ms pace (`timing_unreliable`). |

Errors found before a call starts (unknown preset, a URL that is not ws:// or wss://, an invalid scenario, ffmpeg missing, caller audio that edge-tts cannot synthesise or ffmpeg cannot decode) print a message without a traceback, write no run directory and exit 2. `tts build` exits 2 the same way for an invalid scenario, a synthesis or decode failure and a missing ffmpeg, and `report` for a `report.json` that is missing, not UTF-8 or not a valid report.

## Scenario format

A scenario is a YAML file: the caller's voice and turns, a reference transcript for each turn, optional barge-in points, a frozen clock, and the appointment the call should produce. pydantic validates it. [Scenario format](docs/scenario-format.md) shows a complete example and describes the fields.

## How the measurement works

- **Real time.** The caller sends one 20 ms frame every 20 ms for the whole call, on absolute deadlines. A run that cannot keep that pace is marked `timing_unreliable`.
- **Playback clock.** Agents send speech faster than real time, so Parakh models a phone speaker and decides when the agent is really speaking. Turn-taking, barge-in timing and stop latency use that clock.
- **The agent's own transcript.** WER is scored on what the agent says it heard, never on Parakh's own speech-to-text. If the agent exposes no transcript, WER is null.
- **Script-tolerant normaliser.** Reference and transcript are romanised, number words become digits, and words match on a loose phonetic key. Golden files pin which words must and must not match, with known gaps listed.

[How the measurement works](docs/how-it-works.md) has the full rules and worked examples.

## Architecture

```mermaid
flowchart LR
  scenario["Scenario YAML<br/>scenarios/"]
  tts["Caller TTS + cache<br/>edge-tts, ffmpeg, .cache/tts"]
  degrader["Degrader<br/>five presets, seeded"]
  subgraph caller ["Call driver: src/parakh/caller"]
    driver["20 ms pacer<br/>virtual playback clock<br/>turn machine"]
    recorder["Recorder<br/>events.jsonl, caller.wav, agent.wav"]
  end
  agent["Agent under test<br/>agents/clinic_agent"]
  latency["Latency scorer<br/>and barge-in stop latency"]
  wer["WER scorer<br/>strict and loose"]
  normaliser["Script-tolerant normaliser"]
  report["report.json<br/>report.html"]
  compare["compare.html<br/>across presets"]
  hms["Mock HMS<br/>src/parakh/hms"]
  task["Task success<br/>end state vs expect"]
  judge["LLM judge, advisory"]
  quota["Quota guard<br/>bucket, daily counter, 429 backoff"]

  scenario --> tts
  tts --> degrader
  degrader --> driver
  driver -->|"caller audio: Pipecat protobuf over WebSocket"| agent
  agent -->|"agent audio, RTVI transcripts and metrics"| driver
  driver --> recorder
  recorder --> latency
  recorder --> wer
  wer --> normaliser
  latency --> report
  wer --> report
  report --> compare
  agent -->|"tool calls"| hms
  driver -->|"run --hms: reset (seed, clock) and state"| hms
  hms --> task
  task --> report
  recorder --> judge
  judge --> report
  quota --> judge
```

The agent runs as a separate process. Scoring runs after the call ends, so local models never compete with the live call for CPU. Because the transport is Pipecat's standard protobuf frame protocol, Parakh tests an unmodified Pipecat agent. The [knowledge graph](docs/kg/README.md) maps every component, decision, risk and document; the [design spec](docs/superpowers/specs/2026-11-15-parakh-design.md) has the details.

## Coverage against Calibrate and `pipecat.evals`

[Calibrate](https://github.com/ARTPARK-SAHAI-ORG/calibrate) (ARTPARK-SAHAI) is a Pipecat-based evaluation framework for text and voice agents. This table compares Parakh with Calibrate at commit `3cb4faa` (2026-11-30); the [coverage note](docs/research/2026-12-12-calibrate-coverage.md) gives the evidence for each row.

| Capability | Parakh | Calibrate |
|---|---|---|
| Telephone channel (band-limit, 8 kHz, mu-law), packet loss, clipping | Yes | No |
| Background noise | Synthetic noise and babble at a set, measured SNR | Recorded environments and Indian-language speakers at named loudness levels |
| Script-tolerant code-mixed WER for external agents | Yes | No |
| Languages of the simulated caller | Hinglish, Kannada-English, Tamil-English | English, Hindi, Kannada |
| Task success from the agent's end state | Yes | LLM judges, including one for tool calls |
| Latency of the agent under test | p50, p90, p95, max per turn, and barge-in stop latency | Mean per simulation |
| Simulated caller | Scripted turns | LLM-driven personas that adapt to the agent |
| Voice path on free tiers | Yes | Not as shipped |

The two are complementary: Calibrate for adaptive personas and realistic rooms, Parakh for the phone line, code-mixed scoring and the end state. This is a clean-room relationship: Calibrate is licensed CC-BY-SA-4.0, and no Calibrate code is copied into this repository. `tools/calibrate_eval/` contains only MIT code that imports a separately installed copy of `calibrate-agent` inside WSL.

Pipecat 1.16 added `pipecat.evals`: scripted and simulated scenarios, a cached TTS user, an LLM judge, a suite runner, 40 ms paced user audio and `within_ms` latency budgets. It needs the bot to run Pipecat's eval transport and `EvalSerializer`, and it has no telephone degradation, no script-tolerant WER and no latency distributions. Parakh keeps its own call driver, which tests unmodified agents that serve Pipecat's standard protobuf serializer (decision D14). The two are complementary: `pipecat.evals` for behavioural checks, Parakh for the audio channel and Hinglish recognition ([note](docs/research/2026-11-16-pipecat-evals-note.md)).

## Status

| Milestone | Scope | State |
|---|---|---|
| M0 | Repository hygiene, CI, tooling, Task 1 evaluation of Calibrate | Complete (2026-11-16) |
| M1 | One Hinglish scenario, clean audio, Pipecat clinic test agent, latency and strict and loose WER, JSON and HTML report | Complete (2026-11-17) |
| M2 | Degradation presets (telephone band, 8 kHz, G.711 mu-law, noise, packet loss, clipping), barge-in with stop latency, comparison page, batch runs | Complete (2026-11-21) |
| M3a | Hinglish pack of 14 scenarios, normaliser hardened on 269 golden pairs, quota guard and resume, advisory LLM judge | Complete (2026-11-23) |
| M3b | Kannada-English and Tamil-English scenarios, a small real-recording set, the Indic Parler-TTS benchmark, the heavy-model lock | Complete (2026-12-09); Parler benchmarked and not adopted (D21) |
| M4 | Mock hospital management system and end-state adapter for deterministic task success; threshold flags; end-to-end CI workflow | Complete (2026-12-09). Hosted e2e runs skip because edge-tts refuses GitHub's runners, so the smoke plan runs on the laptop (D24) |
| M5 | Public release: scenario pack, comparison run across presets and agent setups | Complete (2026-12-27), released as [0.1.0](https://github.com/yatinannam/parakh/releases/tag/v0.1.0) |

## Repository layout

```
src/parakh/
  scenario/            Scenario model and YAML loader
  tts/                 edge-tts caller audio, ffmpeg decoding, content-addressed cache, real recordings
  degrade/             Mu-law codec, band-pass, noise, packet loss, seeds, the five presets
  caller/              Call driver: pacer, playback clock, turn machine, recorder, caller line (degraded turns and noise bed), the real-data gate
  transport/           Pipecat protobuf codec, RTVI parsing, WebSocket connection, loopback checks
  score/               Latency, barge-in stop latency, script-tolerant normaliser (Devanagari, Kannada and Tamil romanisers, per-language numbers), strict and loose WER
  report/              report.json model, report.html, the comparison page, the setup summary, rescoring
  judge/               Advisory LLM judge: prompt, strict scores, providers (judge.yaml), cache, fallback
  budget/              Groq usage estimate, the remote_call() guard, token bucket, daily counter and 429 backoff
  hms/                 Mock hospital management system: FastAPI app, in-memory SQLite store, seed loader (`parakh hms serve`)
  adapters/            EndStateAdapter protocol and MockHmsAdapter: reset before a run, read the final state after it
  thresholds.py        The optional exit-1 thresholds: p95 latency, loose WER, task success
  audio.py             WAV, dBFS, resampling, framing, silence trim
  heavy.py             The heavy-model lock (Parler and Whisper never load together)
  run.py               One scored run and the exit code (batch.py: preflight and batch runs)
  cli.py               Command-line interface (cli_report.py: compare, summary, report, judge, rescore, recordings; cli_util.py: helpers)
agents/clinic_agent/   Pipecat test agent: Silero VAD, Groq or local faster-whisper STT, Groq LLM, edge-tts; hi, kn and ta profiles
scenarios/             The Hinglish (14), Kannada-English (6) and Tamil-English (6) packs
seeds/                 HMS seed data (`clinic_basic.yaml`), sent to the HMS at the start of each run
data/real/             Your recordings of the caller turns; gitignored, never leave the machine
tests/unit/            Unit tests; no network, no keys
tests/integration/     Real-time calls against an in-process fake Pipecat agent
tests/golden/          Normaliser pairs that must and must not match, per language
tools/                 pack_index, build_pack, screenshot, no_emoji, kg_render, check_keys, whisper_check, e2e_budget, e2e_tts_probe, e2e_check; calibrate_eval (WSL only); parler_bench (own uv project)
docs/                  Spec, plans, research, runbooks, reviews, knowledge graph
.github/               CI workflow, the e2e workflow (manual and nightly, `main` only) and Dependabot config
```

## Development

```
uv sync --all-groups
uv run pre-commit install
uv run pytest -q
```

| Check | Command | Pre-commit | CI |
|---|---|---|---|
| Lint | `uv run ruff check .` | yes (with `--fix`) | yes |
| Format | `uv run ruff format --check .` | yes (formats) | yes |
| Types | `uv run pyright` | no | yes |
| Tests | `uv run pytest -q` | no | yes |
| No emoji in tracked files | `uv run python -m tools.no_emoji` | yes | yes |
| Knowledge-graph views in sync | `uv run python -m tools.kg_render --check` | yes | yes |
| Secret scan | gitleaks | yes | yes (full history) |
| YAML, TOML, whitespace, large files | pre-commit-hooks | yes | no |

CI runs on Ubuntu and Windows and installs ffmpeg. Unit and integration tests need no network and no API keys. GitHub Actions and pre-commit hooks are pinned to full commit SHAs, and a unit test fails on any unpinned one.

## Documentation

| Document | Contents |
|---|---|
| [docs/README.md](docs/README.md) | Index of all project documentation. |
| [Design spec](docs/superpowers/specs/2026-11-15-parakh-design.md) | Goals, architecture, components, testing, CI, milestones, edge-case register, decisions. |
| [How the measurement works](docs/how-it-works.md) | The pacer, the playback clock, turn-taking, latency, WER and the script-tolerant normaliser, with worked examples. |
| [Scenario format](docs/scenario-format.md) | A complete scenario file and its fields. |
| [Results](docs/results/README.md) | Every published result, by milestone, and the comparison run. |
| [M1 runbook](docs/runbooks/run-m1.md) | Running the agent and the scenario, reading the report, troubleshooting, the run log. |
| [M2 runbook](docs/runbooks/run-m2.md) | The five presets, batch runs, the comparison page, what the M2 runs showed, Groq requests per run, troubleshooting, the run log. |
| [M3a runbook](docs/runbooks/run-m3a.md) | The Hinglish pack, the judge, resume, measured Groq use, what the M3a runs showed, judge calibration, the run log. |
| [M3b runbook](docs/runbooks/run-m3b.md) | The Kannada-English and Tamil-English packs, agent profiles, what the runs showed, the judge spot check, real recordings against synthetic runs, local STT speed, the run log. |
| [M4 runbook](docs/runbooks/run-m4.md) | The mock HMS, the agent with `--hms`, task success, thresholds, the e2e workflow, the first pack run, troubleshooting, the run log. |
| [M5 runbook](docs/runbooks/run-m5.md) | The comparison run: scenarios, schedule, per-run table, findings. |
| [Real recordings runbook](docs/runbooks/record-real.md) | Recording your own voice, naming and checking the files, running with `--real`, and what stays on the machine. |
| [Calibrate analysis](docs/research/2026-11-15-calibrate-analysis.md) | Task 1: what Calibrate covers and lacks, the free-model run, and the verdict. |
| [Calibrate coverage](docs/research/2026-12-12-calibrate-coverage.md) | The coverage table, re-checked for the release. |
| [`pipecat.evals` note](docs/research/2026-11-16-pipecat-evals-note.md) | What Pipecat's eval harness does and needs, and decision D14. |
| [Knowledge graph](docs/kg/README.md) | `graph.yaml` plus generated Mermaid views of the pipeline, governance and milestones. |

## Constraints

- **Free tiers only.** Groq and Gemini free tiers; OpenRouter `:free` models only for the Calibrate comparison. Any step that asks for a card is out of scope.
- **Synthetic data only to hosted APIs.** Some free tiers may train on inputs. Scenarios, caller scripts and patient records are synthetic. Real recordings (a person reading synthetic scripts) stay on the local machine under `data/real/`, which is gitignored.
- **No secrets in git.** `.env` is gitignored, gitleaks runs in pre-commit and CI, and GitHub push protection is on. Agent URLs are stripped of credentials, query and fragment wherever Parakh stores or prints them.
- **CPU only.** Local models run on CPU and never at the same time: every process that loads faster-whisper or Indic Parler-TTS holds one lock file, `.cache/locks/heavy-model.lock`.
- **No emoji** in any tracked file, enforced by `tools/no_emoji.py`.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) first: it has the Calibrate clean-room rule, the hard constraints and the test-first workflow.

## Licence

MIT. See [LICENSE](LICENSE).
