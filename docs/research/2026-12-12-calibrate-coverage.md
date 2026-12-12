# Calibrate coverage, re-checked for M5

Date: 2026-12-12
Subject: [ARTPARK-SAHAI-ORG/calibrate](https://github.com/ARTPARK-SAHAI-ORG/calibrate), default branch
Commit reviewed: `3cb4faa` (2026-11-30, "Move background noise docs into the Calibrate Local tab (#234)")
Earlier review: [2026-11-15 analysis](2026-11-15-calibrate-analysis.md), at `96eacf0` (2026-11-11)
License: Calibrate is CC-BY-SA-4.0 and Parakh is MIT. **No Calibrate code is copied into this repo.** The note describes behaviour in our own words and names file paths for reference only.

Method: a shallow clone in WSL, outside the Parakh repository. The note repeats the 2026-11-15 searches over `calibrate_agent/` (`8000`, `mulaw`, `ulaw`, `g711`, `codec`, `noise`, `snr`, `telephon`, `resampl`), adds `percentile`, `p95`, `code-mix`, `hinglish` and `transliterat`, and reads the new noise module and its docs page. The clone was deleted afterwards.

## What changed since 2026-11-15

Eighteen commits landed between `96eacf0` and `3cb4faa`. One adds a capability that the earlier note listed as missing:

- **Background noise for voice simulations** (`6189a7c`, #127; `calibrate_agent/agent/noise/`, `docs/cli/background-noise.mdx`). A per-persona `noise` block mixes one looping background track under the simulated caller's voice for the whole call. Each condition has an environment (for example a busy street, a cafe or a home), a density of background people, a named loudness level and a seed, and a `random` mode draws conditions across a batch. Environmental sounds come from ESC-50 (`ashraq/esc50` on the Hugging Face Hub). Background speakers come from the gated ARTPARK-IISc Vaani dataset, matched to the simulation's language, and need a Hugging Face login. Loudness is a named level mapped to a mixer volume, not a target signal-to-noise ratio, and nothing measures the SNR that results. Each run saves the noisy and the clean audio.

The other commits add an LLM judge for tool calls (`160874d`, #224), cap reply lengths, sync API docs and fix examples. None adds a telephone channel, code-mixed scoring or an end-state check.

## Coverage table

| Capability | Parakh | Calibrate at `3cb4faa` | Note |
|---|---|---|---|
| Telephone channel: 300-3400 Hz band-limit, 8 kHz, G.711 mu-law | Yes (`parakh.degrade`, presets `phone` to `bad_line`) | No. No 8 kHz path and no mu-law or A-law codec in `calibrate_agent/`. A low-pass filter shapes the background crowd track only (`agent/noise/simulation_noise_generator.py`), not the caller's line. | Unchanged since 2026-11-15. |
| Background noise | Yes: synthetic white, pink and brown noise and own-TTS babble at a set SNR, measured per turn (`parakh.degrade`) | **Yes, new**: recorded environments (ESC-50) and Indian-language background speakers (Vaani) at named loudness levels (`agent/noise/`) | Calibrate's noise is recorded and realistic; Parakh's is synthetic, licence-clean (EC-64) and set by SNR. |
| Packet loss and clipping | Yes: independent or bursty 20 ms loss and a hard clip (`parakh.degrade`) | No | Unchanged. |
| Script-tolerant code-mixed WER for external agents | Yes: Devanagari, Kannada and Tamil script against Roman, number words, variants (`parakh.score`) | No. WER uses per-language normalisation, and for external WebSocket agents the speech-to-text judge is skipped on purpose (`agent/run_simulation.py`). | Unchanged. |
| Kannada-English and Tamil-English callers | Yes: six scenarios each, with their own normaliser rules | Personas speak English, Hindi or Kannada (`agent/bot.py`); no Tamil and no code-mixed persona language | Unchanged. |
| Deterministic task success from the agent's end state | Yes: a mock HMS and `EndStateAdapter`, `pass`, `fail` or `error` with a diff (`parakh.adapters`, `parakh.score.task`) | No built-in end-state check. LLM judges per evaluator, and a new LLM judge for tool calls (#224). The noise experiment guide (`NOISE_EXPERIMENTS.md`) reads an agent's captured form by hand as ground truth. | The tool-call judge is new; it is still an LLM verdict, not a state comparison. |
| Latency distribution and barge-in stop latency | Yes: p50, p90, p95 and max per turn, stop latency, did-not-yield and false barge-ins (`parakh.score`) | Voice simulations report the mean end-to-end latency per simulation (`agent/run_simulation.py`). The speech-to-text and text-to-speech provider benchmarks report p50, p95 and p99 of their own first-result and first-byte times (`stt/metrics.py`, `tts/eval.py`). | The provider benchmarks measure providers, not an agent under test. |
| LLM judge | Yes, advisory: Groq `openai/gpt-oss-120b`, Gemini fallback, injection-safe payload (`parakh.judge`) | Yes: per-evaluator judges, binary or rating, plus the tool-call judge | Both have one. |
| Simulated caller | Scripted turns with cached audio (D4) | LLM-driven personas and scenarios, text and voice, with interruptions | Calibrate's caller adapts to the agent; Parakh's does not. |
| A voice path on free tiers | Yes: edge-tts caller, Groq free tier for the test agent and the judge | No as shipped. The simulated caller's LLM defaults to `google/gemini-3.5-flash-lite` on OpenRouter (`agent/bot.py`), a paid model, and its voices come from paid or card-gated providers. | Unchanged. |
| Windows install | Yes: CI runs on `windows-latest` | `simpleaudio` is still a dependency (`pyproject.toml`), which has no Windows wheel for Python 3.11 | Unchanged. |

## Verdict

The 2026-11-15 verdict holds with one change. Calibrate now simulates a noisy room with recorded sounds and Indian-language background speech, which Parakh does not do. It still does not simulate the phone line itself (band-limit, 8 kHz, mu-law, packet loss), score code-mixed transcripts across scripts, check an agent's end state, or report latency distributions for the agent under test. Parakh remains a standalone tool that complements Calibrate.
