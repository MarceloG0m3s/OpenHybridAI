# Model Setup and Onboarding Implementation Plan

> **For agentic workers:** Use this plan to implement one phase at a time in the current feature branch.

**Goal:** Add secure API setup and guided installation of free local models selected for the user's available GPUs.

**Architecture:** The API credential remains server-side and the browser receives only a configured/unconfigured status. A curated Ollama catalog will combine model metadata with runtime inventory and GPU telemetry; downloads require a user action and update the allowlist only on success.

**Tech Stack:** Existing Python loopback HTTP API, vanilla JavaScript/CSS GUI, Ollama HTTP API, current GPU inventory and resource telemetry.

**Spec:** `docs/superpowers/specs/2026-12-06-model-setup-onboarding.md`

## Global Constraints

- NVIDIA integration uses only its hosted free endpoint; no paid provider or partner fallback.
- Never send a prompt to NVIDIA without per-request confirmation.
- Never return or persist an API key in browser storage.
- Never download a model without an explicit user action and confirmation.
- Compatibility is advisory until the final physical GPU validation phase.
- Keep automatic inference local-only.

## Review Focus

- API keys must not appear in responses, page storage, or logs.
- A failed or malformed key save must not replace a working key.
- Model recommendations must handle unknown VRAM without claiming compatibility.
- Downloads must accept only curated model/runtime pairs, never arbitrary shell input.
- A failed download must not authorize a model alias.

---

### Phase 1: NVIDIA API setup

**Files:** `src/openhybridai/nvidia_api.py`, `src/openhybridai/api.py`, GUI HTML/JS/CSS, bilingual setup documentation.

- Add a masked API-key form and configured status.
- Save/replace/remove the key in a private server-side file atomically.
- Keep NVIDIA prompt confirmation separate from key setup.
- Expose only boolean status to the browser.

### Phase 2: Local model catalog and downloads

**Files:** new catalog/pull module, `src/openhybridai/api.py`, GUI HTML/JS/CSS, bilingual setup documentation.

- Add a curated free Ollama model catalog with exact model aliases, sizes, supported runtimes, and conservative VRAM estimates.
- Combine catalog data with runtime availability and GPU telemetry to label recommended, possible, unavailable, or unknown.
- Provide explicit download confirmation, bounded progress/status polling, and per-runtime serialization.
- Update the selected runtime allowlist only after a completed pull.

### Phase 3: Physical GPU validation

- Verify AMD/ROCm and NVIDIA/CUDA inventory, download, placement, inference response, and resource behavior on the reference workstation.
- Adjust compatibility estimates from measurements; do not generalize one workstation's result to all GPUs.
