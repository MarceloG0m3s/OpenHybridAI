# PR 31 Desktop Responsiveness Collector Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a dependency-free, local-only browser probe and Python collector for measuring visible frame cadence during guarded background inference.

**Architecture:** The `desktop_probe` module serves a static packaged page only on loopback, protecting it with a per-run token and same-origin checks. `desktop_validation` orchestrates baseline, workload, and recovery phases, polls existing OpenHybridAI loopback endpoints, and writes a redacted JSON report. A documentation page explains limits and the owner-run physical procedure.

**Tech Stack:** Python 3.11+ standard library, packaged HTML/JavaScript, existing unittest suite; no new runtime dependencies.

**Spec:** `docs/superpowers/specs/2026-12-06-desktop-responsiveness-validation.md`

## Global Constraints

- Keep the project dependency list empty; use Python's standard library and the existing local API.
- Bind the temporary probe listener to `127.0.0.1` only and use a random per-run token plus origin validation.
- Send only an explicit local inference request to the selected configured runtime/model at `background` priority; never call a backend directly or use cloud fallback.
- Store no prompt or response text, credentials, or uploaded data in the JSON report.
- Preserve unknown telemetry as null and label extrema as sampled observations.
- Never modify OS, driver, display, or runtime settings; require `--confirm-exclusive` and `--confirm-inference`.
- Keep browser timing labeled as a page-side frame/event proxy, not physical input-to-photon latency.
- Do not claim physical validation or set universal pass/fail thresholds before the owner reviews a Bazzite run.

## Review Focus

- Invalid or absent browser token/origin must not let a page read or alter a run; test the collector handler with forged token and origin.
- Hidden/stalled probe pages must mark the run incomplete and must not contribute frames; test visibility transitions and empty frame windows.
- Malformed, missing, or stale API telemetry must remain null or stop before starting/continuing inference; test the required-signal and abort paths.
- API refusal and scheduler uncertainty must stop future inference requests and preserve only sanitized status codes; test refusal handling and report redaction.
- Long-running final inference may cross the requested workload-phase boundary; test that no subsequent requests start and the report records actual elapsed time until the request completes.

---

### Task 1: Browser probe and loopback-only collector server

**Files:**
- Create: `src/openhybridai/desktop_probe.html`
- Create: `src/openhybridai/desktop_probe.py`
- Modify: `pyproject.toml` package-data declaration for `desktop_probe.html`
- Test: `tests/test_desktop_probe.py`

**Interfaces:**
- Produces `ProbeServer(token: str, handler_state: ProbeState)` with `start()`, `url`, and `close()`; `ProbeState` accepts bounded frame/event samples and visibility status.
- The page polls phase state and posts sample batches with the per-run token.

- [ ] **Step 1: Write failing tests** for loopback bind, valid token/same-origin sample acceptance, forged token/origin refusal, bounded batch size, and static page delivery.
- [ ] **Step 2: Run `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_desktop_probe.py' -v`** and confirm failures are caused by the missing collector behavior.
- [ ] **Step 3: Implement the probe page and standard-library HTTP server**; bind to `127.0.0.1`, use an unguessable token, reject unsupported methods/paths and overlarge JSON bodies, and serve no other files.
- [ ] **Step 4: Rerun the focused tests** and confirm acceptance/refusal cases pass.

### Task 2: Metrics, API client, and phase orchestration

**Files:**
- Create: `src/openhybridai/desktop_validation.py`
- Test: `tests/test_desktop_validation.py`

**Interfaces:**
- `percentile(values: list[float], percentile: float) -> float | None` uses nearest-rank percentile and returns `None` for no finite samples.
- `summarize_phase(frames, event_delays, baseline_median_ms) -> dict` reports sample counts, p50/p95/p99 intervals, baseline-relative long gaps, and event-to-next-frame percentiles.
- `run_validation(runtime, model, api_port, output_path, baseline_seconds, load_seconds, recovery_seconds, sample_interval_seconds, *, confirm_exclusive, confirm_inference) -> dict` returns the redacted report.
- A fixed short prompt is used only in-memory; response text is discarded immediately after extracting valid metadata and backend metrics.

- [ ] **Step 1: Write failing tests** for nearest-rank percentiles, null/malformed samples, baseline-relative gap counts, bounded durations/intervals, confirmation requirements, API refusal, scheduler uncertainty, actual phase overrun, and report exclusion of prompt/response fields.
- [ ] **Step 2: Run `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_desktop_validation.py' -v`** and confirm the expected missing behavior.
- [ ] **Step 3: Implement bounded API reads, sequential background inference, phase transitions, sampling, safe cancellation, and JSON report creation.** Use existing endpoints `/v1/system`, `/v1/resources`, `/v1/desktop-guard`, `/v1/scheduler`, and `POST /v1/inference` on `127.0.0.1` only. Do not start a request after the load deadline; allow an already in-flight request to finish and record actual duration.
- [ ] **Step 4: Rerun focused tests** and confirm data remains local, bounded, and redacted.

### Task 3: Command-line entry point and bilingual operator guide

**Files:**
- Modify: `src/openhybridai/desktop_validation.py` command-line parser/main
- Create: `docs/DESKTOP_VALIDATION.md`
- Modify: `README.md` link to the guide
- Modify: `ROADMAP.md` PR 31 status (collector implemented; physical validation pending), in English and Portuguese
- Test: `tests/test_desktop_validation.py` argument parsing and output-path behavior

**Interfaces:**
- Command: `PYTHONPATH=src python3 -m openhybridai.desktop_validation --runtime NAME --model ALIAS --output PATH --confirm-exclusive --confirm-inference`.
- Default phases: 60 seconds baseline, at most 180 seconds of new workload, and 60 seconds recovery; each duration remains bounded and configurable. Sampling interval is bounded to avoid excessive host polling.
- The operator guide explains prerequisites, command use, cancellation, report fields, limitations, and owner-run physical review in English and Portuguese.

- [ ] **Step 1: Write failing parser tests** for required explicit runtime/model/output/consent, bounded phase durations, refusal to overwrite an existing report, and help text explaining local inference.
- [ ] **Step 2: Run `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_desktop_validation.py' -v`** and verify expected failures.
- [ ] **Step 3: Add the command-line entry point and bilingual guide**; update README links and roadmap status without recording unmeasured results.
- [ ] **Step 4: Rerun focused tests.**

### Task 4: Full verification and reviewable PR branch

**Files:**
- Verify: all files in Tasks 1–3

- [ ] Run `PYTHONPATH=src python3 -m unittest discover -s tests -v`; report the actual result without claiming physical validation.
- [ ] Review the full diff for loopback-only networking, no prompt/response retention, no config changes, and bilingual documentation.
- [ ] Create a focused branch/commit and a draft PR; mark physical validation as pending and do not merge.
- [ ] After the owner runs the collector on the reference Bazzite workstation, review the report and update measured results before treating PR 31 as complete.
