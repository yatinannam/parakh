# Parakh docs

| Where | What |
|---|---|
| [`../CLAUDE.md`](../CLAUDE.md) | Project brief and hard constraints. |
| [`../CONTRIBUTING.md`](../CONTRIBUTING.md) | Working rules: the Calibrate clean-room rule, hard constraints, workflow, supply-chain pins. |
| [`../CHANGELOG.md`](../CHANGELOG.md) | What each release contains. |
| [`results/README.md`](results/README.md) | Every published result: the M5 comparison run first, then the earlier milestones. |
| [`how-it-works.md`](how-it-works.md) | How the measurement works: pacer, playback clock, turn-taking, latency, WER, the normaliser. |
| [`scenario-format.md`](scenario-format.md) | A complete scenario file and every field. |
| [`superpowers/specs/2026-11-15-parakh-design.md`](superpowers/specs/2026-11-15-parakh-design.md) | Full design: architecture, components, testing, CI, milestones, edge-case register, decisions. |
| [`superpowers/plans/2026-11-15-m0-foundations.md`](superpowers/plans/2026-11-15-m0-foundations.md) | M0 plan: repo hygiene, tools, CI, Task 1 run. Later milestones add one plan each to [`superpowers/plans/`](superpowers/plans/). |
| [`superpowers/plans/2026-11-16-m1-mvp.md`](superpowers/plans/2026-11-16-m1-mvp.md) | M1 plan: scenario, caller TTS, call driver, latency, script-tolerant WER, report, CLI, clinic test agent. |
| [`superpowers/plans/2026-11-19-m2-degradation.md`](superpowers/plans/2026-11-19-m2-degradation.md) | M2 plan: M1 review fixes first, then the degrader and five presets, the caller line, barge-in and stop latency, batch runs and the comparison page. |
| [`superpowers/plans/2026-11-22-m3a-judge-and-scenarios.md`](superpowers/plans/2026-11-22-m3a-judge-and-scenarios.md) | M3a plan: M2 carry-over, the Hinglish pack, the hardened normaliser, the quota guard and resume, the advisory LLM judge, the live runs. |
| [`superpowers/plans/2026-11-24-m3b-languages-and-real-audio.md`](superpowers/plans/2026-11-24-m3b-languages-and-real-audio.md) | M3b plan: M3a carry-overs, agent language profiles, the Kannada-English and Tamil-English packs and normaliser, the heavy-model lock and local STT, real recordings, the Parler benchmark, the live runs. |
| [`superpowers/plans/2026-12-09-m4-hms-and-e2e.md`](superpowers/plans/2026-12-09-m4-hms-and-e2e.md) | M4 plan: mock HMS, end-state adapter and task success, the agent booking through the HMS, the D12 threshold flags, the e2e workflow, live runs. |
| [`superpowers/plans/2026-12-12-m5-public-release.md`](superpowers/plans/2026-12-12-m5-public-release.md) | M5 plan: the setup summary, the scenario pack archive, screenshots, the comparison run, the release README, the tag. |
| [`research/2026-11-15-calibrate-analysis.md`](research/2026-11-15-calibrate-analysis.md) | Task 1: what Calibrate covers and lacks, the free-model run, and the verdict. |
| [`research/2026-11-15-free-tier-and-platform-notes.md`](research/2026-11-15-free-tier-and-platform-notes.md) | Free-tier limits, data policies, Windows wheel checks, licences. |
| [`research/2026-11-16-pipecat-evals-note.md`](research/2026-11-16-pipecat-evals-note.md) | `pipecat.evals` in Pipecat 1.16: what it does, what it needs from the bot, what it lacks for Parakh, and decision D14. |
| [`research/2026-12-09-parler-benchmark.md`](research/2026-12-09-parler-benchmark.md) | Indic Parler-TTS on the laptop CPU: speed, memory, Groq Whisper intelligibility per language, and the D21 ruling (not adopted). |
| [`research/2026-12-12-calibrate-coverage.md`](research/2026-12-12-calibrate-coverage.md) | Calibrate re-checked for the release: the coverage table, with evidence per row, and what changed since November. |
| [`kg/`](kg/README.md) | Knowledge graph: `graph.yaml` plus Mermaid views. |
| [`runbooks/api-keys.md`](runbooks/api-keys.md) | Creating and checking free API keys (Groq; Gemini as the optional judge fallback; the Hugging Face read token for the Parler benchmark); what to do if a key leaks. |
| [`runbooks/record-real.md`](runbooks/record-real.md) | Real recordings: which scenarios to record, file names, `recordings status` and its clip check, the local-STT agent, `--real`, and what stays on the laptop. |
| [`../tools/parler_bench/README.md`](../tools/parler_bench/README.md) | The Indic Parler-TTS benchmark: its isolated uv project, how to run it, and the adoption thresholds (D21). The result is in [`research/2026-12-09-parler-benchmark.md`](research/2026-12-09-parler-benchmark.md). |
| [`runbooks/calibrate-wsl.md`](runbooks/calibrate-wsl.md) | Running Calibrate's text simulation in WSL on free models; troubleshooting; run log. |
| [`runbooks/run-m1.md`](runbooks/run-m1.md) | M1 real run: start the clinic agent, run the Hinglish scenario, read the report, statuses, Groq budget, troubleshooting, run log. |
| [`runbooks/run-m2.md`](runbooks/run-m2.md) | M2 run: the five presets, batch runs, the comparison page, what the M2 runs showed, Groq requests per run, troubleshooting, run log. |
| [`runbooks/run-m3a.md`](runbooks/run-m3a.md) | M3a run: the 14-scenario Hinglish pack, the judge, resume, measured Groq use, what the runs showed, judge calibration, troubleshooting, run log. |
| [`runbooks/run-m3b.md`](runbooks/run-m3b.md) | M3b run: the Kannada-English and Tamil-English packs, agent profiles, measured Groq use, what the runs showed (EC-92), normaliser feedback, judge spot check and the `judge-v2` trial, real recordings against synthetic runs through local STT, local STT speed, the Parler benchmark (not adopted), troubleshooting, run log. |
| [`runbooks/run-m4.md`](runbooks/run-m4.md) | M4 run: the mock HMS, the agent with `--hms`, task success, the threshold flags, the e2e workflow, the first pack run with the HMS, troubleshooting, run log. |
| [`runbooks/run-m5.md`](runbooks/run-m5.md) | M5 comparison run: setups, how to repeat it, every run, what the runs show, Groq use and limits, run log. |
| [`reviews/2026-11-16-m0-review.md`](reviews/2026-11-16-m0-review.md) | M0 code review: findings fixed, minors deferred, rulings. |
| [`reviews/2026-11-17-m1-review.md`](reviews/2026-11-17-m1-review.md) | M1 review: per-task outcomes, final review fixes, rulings, deferred findings, live-run notes. |
| [`reviews/2026-11-21-m2-review.md`](reviews/2026-11-21-m2-review.md) | M2 review: per-task outcomes, the final review and its fixes, rulings, deferred findings (M3 start and later). |
| [`reviews/2026-11-24-m3a-review.md`](reviews/2026-11-24-m3a-review.md) | M3a review: per-task outcomes, the final review and its fix wave, rulings, deferred findings (M3b start and later). |
| [`reviews/2026-12-08-m3b-review.md`](reviews/2026-12-08-m3b-review.md) | M3b review: per-task outcomes (Parler benchmarked and not adopted), the final review and its fix wave, rulings R1 to R27, deferred findings (before Parler, resolved, later), live-run notes. |
| [`reviews/2026-12-09-m4-review.md`](reviews/2026-12-09-m4-review.md) | M4 review: per-task outcomes, the CI help-test fix, the final review and its fix wave, rulings R1 to R19, the e2e outcome (hosted runs skip; the local smoke run passes, D24), deferred findings, live-run notes. |
| [`reviews/2026-12-24-m5-review.md`](reviews/2026-12-24-m5-review.md) | M5 review: per-task outcomes, the final review and its fix wave, rulings R1 to R10, deferred findings, live-run notes. |
