# PR #35 Scheduler and Runtime Monitoring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a read-only GUI view of local inference queue state and configured runtime availability.

**Architecture:** Reuse `GET /v1/scheduler` and `GET /v1/runtimes`; normalize their responses in the browser and render them in a dedicated `#execution` view. Do not add API routes or change scheduler/runtime behavior.

**Tech Stack:** Existing HTML, CSS, JavaScript, Python `unittest`, and the Node VM harness already used by GUI tests; no new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-08-pr35-scheduler-runtime-monitoring-design.md`

## Global Constraints

- Use only same-origin `GET /v1/scheduler` and `GET /v1/runtimes` for this view.
- Missing or malformed scheduler values remain unknown; never coerce them to zero.
- A managed runtime state of `configured` does not mean a process is active.
- Do not add process controls, queue mutation, API write routes, or scheduler behavior changes.
- Do not show prompts, responses, reservation IDs, PCI addresses, or raw API payloads.
- Add no dependencies; preserve mobile and keyboard accessibility.

## Review Focus

- Missing, null, negative, or nonnumeric queue values must not appear healthy or as zero — test in Task 1.
- Managed runtime `configured` must remain distinct from active/resident — test in Task 1 and Task 2.
- Execution uncertainty must be visible without exposing reservations — test in Task 2.
- A failed scheduler or runtime request must leave its data unknown while still rendering the other successful section — test in Task 3.
- The view must issue GET requests only and render safely at narrow widths — test in Task 3 and verify in a mocked browser.

---

### Task 1: Normalize scheduler and runtime monitoring data

**Files:**
- Modify: `src/openhybridai/gui/app.js`
- Create: `tests/test_gui_execution.py`

**Interfaces:**
- Produces `normalizeExecutionStatus(schedulerPayload, runtimePayload)`, returning `{ scheduler, runtimes }`.
- `scheduler` contains `state`, `active`, `pending`, `maxActive`, `maxPending`, `waitSeconds`, `uncertain`, `activeRuntimes`, and `residentRuntimes`.
- Counts and limits must be nonnegative integers; `waitSeconds` must be a finite nonnegative number. Invalid required fields set `scheduler.state` to `"unknown"` and the invalid values to `null`.
- `activeRuntimes` and `residentRuntimes` contain only nonempty strings from valid arrays; invalid optional arrays become empty arrays.
- `runtimes` uses the existing `normalizeRuntimeCatalog` result; it does not reinterpret `configured` as active.

- [ ] **Step 1: Add failing Node-backed normalization tests**

Test `test_valid_snapshot_normalizes_queue_and_runtime_states`, `test_missing_or_malformed_queue_data_stays_unknown`, and `test_optional_runtime_lists_are_filtered_without_reservation_data`. Assert that missing/null/negative/string queue values become `null`, `state` becomes `unknown`, the uncertainty flag is preserved, runtime aliases remain unchanged, and configured managed entries remain configured.

- [ ] **Step 2: Run the focused tests and confirm they fail for the missing normalizer**

Run: `PYTHONPATH=src python3 -m unittest tests.test_gui_execution -v`
Expected: the tests fail because `normalizeExecutionStatus` is not defined.

- [ ] **Step 3: Implement `normalizeExecutionStatus` in `src/openhybridai/gui/app.js`**

Keep this function pure. Read only the allowlisted scheduler fields; never return reservation objects or raw payloads.

- [ ] **Step 4: Run the focused tests and confirm they pass**

Run: `PYTHONPATH=src python3 -m unittest tests.test_gui_execution -v`
Expected: all normalization tests pass.

---

### Task 2: Add the dedicated Execution view

**Files:**
- Modify: `src/openhybridai/gui/index.html`
- Modify: `src/openhybridai/gui/app.js`
- Modify: `src/openhybridai/gui/app.css`
- Modify: `tests/test_gui_assets.py`
- Modify: `tests/test_gui_execution.py`

**Interfaces:**
- Consumes: `normalizeExecutionStatus` from Task 1.
- Produces `renderExecutionStatus(data, root)` and an `#execution` navigation destination.
- The view exposes queue state, uncertainty, runtime availability, and configured-only labels using fixed DOM nodes and `textContent`.

- [ ] **Step 1: Add failing view and navigation assertions**

Test `test_execution_view_is_directly_navigable` for a nav link and section with id `execution`; test `test_execution_view_has_queue_runtime_and_accessible_status_regions` for labelled queue/runtime sections and live status feedback. Add a rendering test that uncertainty is shown and no reservation identifier or raw payload is rendered.

- [ ] **Step 2: Run focused tests and confirm they fail**

Run: `PYTHONPATH=src python3 -m unittest tests.test_gui_assets tests.test_gui_execution -v`
Expected: the new assertions fail because the view, route, and renderer do not exist.

- [ ] **Step 3: Implement markup, hash routing, rendering, and responsive layout**

Add a Portuguese **Execução** link and section. Show active/pending counts, active/pending limits, wait time, an uncertainty notice, and per-runtime availability. Use `Desconhecido` for unknown values and distinguish `configured`, `available`, `unavailable`, and `unknown`. Do not show runtime action buttons.

- [ ] **Step 4: Run focused tests and confirm they pass**

Run: `PYTHONPATH=src python3 -m unittest tests.test_gui_assets tests.test_gui_execution -v`
Expected: all GUI asset and execution rendering tests pass.

---

### Task 3: Connect refresh, document the view, and verify failure behavior

**Files:**
- Modify: `src/openhybridai/gui/app.js`
- Modify: `tests/test_gui_execution.py`
- Modify: `docs/GUI.md`

**Interfaces:**
- Consumes: `renderExecutionStatus` from Task 2 and existing GET endpoints.
- Produces `fetchExecutionStatus()` using `Promise.allSettled` so one failed endpoint does not erase valid data from the other.
- The existing **Atualizar status** action and initial refresh both render a new execution snapshot and timestamp.

- [ ] **Step 1: Add failing request/error tests**

Test `test_scheduler_failure_does_not_hide_runtime_availability`, `test_runtime_failure_does_not_hide_scheduler_counts`, and `test_execution_refresh_uses_only_get_requests`. Assert each failed half stays unknown, the successful half remains visible, and no POST/PUT/DELETE request is made.

- [ ] **Step 2: Run focused tests and confirm they fail**

Run: `PYTHONPATH=src python3 -m unittest tests.test_gui_execution -v`
Expected: the new tests fail because execution refresh is not connected.

- [ ] **Step 3: Connect the read-only requests and refresh lifecycle**

Fetch `/v1/scheduler` and `/v1/runtimes` independently with `Promise.allSettled`; render partial results without converting failures to zero. Keep refresh manual after initial load; add no polling or write requests.

- [ ] **Step 4: Update the bilingual operator guide**

Document the `#execution` view, displayed fields, and the limitation that runtime availability/configuration is not proof of a running process or validated inference.

- [ ] **Step 5: Run focused tests and confirm they pass**

Run: `PYTHONPATH=src python3 -m unittest tests.test_gui_execution -v`
Expected: all new request and partial-failure tests pass.

- [ ] **Step 6: Verify the full change**

Run: `PYTHONPATH=src python3 -m unittest discover -s tests`, `python3 -m compileall -q src tests`, the repository's JavaScript syntax check, `git diff --check`, and the package wheel check. Render the view at desktop and 390 px mobile widths with mocked API data; confirm error, unknown, configured, available, and uncertainty states.
Expected: all tests/checks pass; the view remains read-only and usable at both widths.
