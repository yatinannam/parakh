# Changelog

All notable changes to Parakh are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - Unreleased

The first public release: a test harness for voice agents that serve Indian callers.

### Added

- **Calls in real time.** A scripted synthetic caller talks to any agent that serves Pipecat's protobuf WebSocket protocol. The caller keeps a 20 ms pace, takes turns on a model of the caller's phone speaker, and can cut in at a set point.
- **Five phone-line presets**, from `clean` to `bad_line`: band-limiting, 8 kHz, G.711 mu-law, babble and pink noise at a set signal-to-noise ratio, packet loss and clipping. The same seed always gives the same audio.
- **Script-tolerant recognition scoring** for Hinglish, Kannada-English and Tamil-English: a transcript in Devanagari, Kannada or Tamil script is compared fairly with a Roman reference. Strict word error rate is reported beside it.
- **Latency** per turn (p50, p90, p95, max), barge-in stop latency and false barge-ins.
- **Task success** from the end state of a mock hospital management system (`parakh hms serve`), with a diff of what was booked against what the caller asked for.
- **An advisory LLM judge** on free tiers, with caching, retries, a fallback provider and a quota guard.
- **Reports** as JSON and self-contained HTML, a comparison page across presets, and `parakh summary` across agent setups.
- **Thresholds** for p95 latency, loose word error rate and task success, which set the exit code for use in CI.
- **A scenario pack** of 26 synthetic clinic calls: 14 Hinglish, 6 Kannada-English, 6 Tamil-English. It ships as text, with no audio.
- **Real recordings** of the scripted lines, played only to an agent on the same machine that uses local speech-to-text.
- **A test agent**, the Parakh Clinic receptionist, on Pipecat 1.16 with Groq or local speech-to-text.

### Known limits

- The scripted caller cannot adapt to the agent, so task success is low by design of the test, not only through agent faults.
- Groq's free tier allows about 10 to 12 calls a day with the test agent.
- The hosted end-to-end workflow skips, because edge-tts refuses GitHub's runners.
- Synthetic caller audio is cleaner than real speech.

[0.1.0]: https://github.com/yatinannam/parakh/releases/tag/v0.1.0
