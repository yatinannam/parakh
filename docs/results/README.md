# Results

Every published Parakh result, newest first. All calls are synthetic callers against the clinic test agent in this repository, on one CPU-only laptop against free API tiers, except where a section says otherwise. The figures show what Parakh measures. They are not a benchmark of any provider.

## Comparison run (M5)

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

The [M5 runbook](../runbooks/run-m5.md) lists every run and explains the findings. These tables come from `parakh summary` ([`summary.md`](m5-comparison/summary.md), [`summary.json`](m5-comparison/summary.json)):

### hi-en

| Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean |
|---|---|---|---|---|---|---|---|
| clean | local:faster-whisper-small / openai/gpt-oss-20b | 4/4 | 32.1 % | 4541 / 7744 ms (n=16) | 338 ms | 0/4 | 2.3 |
| clean | whisper-large-v3-turbo / openai/gpt-oss-20b | 4/4 | 2.5 % | 3799 / 6219 ms (n=16) | 110 ms | 0/4 | 3.4 |
| phone | local:faster-whisper-small / openai/gpt-oss-20b | 4/4 | 37.9 % | 5398 / 9061 ms (n=16) | 393 ms | 0/4 | 2.9 |
| phone | whisper-large-v3-turbo / openai/gpt-oss-20b | 3/4 | 6.9 % | 3094 / 5894 ms (n=12) | 398 ms | 0/4 | 2.7 |
| phone_noisy | local:faster-whisper-small / openai/gpt-oss-20b | 1/4 | 66.7 % | 7267 / 8837 ms (n=6) | n/a | 0/4 | 2.2 |
| phone_noisy | whisper-large-v3-turbo / openai/gpt-oss-20b | 2/4 | 90.5 % | 3480 / 8147 ms (n=8) | n/a | 1/4 | 3.8 |
| phone_lossy | local:faster-whisper-small / openai/gpt-oss-20b | 4/4 | 42.4 % | 5849 / 8205 ms (n=16) | 389 ms | 0/4 | 2.7 |
| phone_lossy | whisper-large-v3-turbo / openai/gpt-oss-20b | 3/4 | 17.0 % | 2929 / 5313 ms (n=12) | 391 ms | 0/4 | 3.2 |
| bad_line | local:faster-whisper-small / openai/gpt-oss-20b | 3/4 | 99.5 % | 5235 / 7548 ms (n=14) | 260 ms | 0/4 | 2.4 |
| bad_line | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/4 | 97.1 % | 8706 / 9455 ms (n=7) | 286 ms | 0/4 | 2.2 |

### kn-en

| Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean |
|---|---|---|---|---|---|---|---|
| clean | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 140.0 % | 5573 / 7281 ms (n=4) | n/a | 0/1 | 1.8 |
| clean | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 90.0 % | 3650 / 6160 ms (n=4) | n/a | 0/1 | 2.0 |
| phone | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 100.0 % | 7975 / 9321 ms (n=4) | n/a | 0/1 | 2.2 |
| phone | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 50.0 % | 3956 / 6280 ms (n=4) | n/a | 0/1 | 1.8 |
| phone_noisy | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_noisy | whisper-large-v3-turbo / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_lossy | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 85.0 % | 6542 / 8498 ms (n=4) | n/a | 0/1 | 1.8 |
| phone_lossy | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 60.0 % | 3148 / 5152 ms (n=4) | n/a | 0/1 | 1.5 |
| bad_line | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | 8060 / 9188 ms (n=2) | n/a | 0/1 | 2.2 |
| bad_line | whisper-large-v3-turbo / openai/gpt-oss-20b | 0/1 | n/a | 5239 / 8395 ms (n=2) | n/a | 0/1 | 1.8 |

### ta-en

| Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean |
|---|---|---|---|---|---|---|---|
| clean | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 72.2 % | 6206 / 7379 ms (n=4) | n/a | 0/1 | 3.0 |
| clean | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 35.7 % (1 turn left out) | 4264 / 5822 ms (n=4) | n/a | 0/1 | 2.0 |
| phone | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | 6056 / 6056 ms (n=1) | n/a | 0/1 | 2.5 |
| phone | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 14.3 % (2 turns left out) | 3830 / 5502 ms (n=4) | n/a | 0/1 | 4.0 |
| phone_noisy | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_noisy | whisper-large-v3-turbo / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_lossy | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 77.8 % | 3913 / 7439 ms (n=4) | n/a | 0/1 | 2.0 |
| phone_lossy | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 14.3 % (2 turns left out) | 6482 / 10545 ms (n=4) | n/a | 0/1 | 2.0 |
| bad_line | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | 4648 / 6920 ms (n=2) | n/a | 0/1 | 2.2 |
| bad_line | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 66.7 % | 4610 / 8120 ms (n=4) | n/a | 0/1 | 3.8 |

Loose WER is the mean over completed runs, without the turns transcribed in a script Parakh cannot compare (shown as left out). Latency pools every answered turn, n in all, including turns of runs that did not complete. Stop p50 is the median over barge-in turns where the agent yielded. Task pass counts every run in the cell with an expected booking. Judge mean covers the runs the judge rated. Each cell uses the newest report per scenario, preset and setup.

Left out: 5 runs that did not measure the agent (rate_limited 5).

## Results from the first run

One call to the Pipecat clinic test agent in this repository, scenario `clinic-book-hinglish-01`, preset `clean`. Run `6b5d9138` on 2026-11-17, Parakh `63add5c`.

| Metric | Value |
|---|---|
| Status | `completed`, exit code 0 |
| Caller turns | 4 of 4 played and answered |
| Response latency p50 / p95 | 4808 ms / 6769 ms |
| Strict WER (conversation) | 100.0 % |
| Loose WER (conversation, headline) | 16.7 % |
| Loose CER | 7.6 % |
| Caller send jitter p99 | 19.1 ms (limit 30 ms) |

These numbers come from one run of one scenario on a CPU-only laptop (Intel Core Ultra 5 225U, 16 GB RAM, Windows 11) against free tiers. The agent used Groq `whisper-large-v3-turbo` (language `hi`), Groq `openai/gpt-oss-20b` and edge-tts `en-IN-NeerjaNeural` on Pipecat 1.16.0; the caller voice was edge-tts `hi-IN-SwaraNeural`. They show what Parakh measures. They are not a benchmark of any provider. The agent's own time to first byte per Groq request was 0.1 to 0.6 s, while end-to-end latency per turn was 2.7 to 6.8 s, so most of the latency sat outside the Groq requests.

Strict WER is 100 % because the agent's Whisper writes Hinglish in Devanagari and the references are Roman. Loose WER recovers most of it. Turn 3 in `report.html`:

```
Turn 3  latency 3248 ms, strict WER 140.0%, loose WER 0.0%
Said: Haan, mera number hai nine eight four five, zero one two, three four five.
Reference: haan mera number hai 9845012345
Heard: हाँ, मेरा नमबर है 9845 012 345
Agent replied: आपका फोन नंबर 9845012345 है, सही है?
```

Under strict WER every Devanagari word misses its Roman reference, and Whisper wrote the phone number as three groups, so strict WER is 7 errors over 5 reference words. The normaliser turns the reference into `han mera number hai 9845012345` and the transcript into `han mera namabar hai 9845012345`; `number` and `namabar` match on their consonant skeleton `nmbr`, so loose WER is 0.

WER cannot see whether the call achieved its goal. The caller asked for half past ten ("saadhe das baje"); the agent booked 11:00 and, while reading the right phone number back to the caller, stored a different one (from the agent's tool-call log). The deterministic end-state check, built in M4, catches this. The full run log is in the [M1 runbook](../runbooks/run-m1.md#the-first-real-run-turn-by-turn).

## Results under degradation (M2)

The same clinic agent, run through all five presets in batches of back-to-back calls ([M2 runbook](../runbooks/run-m2.md)). Loose WER and latency p50 for the booking scenario `clinic-book-hinglish-01`, from batch `cb4a98c6` on 2026-11-21 (Parakh `35afb4a`), with the `clean` baseline from batch `7eb38dc8`, where that preset completed:

| Preset | Status | Loose WER | Latency p50 |
|---|---|---|---|
| `clean` (batch `7eb38dc8`) | `completed` | 16.7 % | 4196 ms |
| `phone` | `completed` | 20.0 % | 2811 ms |
| `phone_noisy` | `turn_timeout`, no caller turn reached | n/a | n/a |
| `phone_lossy` | `completed` | 30.0 % | 3200 ms |
| `bad_line` | `completed` | 100.0 % | 2878 ms |

- **Narrowband audio costs little; loss costs more; a bad line breaks recognition.** `phone` and `phone_lossy` keep loose WER at 20 to 30 %. Under `bad_line` the agent's Groq Whisper returns Devanagari that has little to do with the caller (loose WER 100.0 % and 103.3 % in the two batches), while latency stays near clean: the agent answers fast and wrongly.
- **Babble stops this agent.** Under `phone_noisy` its Silero VAD takes the babble for speech within about 0.5 s of connecting, interrupts its own greeting and never decides the caller has finished. All three `phone_noisy` runs ended `turn_timeout` with one false barge-in each. Parakh reports this as a finding about the agent's turn detection, not as a harness fault.
- **Barge-in works.** In `clinic-bargein-hinglish-01` (batch `e4935d41`) the caller cut in 1200 ms into the agent's reply. The agent stopped in 362 ms on `clean` and 419 ms on `phone`, both through Pipecat's interruption frame, with no false barge-ins; loose WER was 10.0 % and 3.3 %.
- **Variation between runs is large.** The same preset completed in one batch and timed out in the next, once on an empty LLM reply and once on a reply that needed two tool calls and took about 9 s. Compare batches, not single runs. Seven runs used 54 STT and 63 LLM requests, with no rate-limit error.

These numbers come from one agent on one laptop against free tiers; they show what Parakh measures and are not a benchmark of any provider.

## Results from the Hinglish pack (M3a)

All 14 scenarios of [`scenarios/hinglish/`](../../scenarios/hinglish/) ran against the same clinic agent under `clean`, with the advisory judge on, on 2026-11-23. The [M3a runbook](../runbooks/run-m3a.md) has the per-run table, the calibration and the run log.

| Measure | Value |
|---|---|
| Scenarios completed under `clean` | 14 of 14 |
| Mean loose WER | 6.3 % rescored with the final normaliser (range 0 to 21 %); 10.9 % as run |
| Strict WER | about 100 %, except the Devanagari scenario (9.5 %) and the English-heavy one (42.9 %) |
| Judge task progress (1 to 5) | 1 or 2 on 12 of 14 calls; 5 only on the Devanagari scenario |
| Under `phone` (4 scenarios) | Devanagari 9.5 %, Hindi numbers 7.4 %, unknown doctor 6.9 %, English-heavy 80.0 % |
| Agent LLM use | 811 tokens per request (88,430 tokens over 109 requests) |
| Judge use | 20 judged runs, 21,319 tokens, 1 attempt each, no fallback |
| HTTP 429 or 402 | none |

The two WER figures differ because the final normaliser has rules learned from these transcripts, and the slow-caller scenario had its references fixed after the run. The 6.3 % figure uses both, so it is optimistic for these exact transcripts; the 10.9 % figure is what the normaliser of the time scored.

- **Recognition is not the weak part; the agent's handling is.** Loose WER is low, yet the agent rarely finishes a booking correctly. Whisper writes `साढ़े` as `साधे`, and the agent's LLM books "साधे 11" as 11:00 instead of 11:30. Whisper also splits, drops or repeats phone digits, and the agent then asks again until the call ends. It books without reading the details back in 12 of 14 calls. WER alone cannot show this; the judge's flags `wrong_details`, `repeated_question` and `no_confirmation` do.
- **The caller can talk over the agent.** The agent's TTS splits a reply at `डॉ.` and the next sentence takes over 800 ms to synthesise, so the 800 ms end-of-turn rule fires mid-reply (EC-88).
- **An English-heavy caller breaks on a phone line.** With Whisper language `hi`, band-limited English comes back as Devanagari phonetics, and loose WER under `phone` is 80.0 % (EC-91).
- **The agent's reset works.** A `phone_lossy` call right after a `phone_noisy` call had a clean first turn and no false barge-in (EC-84).
- **The judge agrees with a hand check.** On 10 calls it was within 1 point of the controller's own scores on every item, and never lowered language match for a Hinglish reply. Yatin left the calibration check to Claude's recommendation, and the table was accepted on 2026-12-09. A re-ask that day moved single scores by up to 2 points, so compare runs on mean scores, not on one call.

These numbers come from one agent on one laptop against free tiers. They show what Parakh measures and are not a benchmark of any provider.

## Results from Kannada-English and Tamil-English (M3b)

The packs [`scenarios/kannada_en/`](../../scenarios/kannada_en/) and [`scenarios/tamil_en/`](../../scenarios/tamil_en/) have six scenarios each. They ran under `clean` on 2026-11-25 against the clinic agent with the matching language profile ([M3b runbook](../runbooks/run-m3b.md)).

| Measure | Kannada-English | Tamil-English |
|---|---|---|
| Scenarios completed | 6 of 6, one after a re-run | 6 of 6, one after a re-run |
| Mean loose WER, rescored with the final normaliser | 51.7 % (58.0 % as run) | 43.8 % (49.8 % as run) |
| English-heavy caller | 13.8 % | 22.2 % |
| Turns left out because Whisper wrote them in Urdu or Arabic script | 2 of 24 | 7 of 24 |
| Agent LLM use | 44 requests, 36,707 tokens | 47 requests, 43,119 tokens |

- **Recognition is the bottleneck.** The Hinglish pack scored 6.3 %. Word alignment shows that most Kannada and Tamil errors are words Whisper misheard ("Allah Allah, hat again Allah" for "illa illa, hattu gante alla"), not spellings the normaliser missed.
- **Script drift silenced the agent.** Whisper wrote some goodbyes in Urdu script, the agent's LLM replied in that script, and the Kannada and Tamil voices cannot read it, so the agent went silent (EC-92). A prompt rule now keeps replies in the scripts the voice reads; both affected scenarios then completed.
- **The Tamil figure covers fewer turns.** Turns in Urdu or Arabic script are left out of loose WER and listed in the report, so compare the packs together with that count.
- **The judge's rubric needs a Kannada and Tamil sentence.** In a spot check of 8 calls it marked down a Tamil reply in the caller's own language, and scored English replies to callers who used English words below its own rubric. A `judge-v2` rubric that extended the Hinglish sentence to Kannada and Tamil was tried on 2026-12-09 and not adopted: it scored those 8 calls no closer to the hand check.

## Real recordings (M3b)

Synthetic caller audio is cleaner than real speech, so Parakh can also play your own voice reading the scripted lines ([`record-real.md`](../runbooks/record-real.md)). Save one file per turn as `data/real/<scenario_id>/turn-01.m4a` (any format ffmpeg reads), check the clips, start the agent with local speech recognition, and run with `--real`:

```
uv run parakh recordings status scenarios/hinglish/clinic-book-hinglish-01.yaml
uv run --group agent python -m agents.clinic_agent --profile hi --stt local --port 8765
uv run parakh run scenarios/hinglish/clinic-book-hinglish-01.yaml --agent ws://127.0.0.1:8765 --real
```

The audio never leaves the machine:
- `--real` accepts only an agent URL on `127.0.0.1`, `localhost` or `::1`. It refuses redirects and checks that the connected peer is a loopback address.
- Parakh sends silence until the agent reports a local speech-to-text model (`stt_model` starting `local:`). An agent that reports another model, or none within 5 s, ends the run `real_data_refused` (exit 2) before any recorded frame is sent.
- The judge is skipped, and `data/real/` and `runs/` are gitignored.
- The agent's own LLM (Groq, for the clinic agent) still receives the text transcript of what you said. Record only the scripted line, in a room with no other voices.
- Never run `--real` through a port forward, which makes a remote agent look local.

The author recorded 4 Hinglish scenarios (16 clips) on 2026-11-26. All 8 runs, under `clean` and `phone`, completed through the local-STT agent, with no Groq speech-to-text request in the agent logs. Through the same agent, real speech scored 61.3 % mean loose WER against 33.8 % for the synthetic caller. The local `small` model is itself far weaker than Groq's Whisper, so these figures measure it as much as the speech.

## Indic Parler-TTS (not adopted)

edge-tts is the only caller voice engine so far, and its audio terms are unclear, so the public scenario pack ships text, not audio. [Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts) (Apache-2.0) could supply publishable audio and an offline fallback. [`tools/parler_bench/`](../../tools/parler_bench/README.md) benchmarks it on the CPU in its own uv project, so torch never enters Parakh's lock or CI. Parler is adopted only if it reaches a real-time factor of 10 or less, a peak memory of 6 GB or less, and a loose WER of 25 % or less in each of Hindi, Kannada and Tamil when Groq Whisper transcribes its clips (D21). The model is gated with automatic approval, so it needs a free Hugging Face read token (`HF_TOKEN`, see the [API keys runbook](../runbooks/api-keys.md)). The benchmark ran on 2026-12-09, and Parler was not adopted. Speed (a real-time factor of 5.05) and memory (4.2 GB at peak) pass, and so do Hindi (12.5 %) and Tamil (21 %), but Kannada scores 39 % loose WER ([research note](../research/2026-12-09-parler-benchmark.md)). edge-tts stays the only synthetic engine, so the pack still ships text, not audio.

## Task success (M4)

The judge rates a call, but only the end state shows whether the booking happened. With `--hms`, Parakh resets a mock HMS before each call and compares its final state with the scenario's `expect` (doctor, date, time and phone, normalised) after it. The result is `pass`, `fail` or `error`, with a diff of `missing:`, `closest:` and `extra:` lines, and it appears in `report.json`, `report.html` and the comparison page. Only the final state counts, so a booking that is cancelled and rebooked passes. Without `--hms`, task success is not scored.

First pack run (2026-12-09, 14 Hinglish scenarios under `clean`): task success **1 of 14**, and only the Devanagari scenario passed. Five calls booked a wrong slot, a wrong date or a phone number the caller never gave, and in 8 calls nothing was booked. The scripted caller cannot adapt to the agent, so a low rate is the ceiling of a fixed script, not a harness fault. See the [M4 runbook](../runbooks/run-m4.md).
