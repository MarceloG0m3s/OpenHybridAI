# PR 33 Hardware Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a responsive, read-only hardware dashboard to the existing local GUI using the API's current inventory and telemetry routes.

**Architecture:** Keep the current HTML/CSS/JavaScript frontend and Python API. Add a hash-navigated Hardware view and a client-side presentation model for `GET /v1/system` and `GET /v1/resources`; render inventory and live metrics independently so one failed request does not hide the other section. Use text-only DOM insertion and fixed error copy.

**Tech Stack:** Python standard library, `unittest`, packaged HTML/CSS/JavaScript; no runtime or build dependencies.

**Spec:** `docs/superpowers/specs/2026-12-06-pr33-hardware-dashboard-design.md`

## Global Constraints

- Keep the application loopback-only and preserve the current exact Host check, Origin rejection, and CSP.
- Use same-origin `GET /v1/system` and `GET /v1/resources` only.
- Never convert missing telemetry into zero or represent detection as validated inference.
- Do not expose `system.tools` executable paths or raw backend error text in the GUI.
- Do not add inference, runtime mutation, cloud/Nemotron calls, external assets, API routes, or dependencies.
- Render API values as text and retain partial successful data if one endpoint fails.

## Review Focus

- Missing/null/invalid values: display unknown, not zero; cover CPU, memory, and GPU telemetry normalization.
- One endpoint fails: keep the other section populated and show fixed error text only for the failed section.
- GPU identity exists but metrics are absent: retain the device card with unavailable telemetry and no inference claim.
- API values include markup or local paths: render as inert text and do not display tool paths.
- Empty system/GPU collections and partial metrics: show explicit empty/partial states.

---

### Task 1: API and GUI hardware data contracts

**Files:**
- Modify: `tests/test_api.py`
- Create: `tests/test_gui_hardware.py`

**Interfaces:**
- Existing API routes: `/v1/system` returns `SystemInfo.to_dict()`; `/v1/resources` returns timestamped CPU, memory, and GPU readings.
- GUI contract: same-origin GETs only; normalize shape-checked data into display-safe values; no API mutation.

- [ ] Add API tests confirming the existing hardware/resource GET routes return their expected fields and preserve trusted Host/Origin behavior.
- [ ] Add failing GUI contract tests for the exact route set, no external URL/write/inference request, no `innerHTML`, fixed errors, and hardware navigation.
- [ ] Add failing normalization tests for missing/null values, partial per-GPU telemetry, empty GPU lists, and tool path exclusion.
- [ ] Run focused API and GUI tests and confirm expected failures for the missing view/normalizer behavior.
- [ ] Commit tests as `test: define PR33 hardware dashboard contract`.

### Task 2: Hardware dashboard view and independent refresh

**Files:**
- Modify: `src/openhybridai/gui/index.html`
- Modify: `src/openhybridai/gui/app.css`
- Modify: `src/openhybridai/gui/app.js`
- Modify: `tests/test_gui_hardware.py`

**Interfaces:**
- Add `normalizeHardware(payload)` and `normalizeResources(payload)` to return validated presentation data without raw error strings or tool paths.
- Add a `#hardware` view and `GET /v1/system`, `GET /v1/resources`; update the two sections independently on initial load and refresh.
- Preserve existing Overview and Local models behavior.

- [ ] Implement the failing normalizers and focused renderer contract with text-only DOM insertion.
- [ ] Implement semantic hardware summary cards, GPU identity cards, partial/unknown telemetry labels, fixed section errors, and last-checked time.
- [ ] Add responsive styling with visible focus and no external assets.
- [ ] Rerun focused tests and the existing GUI/API tests; inspect all requested paths and rendered fields.
- [ ] Commit the view as `feat: add read-only hardware dashboard`.

### Task 3: Documentation and integrated verification

**Files:**
- Modify: `README.md`
- Modify: `ROADMAP.md`
- Modify: `docs/GUI.md`
- Modify: `docs/MVP_SCOPE.md`

- [ ] Update the PR #33 roadmap status and bilingual GUI guide; keep the later local inference, Nemotron, then React + TypeScript order.
- [ ] Reconcile MVP GUI wording with the now-implemented GUI without claiming hardware-specific reference validation.
- [ ] Run `PYTHONPATH=src python3 -m unittest discover -s tests -q` and `python3 -m compileall -q src tests`.
- [ ] Build a wheel without dependencies and confirm all GUI assets are packaged.
- [ ] Review the complete diff for read-only same-origin behavior, data privacy, accurate unknown/partial states, and retained security boundaries.
- [ ] Open PR #33 as a draft; do not merge until requested.
