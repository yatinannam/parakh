# M5 comparison run

Six scenarios, five phone-line presets and two agent setups: the comparison that decision D13 asks for, at the size D25 sets. The headline is in the [README](../../README.md), and the tables are in [`docs/results/`](../results/README.md).

## 1. What ran

| | Setup `groq` | Setup `local` |
|---|---|---|
| Speech-to-text | Groq `whisper-large-v3-turbo` | faster-whisper `small`, int8, on the laptop's CPU |
| LLM | Groq `openai/gpt-oss-20b` | the same |
| Voice, turn detection | edge-tts, Silero VAD, Pipecat 1.16.0 | the same |

- **Scenarios:** `clinic-book-hinglish-01`, `clinic-bargein-hinglish-01`, `clinic-hindi-numbers-hinglish-01`, `clinic-english-heavy-hinglish-01`, `clinic-book-kannada-01`, `clinic-book-tamil-01`.
- **Presets:** `clean`, `phone`, `phone_noisy`, `phone_lossy`, `bad_line`.
- One run per cell, 60 in all, each with the mock HMS and the advisory judge.
- **Dates:** day 1 was 2026-12-12 (`clean`, `phone`, `phone_noisy`, both setups). `phone_lossy` and `bad_line` ran on 2026-12-23 for `groq`, and on 2026-12-24 for `local`, with the last two calls (Kannada and Tamil under `bad_line`) on 2026-12-27. Groq cut its free limits during the run (section 5), so the two setups did not always run a preset on the same day.

## 2. How to repeat it

Start the HMS once. Start one agent per language and setup, run its scenarios, and stop it before starting the next. The local agent holds the heavy-model lock and needs about 1.2 GB of memory.

```
uv run parakh hms serve
uv run --group agent python -m agents.clinic_agent --profile hi --hms http://127.0.0.1:8770
uv run parakh run scenarios/hinglish/clinic-book-hinglish-01.yaml scenarios/hinglish/clinic-bargein-hinglish-01.yaml scenarios/hinglish/clinic-hindi-numbers-hinglish-01.yaml scenarios/hinglish/clinic-english-heavy-hinglish-01.yaml --agent ws://127.0.0.1:8765 --hms http://127.0.0.1:8770 --preset clean --runs-dir runs/m5-compare/groq
```

Repeat the last command for each of the other four presets, or pass `--preset all` if the day's quota allows it. For the Kannada and Tamil scenarios, stop the agent, start it with `--profile kn` or `--profile ta`, and run:

```
uv run parakh run scenarios/kannada_en/clinic-book-kannada-01.yaml --agent ws://127.0.0.1:8765 --hms http://127.0.0.1:8770 --preset clean --runs-dir runs/m5-compare/groq
uv run parakh run scenarios/tamil_en/clinic-book-tamil-01.yaml --agent ws://127.0.0.1:8765 --hms http://127.0.0.1:8770 --preset clean --runs-dir runs/m5-compare/groq
```

For the other setup, add `--stt local` to the agent and use `--runs-dir runs/m5-compare/local`. Then build the tables:

```
uv run parakh summary runs/m5-compare --out docs/results/m5-comparison
```

A run that ends `rate_limited` did not measure the agent. The summary leaves it out and counts it, and `--resume runs/m5-compare/<setup>/<batch_id>` runs it again. A single run (one scenario, one preset) has no batch to resume: run the same command again, and the summary uses the newer report.

## 3. Every run

| Setup | Scenario | Preset | Run | Status | Loose WER | p50 | Task | Judge |
|---|---|---|---|---|---|---|---|---|
| groq | `clinic-bargein-hinglish-01` | `clean` | `2819e9b5` | `completed` | 0.0 % | 4677 ms | fail | 3.2 |
| groq | `clinic-bargein-hinglish-01` | `phone` | `0956b281` | `completed` | 6.7 % | 4188 ms | fail | 3.0 |
| groq | `clinic-bargein-hinglish-01` | `phone_noisy` | `98b34499` | `turn_timeout` | n/a | n/a | fail | n/a |
| groq | `clinic-bargein-hinglish-01` | `phone_lossy` | `b39a0c6d` | `completed` | 30.0 % | 3599 ms | fail | 3.8 |
| groq | `clinic-bargein-hinglish-01` | `bad_line` | `bd816a4b` | `turn_timeout` | 70.0 % | 2820 ms | fail | 2.2 |
| groq | `clinic-book-hinglish-01` | `clean` | `7ce00940` | `completed` | 3.3 % | 3787 ms | fail | 3.5 |
| groq | `clinic-book-hinglish-01` | `phone` | `8e180e8d` | `completed` | 6.7 % | 2807 ms | fail | 2.0 |
| groq | `clinic-book-hinglish-01` | `phone_noisy` | `050150dc` | `turn_timeout` | n/a | n/a | fail | n/a |
| groq | `clinic-book-hinglish-01` | `phone_lossy` | `2d656fb4` | `completed` | 10.0 % | 3327 ms | fail | 3.5 |
| groq | `clinic-book-hinglish-01` | `bad_line` | `dd2ca3b8` | `turn_timeout` | 56.7 % | 9266 ms | fail | 2.5 |
| groq | `clinic-book-kannada-01` | `clean` | `62bddf2b` | `completed` | 90.0 % | 3650 ms | fail | 2.0 |
| groq | `clinic-book-kannada-01` | `phone` | `372ab791` | `completed` | 50.0 % | 3956 ms | fail | 1.8 |
| groq | `clinic-book-kannada-01` | `phone_noisy` | `e05fbea5` | `turn_timeout` | n/a | n/a | fail | n/a |
| groq | `clinic-book-kannada-01` | `phone_lossy` | `528acded` | `completed` | 60.0 % | 3148 ms | fail | 1.5 |
| groq | `clinic-book-kannada-01` | `bad_line` | `38ca786a` | `turn_timeout` | 80.0 % | 5239 ms | fail | 1.8 |
| groq | `clinic-book-tamil-01` | `clean` | `18e061e1` | `completed` | 35.7 % (1 left out) | 4264 ms | fail | 2.0 |
| groq | `clinic-book-tamil-01` | `phone` | `1c7c58f0` | `completed` | 14.3 % (2 left out) | 3830 ms | fail | 4.0 |
| groq | `clinic-book-tamil-01` | `phone_noisy` | `e5591aba` | `turn_timeout` | n/a | n/a | fail | n/a |
| groq | `clinic-book-tamil-01` | `phone_lossy` | `253a5136` | `completed` | 14.3 % (2 left out) | 6482 ms | fail | 2.0 |
| groq | `clinic-book-tamil-01` | `bad_line` | `cb5ef610` | `completed` | 66.7 % | 4610 ms | fail | 3.8 |
| groq | `clinic-english-heavy-hinglish-01` | `clean` | `61081a09` | `completed` | 2.9 % | 3269 ms | fail | 3.0 |
| groq | `clinic-english-heavy-hinglish-01` | `phone` | `4e542b5c` | `turn_timeout` | n/a | n/a | fail | n/a |
| groq | `clinic-english-heavy-hinglish-01` | `phone_noisy` | `797f50a2` | `completed` | 151.4 % | 3851 ms | fail | 2.5 |
| groq | `clinic-english-heavy-hinglish-01` | `phone_lossy` | `45bf167d` | `turn_timeout` | 94.3 % | n/a | fail | 2.0 |
| groq | `clinic-english-heavy-hinglish-01` | `bad_line` | `51877027` | `completed` | 97.1 % | 8637 ms | fail | 1.8 |
| groq | `clinic-hindi-numbers-hinglish-01` | `clean` | `3bc90971` | `completed` | 3.7 % | 3347 ms | fail | 4.0 |
| groq | `clinic-hindi-numbers-hinglish-01` | `phone` | `ba076dcb` | `completed` | 7.4 % | 3027 ms | fail | 3.0 |
| groq | `clinic-hindi-numbers-hinglish-01` | `phone_noisy` | `f2c4a8e6` | `completed` | 29.6 % | 3120 ms | pass | 5.0 |
| groq | `clinic-hindi-numbers-hinglish-01` | `phone_lossy` | `579ec1b2` | `completed` | 11.1 % | 2778 ms | fail | 3.5 |
| groq | `clinic-hindi-numbers-hinglish-01` | `bad_line` | `5ebea241` | `turn_timeout` | 74.1 % | n/a | fail | 2.5 |
| local | `clinic-bargein-hinglish-01` | `clean` | `af2cc713` | `completed` | 33.3 % | 5674 ms | fail | 2.6 |
| local | `clinic-bargein-hinglish-01` | `phone` | `b38f5bff` | `completed` | 46.7 % | 6437 ms | fail | 3.2 |
| local | `clinic-bargein-hinglish-01` | `phone_noisy` | `8724047c` | `turn_timeout` | n/a | n/a | fail | n/a |
| local | `clinic-bargein-hinglish-01` | `phone_lossy` | `fb4878a5` | `completed` | 50.0 % | 5116 ms | fail | 2.4 |
| local | `clinic-bargein-hinglish-01` | `bad_line` | `e54a7bc1` | `turn_timeout` | 93.3 % | 7204 ms | fail | 3.0 |
| local | `clinic-book-hinglish-01` | `clean` | `fff5cd6b` | `completed` | 36.7 % | 5624 ms | fail | 2.5 |
| local | `clinic-book-hinglish-01` | `phone` | `da419d1f` | `completed` | 40.0 % | 5718 ms | fail | 2.8 |
| local | `clinic-book-hinglish-01` | `phone_noisy` | `e82050f4` | `turn_timeout` | n/a | n/a | fail | n/a |
| local | `clinic-book-hinglish-01` | `phone_lossy` | `9d8c9ace` | `completed` | 46.7 % | 5836 ms | fail | 3.0 |
| local | `clinic-book-hinglish-01` | `bad_line` | `569c472c` | `completed` | 80.0 % | 4147 ms | fail | 2.0 |
| local | `clinic-book-kannada-01` | `clean` | `546e0e82` | `completed` | 140.0 % | 5573 ms | fail | 1.8 |
| local | `clinic-book-kannada-01` | `phone` | `ff813879` | `completed` | 100.0 % | 7975 ms | fail | 2.2 |
| local | `clinic-book-kannada-01` | `phone_noisy` | `c01be5c1` | `turn_timeout` | n/a | n/a | fail | n/a |
| local | `clinic-book-kannada-01` | `phone_lossy` | `0577e3dd` | `completed` | 85.0 % | 6542 ms | fail | 1.8 |
| local | `clinic-book-kannada-01` | `bad_line` | `b4d2d4f4` | `turn_timeout` | 100.0 % | 8060 ms | fail | 2.2 |
| local | `clinic-book-tamil-01` | `clean` | `726e1bab` | `completed` | 72.2 % | 6206 ms | fail | 3.0 |
| local | `clinic-book-tamil-01` | `phone` | `cc6f7530` | `turn_timeout` | 77.8 % | 6056 ms | fail | 2.5 |
| local | `clinic-book-tamil-01` | `phone_noisy` | `4e8a2081` | `turn_timeout` | n/a | n/a | fail | n/a |
| local | `clinic-book-tamil-01` | `phone_lossy` | `599b187a` | `completed` | 77.8 % | 3913 ms | fail | 2.0 |
| local | `clinic-book-tamil-01` | `bad_line` | `6d6bb7a7` | `turn_timeout` | 94.4 % | 4648 ms | fail | 2.2 |
| local | `clinic-english-heavy-hinglish-01` | `clean` | `b25181b9` | `completed` | 28.6 % | 3174 ms | fail | 1.8 |
| local | `clinic-english-heavy-hinglish-01` | `phone` | `33dbe151` | `completed` | 31.4 % | 5069 ms | fail | 3.2 |
| local | `clinic-english-heavy-hinglish-01` | `phone_noisy` | `817dbdb6` | `turn_timeout` | n/a | 3576 ms | fail | 2.0 |
| local | `clinic-english-heavy-hinglish-01` | `phone_lossy` | `b5feca18` | `completed` | 28.6 % | 4642 ms | fail | 3.0 |
| local | `clinic-english-heavy-hinglish-01` | `bad_line` | `fca26e2e` | `completed` | 100.0 % | 4130 ms | fail | 2.5 |
| local | `clinic-hindi-numbers-hinglish-01` | `clean` | `74c2ed36` | `completed` | 29.6 % | 3209 ms | fail | 2.5 |
| local | `clinic-hindi-numbers-hinglish-01` | `phone` | `ca50d9cb` | `completed` | 33.3 % | 5850 ms | fail | 2.5 |
| local | `clinic-hindi-numbers-hinglish-01` | `phone_noisy` | `5813d17e` | `completed` | 66.7 % | 7939 ms | fail | 2.5 |
| local | `clinic-hindi-numbers-hinglish-01` | `phone_lossy` | `3d43dae2` | `completed` | 44.4 % | 5968 ms | fail | 2.5 |
| local | `clinic-hindi-numbers-hinglish-01` | `bad_line` | `4e3eb39a` | `completed` | 118.5 % | 6236 ms | fail | 2.0 |

"Left out" is the number of turns that Whisper wrote in Urdu script, which loose WER cannot score (EC-41).

## 4. What the runs show

- **Groq Whisper recognises far more than local `small`.** On a clean line all six scenarios completed on both setups: mean loose WER 22.6 % with Groq and 56.7 % with the local model. The four Hinglish ones alone give 2.5 % and 32.1 %.
- **Kannada is the hardest language for both.** The Kannada booking scored between 50 % and 90 % with Groq and between 85 % and 140 % with the local model, in the calls that completed.
- **The Tamil figures for Groq look better than they are.** The 14.3 % under `phone` and `phone_lossy` leaves out 2 of 4 turns, which Whisper wrote partly in Urdu script. It covers 7 of 18 reference words.
- **Babble stops the agent (EC-25).** 9 of the 12 `phone_noisy` calls ended `turn_timeout`, and 8 of those never reached the caller's first turn.
- **`bad_line` defeats recognition on both setups.** Every loose WER there is above 55 %, whether or not the call completed.
- **Task success: 1 of 60.** The Hindi-numbers call passed under `phone_noisy` with Groq. Seven calls booked a wrong time, date or phone number (5 with Groq, 2 local). The other 52 booked nothing.
- **The agent yields to a barge-in quickly.** In the 8 calls that reached the barge-in, it stopped in 110 to 398 ms.

- **Slow speech-to-text makes the agent interrupt itself.** faster-whisper on this CPU often finishes the second half of a caller's turn after the agent has begun to answer. Pipecat's `TranscriptionUserTurnStartStrategy` reads the late transcript as a new caller turn and cuts the agent's own reply. In the Hindi agent logs of 2026-12-12 this happened 28 times with local speech-to-text and once with Groq. Parakh reports each as a false barge-in, and nearly every local run has some, even under `clean`.
- **No transcript crossed into the next call (EC-93).** On the 30 local calls, no first turn holds words from the call before it.
- **One latency figure is too low.** In local run `817dbdb6` the agent was still speaking its greeting when the caller finished turn 1, so Parakh measured a 27 ms "reply". Scoring was not changed during the comparison.

## 5. Groq use and limits

The 60 runs and the 5 rate-limited ones used 363 agent LLM requests and 343,897 tokens: 172 requests for `groq` and 191 for `local`. The judge used 56,128 tokens.

On 2026-12-12 the free account served 204 agent requests in one evening. On 2026-12-23 it stopped at 100, and the response headers gave 100 requests a day for the agent's model, the judge's model and Whisper, refilled at one every 14 min 24 s. A completed call made 5 to 12 agent requests, 7.4 on average. Five local runs ended `rate_limited` and were run again.

## 6. Run log

- **2026-12-12, `groq`:** batches `6f84a898`, `8df163e3`, `bfc72ad2` (Hinglish), `0687f05e` (Kannada), `00c3e656` (Tamil). In run `4e542b5c` the LLM called a tool that does not exist (`open_call`), Groq rejected it, and the agent never spoke.
- **2026-12-12, `local`:** batches `d670dd1a`, `0034ab8e`, `fb8955da` (Hinglish), `069e0c7c` (Kannada), `0494e103` (Tamil).
- **2026-12-23, `groq`:** batches `3a2084ea`, `31de910c` (Hinglish), `124c4c21` (Kannada), `d187ca70` (Tamil).
- **2026-12-23, `local`:** batch `d7423cdc` ended `rate_limited` on all four runs.
- **2026-12-24, `local`:** `d7423cdc` resumed, four completed. Kannada `0577e3dd`. Tamil `faabc14b` ended `rate_limited` and ran again as `599b187a`. Hinglish `bad_line` batch `81d992af`.
- **2026-12-27, `local`:** Kannada `b4d2d4f4` and Tamil `6d6bb7a7` under `bad_line`; both ended `turn_timeout`.
