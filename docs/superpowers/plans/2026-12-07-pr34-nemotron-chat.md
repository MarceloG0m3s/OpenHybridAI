# PR 34: Nemotron Chat Implementation Plan

> **For agentic workers:** Execute this plan in the current feature branch, one phase at a time.

**Goal:** Add local Nemotron Bolt chat and explicitly confirmed free NVIDIA Nemotron Ultra API chat to the existing desktop GUI.

**Architecture:** Keep the credential and NVIDIA HTTP client in the local API process. Route Bolt only to the AMD Ollama runtime and remote Ultra only after per-request confirmation; preserve the existing local-only automatic route. Keep the GUI in HTML/CSS/JavaScript.

**Tech Stack:** Python standard library, existing loopback HTTP API, Ollama, HTML/CSS/JavaScript.

**Spec:** `docs/superpowers/specs/2026-12-06-nemotron-bolt-ultra-design.md`

## Global Constraints

- Use the NVIDIA free endpoint only; no paid partner endpoint or cloud fallback.
- Keep `NVIDIA_API_KEY` server-side, never return it to browser code, and do not log prompts or responses.
- Require explicit confirmation for every remote submission.
- Keep Bolt on local AMD Ollama with bounded 8,192-token context and 512-token output.
- Do not add catalog/download flows, model discovery estimates, React migration, history, or streaming to this PR.

## Review Focus

- Missing, malformed, or insecurely stored API keys must never reach a request or response.
- Unconfirmed remote prompts and all unsupported providers must be rejected before network access.
- NVIDIA HTTP errors, malformed JSON, oversized bodies, and blank answers must map to fixed safe errors without retries.
- Bolt selection must reject NVIDIA, automatic, and managed-runtime routes.
- Local automatic routing must remain local-only and its priority must survive page refresh without storing prompts.

## Tasks

- [ ] Remove catalog-only endpoints, downloads, and UI from the Nemotron PR while preserving the catalog work for its later PR.
- [ ] Add focused tests for key storage/permissions, provider request/response/error behavior, API authorization, Bolt routing, and GUI selection/confirmation.
- [ ] Update bilingual Nemotron documentation and roadmap without claiming an unrun hosted API test.
- [ ] Run the focused and full test suites, Python compilation, package check, and diff review.
- [ ] Commit and open a draft PR against the current `main`; do not merge.
