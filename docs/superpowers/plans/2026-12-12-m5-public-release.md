# M5 Public Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Parakh 0.1.0 is released on GitHub. The release has these parts (spec section 10, M5):
- a README with a verified quick start and screenshots;
- the scenario pack as text only (D9);
- a comparison run of the pack across all five presets on two agent setups, Groq STT and local faster-whisper STT (D13);
- a coverage table against Calibrate;
- a tagged release.

**Architecture:**
- **Setup summary.** A new `parakh summary` command reads many finished reports and aggregates them by agent setup, scenario language and preset. It writes `summary.json` and `summary.md`. The README and the results page take their comparison tables from `summary.md`, so no figure is typed by hand.
- **Scenario pack.** `tools/pack_index.py` generates `scenarios/README.md` from the YAML files, and a test keeps the two in sync. `tools/build_pack.py` writes a deterministic zip with only YAML, Markdown and the licence. That zip is the release asset.
- **Screenshots.** `tools/screenshot.py` drives headless Edge with its own temporary profile. It refuses a page that holds the local home path.
- **Release.** The version becomes 0.1.0, and tests check that the README's commands and relative links resolve. The rest is controller work: the Calibrate re-check, the comparison run, the README restructure, the docs and the tag.

**Tech Stack:** Python 3.11, uv, pydantic v2, Typer, stdlib `zipfile`, `hashlib`, `subprocess` and `tempfile`, Microsoft Edge (headless, already installed on Windows 11), `gh` CLI, WSL2 Ubuntu (Calibrate re-check only).

**Spec:** `docs/superpowers/specs/2026-11-15-parakh-design.md`. The sections are:
- 6.9 (report and comparison) and 6.10 (CLI);
- 7 (layout), 10 (the M5 row) and 15 (documentation conventions);
- D9, D12 and D13;
- the rows of 11: EC-63 and EC-73 (no audio as a release asset), EC-85 and EC-77 (run-to-run variation), EC-91 and EC-93 (local STT).

## Global Constraints

- **Free only, no card.** Stop on HTTP 402 or 429, a `rate_limited` run, or any card or payment prompt.
- **Synthetic data only to remote APIs.** M5 makes no `--real` run. The comparison uses synthetic scenarios.
- **Keys.** Never read, print or paste `.env`. The fresh-clone check passes the file's path to `uv run --env-file` and never opens it.
- **D9 and EC-63.** No caller or agent audio is published. That covers the repository, the release assets, the images and any workflow artifact. The scenario pack ships text, seeds and the build instructions (`parakh tts build`).
- **Published files hold no local data.** No absolute local path or user name appears in committed docs, images, summary files or the release asset.
- **Chrome stays open.** Never close Chrome or any process that Claude did not start. The screenshot tool uses headless Edge with a temporary profile of its own.
- **Memory.** Check free memory before every batch. With under 2 GB free, ask Yatin; Yatin closes programs himself. The local-STT agent needs about 1.2 GB.
- **Carried from M4:**
  - `pipecat-ai==1.16.0`.
  - The judge is advisory and never changes the exit code.
  - `pathlib` everywhere, and paths with spaces in tests.
  - `filterwarnings = ["error"]`.
  - No source file above about 350 lines. `src/parakh/cli.py` (324 lines) is full, so the new command goes in `src/parakh/cli_report.py` (205 lines).
  - Coverage 85 % or more on `parakh.score`, `parakh.judge`, `parakh.budget`, `parakh.caller` and `parakh.degrade`.
  - No emoji. The README is technical and professional (spec 15). Conventional Commits. Push to `main` after each task.
- **Foreground only.** Tests and batches run in the foreground. Only the agent and the HMS servers run in the background. Run the suite in the four foreground chunks, each under 3 minutes:
  1. `uv run pytest -q -p no:cacheprovider tests/unit --ignore=tests/unit/degrade --ignore=tests/unit/agent`
  2. `... tests/unit/degrade tests/unit/agent`
  3. `... tests/integration/test_driver.py`
  4. `... tests/integration/test_cli_run.py tests/integration/test_agent_reconnect.py tests/integration/test_hms_run.py`

  Clear `__pycache__` before the last run. Also run `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run python -m tools.no_emoji` and `uv run python -m tools.kg_render --check`.

**Planning rulings** (Claude's calls under Yatin's standing delegation; Task 8 records them as D25 to D27):
1. **The comparison runs 6 scenarios, not all 26 (D25).** 26 scenarios x 5 presets x 2 setups is 260 runs. At the measured 6,900 agent tokens per run, that is about 1.6 million tokens, or 9 days against the agent model's 200,000 a day. So the comparison set is 6 scenarios: 4 Hinglish and 1 each for Kannada and Tamil. That gives 60 runs and about 340,000 tokens, over two days.
   - The Hinglish four are `clinic-book-hinglish-01` (the baseline), `clinic-bargein-hinglish-01` (barge-in), `clinic-hindi-numbers-hinglish-01` (numbers) and `clinic-english-heavy-hinglish-01` (EC-91).
   - The other two are `clinic-book-kannada-01` and `clinic-book-tamil-01`.
   - Each cell gets one run, with the HMS and the judge on.
   - Both setups run each preset on the same day, back to back (EC-77). Day 1 runs `clean`, `phone` and `phone_noisy`; day 2 runs `phone_lossy` and `bad_line`.
   - One run per cell varies a lot (EC-85), so the write-up compares the means across scenarios, not single cells.
2. **Summary rules (D26):**
   - A setup is the agent's `stt_model` and `llm_model` from `agent_info`. Setups are never pooled.
   - The newest report per (setup, scenario, preset) counts, so a resumed rerun replaces its failed run.
   - Loose WER is the mean over completed runs only. A run that did not complete counts its unreached turns as deletions (spec 6.9).
   - Latency pools every answered turn of every run in the cell.
   - A real-recording report is its own setup (suffix ` [real]`).
   - The summary holds no paths and no transcript text.
3. **The scenario pack is the release asset `parakh-scenarios-<version>.zip` (D27).** It holds `scenarios/**/*.yaml`, `scenarios/README.md`, `seeds/*.yaml` and `LICENSE`, under one top folder. Any other file under `scenarios/` or `seeds/` stops the build. The zip is deterministic, so its sha256 can be published.
4. **Screenshots come from headless Edge (D27).** `tools/screenshot.py` finds Edge, or Chrome when Edge is missing. It runs the browser with a fresh `--user-data-dir` in a temporary directory, so the running Chrome is never touched. The PNGs go in `docs/images/`, each under 400 KB, and they show synthetic runs only.
5. **The Calibrate coverage table is re-checked before it is published.** The 2026-11-15 analysis is a month old. Task 5 re-reads Calibrate at its current default-branch commit in WSL. It is read-only, and no code is copied. The table names that commit and date.
6. **The README is restructured for the release (D27).** It leads with what Parakh measures, one screenshot, the comparison headline and the quick start. The per-milestone result sections move, unchanged, to `docs/results/README.md`. The quick start is checked on a fresh clone of the public repository.
7. **The release is version 0.1.0, and Yatin approves it first.** Pushing the tag and running `gh release create` publish to GitHub and notify watchers. The controller asks Yatin before that step (Task 9). Everything before it is pushed to `main` as usual.

## Review Focus

1. **Stale or mixed reports in the summary.** A resumed batch leaves the failed run and its rerun side by side, and two setups share scenario and preset names. Only the newest report per (setup, scenario, preset) counts, and two setups never share a cell. Tests: Task 1 `test_newest_report_per_cell_wins`, `test_setups_never_pooled`, `test_real_runs_are_their_own_setup`.
2. **Runs that did not complete.** A `turn_timeout` run's WER counts unreached turns as deletions, so it must not enter the mean. A cell with no completed run shows `n/a` and `0/1`, never `0.0 %`. Tests: Task 1 `test_wer_mean_uses_completed_only`, `test_empty_cell_shows_na`.
3. **Local data in published files.** No local path appears in the summary files, a screenshot's page or the pack zip. Tests: Task 1 `test_summary_has_no_paths`, Task 2 `test_pack_contains_only_text`, Task 3 `test_refuses_home_path`.
4. **Audio in the release asset (D9, EC-63).** A `.wav` or `.mp3` left under `scenarios/` stops the pack build with exit 2. Test: Task 2 `test_pack_refuses_audio`.
5. **README drift after the restructure.** Moving sections breaks relative links, and a command renamed since M1 lingers in a code block. Every `parakh` command in a README code block exists, and every relative link in the published Markdown resolves. Tests: Task 4 `test_readme_commands_exist`, `test_doc_links_resolve`.

---

### Task 1: The setup summary (`parakh summary`)

**Files:**
- Create: `src/parakh/report/summary.py`
- Modify: `src/parakh/cli_report.py` (register `summary`)
- Test: `tests/unit/test_summary.py` (new)

**Interfaces:**
- Consumes: `Report`, `load_report` (`parakh.report.model`); `latency_stats`, `TurnLatency` (`parakh.score.latency`); `PRESET_ORDER` (`parakh.degrade.presets`); `make_report` (`tests.fakes`, for tests; vary it with `model_copy(update=...)`).
- Produces, in `parakh.report.summary`:
  - `class SummaryError(Exception)`.
  - `setup_label(report: Report) -> str`. It returns `"<stt_model> / <llm_model>"` from `agent_info`, or `"unknown"` when either is missing. It appends `" [real]"` when `report.real_audio` is set.
  - `collect_reports(paths: list[Path]) -> list[Report]`. It finds every `report.json` under each path, recursively; a path may be a run directory or any parent. A file is read once, even when two given paths overlap. An unreadable or invalid file raises `SummaryError`, naming it.
  - `SummaryCell` (strict pydantic), with these fields:
    - `setup: str`, `language: str`, `preset: str`;
    - `runs: int`, `completed: int`, `statuses: dict[str, int]`;
    - `loose_wer_mean: float | None`;
    - `latency_n: int`, `latency_p50_ms: float | None`, `latency_p95_ms: float | None`, `stop_p50_ms: float | None`;
    - `task_pass: int`, `task_scored: int`;
    - `judge_mean: float | None`;
    - `script_unsupported_turns: int`.
  - `Summary` (strict): `schema_version: Literal[1] = 1`, `created_at: str`, `setups: list[str]`, `cells: list[SummaryCell]`.
  - `summarize(reports: list[Report]) -> Summary`.
  - `render_markdown(summary: Summary) -> str`.
  - `write_summary(summary: Summary, out_dir: Path) -> Path`. It writes `summary.json` and `summary.md` and returns the `.md` path.
- Produces the CLI command `parakh summary PATH... --out DIR`. `--out` is required. It prints the `summary.md` path. It exits 2 on `SummaryError`, and with `no report.json under <paths>` when it finds none.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_summary.py`. Build reports with `make_report(...)`, plus `model_copy(update=...)` for `agent_info`, `language`, `created_at`, `turns`, `task_success`, `judge` and `real_audio`:
  - `test_setup_label`: `{"stt_model": "whisper-large-v3-turbo", "llm_model": "openai/gpt-oss-20b"}` gives `"whisper-large-v3-turbo / openai/gpt-oss-20b"`; `{}` gives `"unknown"`.
  - `test_setups_never_pooled`: one scenario and preset under two `stt_model` values gives two cells with `runs == 1` each.
  - `test_newest_report_per_cell_wins`: the same (setup, scenario, preset) with `created_at` `2026-12-13T09:00:00+00:00` (WER 0.5) and `2026-12-13T10:00:00+00:00` (WER 0.1) gives `runs == 1` and `loose_wer_mean == 0.1`.
  - `test_real_runs_are_their_own_setup`: the same agent_info with `real_audio=True` gives a second setup ending `" [real]"`.
  - `test_wer_mean_uses_completed_only`: a `completed` run at 0.2 and a `turn_timeout` run at 0.9 (two scenarios, one cell) give `loose_wer_mean == 0.2`, `completed == 1`, `runs == 2`, and `statuses == {"completed": 1, "turn_timeout": 1}`.
  - `test_empty_cell_shows_na`: one `turn_timeout` run gives `loose_wer_mean is None`. Its Markdown row holds `0/1` and `n/a` in the WER column.
  - `test_latency_pools_turns`: turn latencies `[1000, 3000]` and `[2000]` in two runs give `latency_n == 3` and `latency_p50_ms == 2000.0`.
  - `test_task_counts`: task results `pass`, `fail`, `error` and `None` give `task_pass == 1` and `task_scored == 2`.
  - `test_cells_sorted`: cells come in setup-label order, then language (`hi-en`, `kn-en`, `ta-en`, then others alphabetically), then `PRESET_ORDER`.
  - `test_summary_has_no_paths`: reports collected from `tmp_path` (a path with a space) give `summary.json` and `summary.md` text that contains neither `str(tmp_path)`, `tmp_path.as_posix()`, `report.html` nor `runs/`.
  - `test_collect_reports_recurses_and_dedupes`: passing a batch directory and one of its run directories finds each report once.
  - `test_unreadable_report_raises`: a `report.json` holding `{` raises `SummaryError` naming the file.
  - `test_summary_cli_writes_files` (Typer `CliRunner`): it exits 0 and writes both files. `test_summary_cli_no_reports_exit_2`: an empty directory exits 2.
- [ ] **Step 2: Run** chunk 1. Expected: FAIL (`parakh.report.summary` not found).
- [ ] **Step 3: Implement.**
  - "Newest" means the largest `created_at` string; ties go to the larger `run_id`. Every report writes UTC ISO 8601 in one format.
  - `loose_wer_mean` is the mean of `metrics.loose_wer` over completed runs whose value is not null.
  - Latency is `latency_stats` over every non-null `turn.latency_ms` in the cell. `stop_p50_ms` is the median of every non-null `turn.barge_in.stop_latency_ms`.
  - `task_scored` counts `pass` and `fail` only. `judge_mean` is the mean of the non-null `report.judge.mean` values.
  - `render_markdown` writes one `### <language>` section per language. Each holds a table with these columns: `Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean`.
  - The cell formats are `3/4`, `12.3 %`, `2811 / 6769 ms`, `362 ms`, `1/4` and `3.4`, with `n/a` for a missing value.
  - The tables end with this fixed note: "Loose WER is the mean over completed runs. Latency pools every answered turn. Each cell uses the newest report per scenario, preset and setup."
- [ ] **Step 4: Run** chunks 1 and 4, pyright and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `feat(report): parakh summary aggregates runs by setup, language and preset`. Push.

---

### Task 2: The scenario pack index and archive

**Files:**
- Create: `tools/pack_index.py`, `tools/build_pack.py`, `scenarios/README.md` (generated)
- Test: `tests/unit/test_pack.py` (new)

**Interfaces:**
- Consumes: `load_scenario` (`parakh.scenario`).
- Produces:
  - `tools.pack_index.render_index(root: Path) -> str`. It renders the pack README from `root/scenarios/**/*.yaml`. Run as `python -m tools.pack_index [--check]`: it writes `scenarios/README.md`, or under `--check` exits 1 when the file differs.
  - `tools.build_pack.PackError(Exception)`.
  - `tools.build_pack.pack_files(root: Path) -> list[Path]`. It returns paths relative to `root`, sorted. It raises `PackError` for any file under `scenarios/` or `seeds/` that is not `.yaml`, and not `scenarios/README.md`.
  - `tools.build_pack.build_pack(root: Path, version: str, out_dir: Path) -> Path`.
  - The command `python -m tools.build_pack --version X.Y.Z [--out dist]`. It prints `wrote <zip> sha256 <hex>`, and exits 2 on `PackError`, a bad version or an index out of sync.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_pack.py`. Build a temporary tree with two scenario YAMLs (copied from `scenarios/hinglish/`), `seeds/clinic_basic.yaml` and `LICENSE`, in a directory whose name has a space:
  - `test_pack_index_in_sync`: `render_index(repo_root)` equals the committed `scenarios/README.md`.
  - `test_index_lists_every_scenario`: the temporary tree's index names both scenario ids, each once.
  - `test_pack_contains_only_text`: the zip names equal `parakh-scenarios-0.1.0/` plus the YAML files, `scenarios/README.md`, `seeds/clinic_basic.yaml` and `LICENSE`. No name holds `str(tmp_path)`.
  - `test_pack_refuses_audio`: `scenarios/hinglish/x.wav` in the tree raises `PackError`, and `main` exits 2.
  - `test_pack_is_deterministic`: two builds into different directories give identical bytes.
  - `test_pack_rejects_bad_version`: `"v0.1"` and `"0.1"` exit 2.
  - `test_pack_from_repo_has_26_scenarios`: a build of the real repository, into `tmp_path`, holds 26 scenario YAMLs.
- [ ] **Step 2: Run** chunk 1. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - **The index** opens with fixed copy:
    - what the pack is (26 synthetic clinic-booking calls; the clock `2026-11-19T10:00:00+05:30`; the seed `seeds/clinic_basic.yaml`);
    - that the text is MIT;
    - that no audio is shipped (D9), and that `uv run parakh tts build scenarios` builds it with edge-tts into `.cache/tts/`;
    - how to run one scenario.

    It then has one table per language (`hi-en`, `kn-en`, `ta-en`), sorted by id, with these columns: `Scenario | Title | Turns | Barge-in | Caller voice`.
  - **The zip** runs `render_index` and compares it with the file first. Entries are sorted and use `ZIP_DEFLATED`, `date_time (1980, 1, 1, 0, 0, 0)` and `external_attr 0o644 << 16`. Bytes are copied as stored.
  - **The version** must match `^\d+\.\d+\.\d+$`.
  - **Run** `uv run python -m tools.pack_index` to create `scenarios/README.md`.
- [ ] **Step 4: Run** chunk 1, pyright and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `feat(pack): scenario pack index and text-only release archive`. Push.

---

### Task 3: The screenshot tool

**Files:**
- Create: `tools/screenshot.py`
- Test: `tests/unit/test_screenshot.py` (new)

**Interfaces:**
- Produces:
  - `find_browser(explicit: Path | None) -> Path | None`. It checks these, in order:
    1. `explicit`;
    2. the `PARAKH_BROWSER` environment variable;
    3. `C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe` and `C:/Program Files/Microsoft/Edge/Application/msedge.exe`;
    4. `shutil.which` for `msedge`, `microsoft-edge`, `chromium`, `chromium-browser`, `google-chrome` and `chrome`.
  - `contains_local_path(html_text: str, home: Path) -> bool`. It is case-insensitive and checks the backslash form, the forward-slash form and the `file:///` URI form of `home`.
  - `build_command(browser: Path, html: Path, out: Path, width: int, height: int, profile_dir: Path) -> list[str]`. It returns `[browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", f"--user-data-dir={profile_dir}", f"--window-size={width},{height}", f"--screenshot={out}", html.resolve().as_uri()]`.
  - `main(argv: list[str] | None = None) -> int`, run as `python -m tools.screenshot HTML OUT [--width 1280] [--height 900] [--browser PATH]`. Each run uses a fresh `tempfile.TemporaryDirectory` as the profile, and the browser has a 60 s timeout. It prints `wrote <out> (<n> KB)`.
  - Exit codes are 0 on success and 2 otherwise. Exit 2 covers a missing browser, a page with a local path (`refused: <html> contains a local path`), a non-zero browser exit, a timeout, and a missing or empty PNG.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_screenshot.py`. Monkeypatch `subprocess.run`; no real browser runs:
  - `test_command_uses_own_profile`: the command holds `--headless=new`, `--user-data-dir=<the given dir>` and the page's `file:` URI, for a page in a directory with a space.
  - `test_refuses_home_path`: a page that holds `str(Path.home())` exits 2, and `subprocess.run` is never called.
  - `test_missing_browser_exit_2`.
  - `test_browser_failure_exit_2`: the fake run returns exit code 1.
  - `test_success_reports_size`: the fake run writes 2048 bytes to the output path, and `main` exits 0 and prints `(2 KB)`.
- [ ] **Step 2: Run** chunk 1. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** chunk 1, pyright and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `feat(tools): headless-browser screenshots with a private profile`. Push.

---

### Task 4: Version 0.1.0 and README guards

**Files:**
- Modify: `pyproject.toml` and `src/parakh/__init__.py` (version `0.1.0`), `uv.lock` (`uv lock`)
- Test: `tests/unit/test_release.py` (new)

**Interfaces:**
- Consumes: `parakh.cli.app` (Typer; `typer.main.get_command(app)` gives the click group and its `commands`).

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_release.py`:
  - `test_version_matches_pyproject`: `parakh.__version__` equals `[project].version` in `pyproject.toml` (`tomllib`), and both equal `"0.1.0"`.
  - `test_readme_commands_exist`: in each fenced code block of `README.md`, every `parakh <word>` after `uv run` names a registered command. When the word is a group (`tts`, `hms`, `heavy`, `recordings`), the next word names one of its commands.
  - `test_doc_links_resolve`: every relative Markdown link target in `README.md`, `CONTRIBUTING.md`, `scenarios/README.md` and `docs/**/*.md` exists. The check strips `#anchor`, and skips `http:`, `https:` and `mailto:` links and anchor-only links. The failure message lists each broken link with its file.
- [ ] **Step 2: Run** chunk 1. Expected: FAIL on the version. Any broken link found today fails too: fix it in the doc, not in the test.
- [ ] **Step 3: Implement.** Bump the version in both files and run `uv lock`. Fix any broken links.
- [ ] **Step 4: Run** all four chunks, pyright and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `chore(release): version 0.1.0 and README guards`. Push.

---

### Task 5: Calibrate re-check (controller-run)

**Files:**
- Create: `docs/research/2026-12-xx-calibrate-coverage.md`

The rules:
- Work in WSL, in a scratch clone under the WSL home directory, never inside the Parakh repository.
- Run the WSL steps as script files through PowerShell.
- Read and grep only. Copy no code into Parakh.

- [ ] **Step 1:** In WSL, run `git clone --depth 1 https://github.com/ARTPARK-SAHAI-ORG/calibrate ~/scratch/calibrate-m5`. Record `git rev-parse HEAD` and the commit date.
- [ ] **Step 2:** Repeat the 2026-11-15 searches over the package: `8000`, `mulaw`, `ulaw`, `g711`, `codec`, `noise`, `snr`, `telephon`, `resampl`, `percentile`, `p95`, `code-mix`, `hinglish`, `transliterat`. Also read the README's feature list. Note each change against the 2026-11-15 analysis.
- [ ] **Step 3: Write the note.**
  - One coverage table, with one row per capability:
    - telephone degradation: band-limit, 8 kHz, mu-law, noise at a set SNR, packet loss;
    - script-tolerant code-mixed WER for external agents;
    - Kannada-English and Tamil-English;
    - deterministic end-state task success;
    - latency distribution and barge-in stop latency;
    - an LLM judge;
    - persona or LLM-driven callers;
    - a voice path on free tiers;
    - Windows install.
  - The columns are Parakh (with the module), Calibrate at `<sha>` (with the path as evidence) and a note.
  - A row where Calibrate now covers a capability says so plainly.
  - Then delete the scratch clone.
- [ ] **Step 4: Commit** `docs(research): Calibrate coverage re-checked for M5`. Push.

---

### Task 6: The comparison run (controller-run, two days)

**Files:**
- Create: `docs/runbooks/run-m5.md`, `docs/results/m5-comparison/summary.json` and `summary.md` (generated)

The rules:
- Never print the keys.
- Stop on 402, 429 or `rate_limited`, and resume on the next UTC day.
- Check free memory before every batch.
- Chrome stays open.
- Each batch has at most 4 runs, so it stays under the 10-minute foreground limit.

The scenarios are the six of ruling 1. The commands use `runs/m5-compare/groq` and `runs/m5-compare/local` as `--runs-dir`.

- [ ] **Step 1: Budget.**
  - Run `uv run parakh budget <the 6 scenarios> --preset all` and record the estimate.
  - Before each day, check that the day's estimate fits the agent model's 200,000 tokens.
- [ ] **Step 2: Start the HMS** with `uv run parakh hms serve`, in the background.
- [ ] **Step 3: Day 1** (`clean`, `phone`, `phone_noisy`). For each setup (`groq`, then `local`) and each profile (`hi`, `kn`, `ta`):
  1. Start the agent: `uv run --group agent python -m agents.clinic_agent --profile <p> --hms http://127.0.0.1:8770`, adding `--stt local` for the local setup.
  2. Run that profile's scenarios one preset at a time: `uv run parakh run <scenarios> --agent ws://127.0.0.1:8765 --hms http://127.0.0.1:8770 --preset <preset> --runs-dir runs/m5-compare/<setup>`.
  3. Stop the agent by its task id before starting the next one. The local agent holds the heavy-model lock.
- [ ] **Step 4: Day 2** (`phone_lossy`, `bad_line`), the same way. Re-run any pair that did not complete with `--resume <batch_dir>` only when it ended `rate_limited` or `timing_unreliable`. Other statuses are findings and stay as recorded.
- [ ] **Step 5: Late transcripts (EC-93).** For each local-setup call, check that turn 1's transcript holds no words from the previous call's last turn. Record any leak, with its run id.
- [ ] **Step 6: Summary.** Run `uv run parakh summary runs/m5-compare --out docs/results/m5-comparison`. Check that each setup has 30 runs, and that `summary.md` holds no local path.
- [ ] **Step 7: Write `docs/runbooks/run-m5.md`:**
  - the scenarios, schedule and commands;
  - the per-run table (setup, scenario, preset, status, loose WER, p50, task, judge mean, run id);
  - the findings, with the summary means and the EC-91 and EC-93 observations;
  - the token and request use, from the agents' usage metrics;
  - a run log.
- [ ] **Step 8: Commit** `docs: M5 comparison run across presets and STT setups`. Push.

---

### Task 7: Screenshots, README and the fresh-clone check (controller-run)

**Files:**
- Create: `docs/images/compare.png`, `docs/images/report.png`, `docs/results/README.md`
- Modify: `README.md`

- [ ] **Step 1: Screenshots.**
  1. Build a comparison page for `clinic-book-hinglish-01` across the five Groq-setup runs: `uv run parakh compare <5 run dirs> --out <scratchpad>/shot`.
  2. Capture it: `uv run python -m tools.screenshot <scratchpad>/shot/compare.html docs/images/compare.png --width 1280 --height 1100`.
  3. Capture the `phone` run's `report.html` as `docs/images/report.png` (`--height 1400`).
  4. Read each PNG to check that it is legible, under 400 KB, and shows no local path.
- [ ] **Step 2: `docs/results/README.md`.**
  - Move the README sections "Results from the first run", "Results under degradation (M2)", "Results from the Hinglish pack (M3a)", "Results from Kannada-English and Tamil-English (M3b)", "Real recordings (M3b)" and "Indic Parler-TTS (not adopted)" here, unchanged except for their relative links.
  - Add the M4 task-success result and the M5 comparison, which includes `summary.md` and links the runbook.
- [ ] **Step 3: README restructure.** The order:
  1. title, badges and the pitch;
  2. `compare.png` with a one-line caption;
  3. what Parakh measures;
  4. the comparison headline, the Hinglish table from `summary.md` with a link to `docs/results/`;
  5. the quick start;
  6. the scenario pack, linking `scenarios/README.md` and the release asset (D9);
  7. presets and barge-in, judge, task success;
  8. the CLI reference, now with `summary`;
  9. how the measurement works, and the architecture;
  10. coverage against Calibrate (the Task 5 table) and `pipecat.evals`;
  11. status (M5 complete), layout, development, documentation, constraints, contributing, licence.

  Keep the README under about 350 lines.
- [ ] **Step 4: Fresh-clone check.**
  1. Clone `https://github.com/yatinannam/parakh` into the scratchpad.
  2. Follow the quick start exactly. Pass the key with `--env-file <main checkout>/.env` on the agent command; never open the file.
  3. Expected: `uv sync`, `parakh version` (0.1.0), `tts build`, `hms serve`, the agent and one `parakh run` all work, and `report.html` opens.
  4. Record each deviation and fix the README.
  5. Stop the processes by their ids, and delete the clone.
- [ ] **Step 5: Run** chunk 1 (`test_readme_commands_exist`, `test_doc_links_resolve`, `test_no_emoji`). Expected: PASS.
- [ ] **Step 6: Commit** `docs: release README with screenshots, quick start and results page`. Push.

---

### Task 8: Docs, knowledge graph, changelog and the M5 review (controller-run)

**Files:**
- Modify: `docs/superpowers/specs/2026-11-15-parakh-design.md`, `docs/README.md`, `docs/kg/graph.yaml` (then `python -m tools.kg_render`)
- Create: `CHANGELOG.md`, `docs/reviews/2026-12-xx-m5-review.md`

- [ ] **Step 1: Spec.**
  - Add an Updated line.
  - Update these sections:
    - 6.9 (the summary);
    - 6.10 (`parakh summary`);
    - 7 (`tools/pack_index.py`, `tools/build_pack.py`, `tools/screenshot.py`, `docs/images/`, `docs/results/`);
    - 10 (M5 met, with figures);
    - 13 (backlog).
  - EC rows: EC-63 (the pack ships text only, as the release asset), EC-73, EC-85, EC-93 (with the Task 6 result).
  - Add D25 (ruling 1), D26 (ruling 2) and D27 (rulings 3, 4, 6 and 7).
- [ ] **Step 2: `CHANGELOG.md`** in the Keep a Changelog format, with one `0.1.0` entry that summarises M0 to M5 in plain sentences. Index it, the results page and the M5 docs in `docs/README.md`.
- [ ] **Step 3: Knowledge graph.**
  - New nodes: `setup_summary`, `scenario_pack`, `screenshot_tool`, `d25`, `d26`, `d27`, `doc_plan_m5`, `doc_runbook_m5`, `doc_review_m5`, `doc_results`, `doc_calibrate_coverage`.
  - Add edges, and update the `m5` milestone node. Regenerate the views.
- [ ] **Step 4: Final review.** A whole-branch review on Opus, from the plan's base commit to HEAD. Then one fix wave, and a scoped re-review on Sonnet.
- [ ] **Step 5: Review doc.** Write it in the M4 review's shape. Then delete the scratch ledger.
- [ ] **Step 6: Commit** `docs: record M5 in the spec, changelog, graph and review`. Push, and check that CI is green.

---

### Task 9: Tag and release (controller-run, needs Yatin's approval)

- [ ] **Step 1:** Build the asset with `uv run python -m tools.build_pack --version 0.1.0 --out dist`, and record its sha256.
- [ ] **Step 2: Ask Yatin** to approve pushing the tag `v0.1.0` and publishing the GitHub release, with the asset and the notes from `CHANGELOG.md`. Wait for the answer.
- [ ] **Step 3:** Run `git tag -a v0.1.0 -m "Parakh 0.1.0"`, then `git push origin v0.1.0`.
- [ ] **Step 4:** Run `gh release create v0.1.0 dist/parakh-scenarios-0.1.0.zip --title "Parakh 0.1.0" --notes-file <the 0.1.0 section of CHANGELOG.md, with the asset's sha256>`.
- [ ] **Step 5:** Check the release page lists the zip and no other asset. Download the zip into the scratchpad, and check that its sha256 matches and it holds no audio.
- [ ] **Step 6:** Update the README status row and the spec's M5 row with the release link. Commit `docs: link the 0.1.0 release`. Push.
