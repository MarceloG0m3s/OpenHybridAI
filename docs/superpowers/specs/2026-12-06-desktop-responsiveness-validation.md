# OpenHybridAI PR 31 — Automated desktop responsiveness validation

## Intent

Provide a repeatable, local-only test for observing desktop rendering behavior while OpenHybridAI runs a guarded background inference on the reference Bazzite workstation. The PR 31 result will be measured on that workstation; this tool must not claim that a test passed before the owner runs and reviews it.

## Goals

- Measure browser animation-frame intervals and page event-to-next-frame timing while a visible probe page is active.
- Collect the existing OpenHybridAI resource and Desktop Guard telemetry during the same test.
- Exercise the normal loopback inference API with an explicitly selected local model at background priority.
- Produce a local JSON report containing system metadata and measurements, but no prompts, inference responses, credentials, or uploads.
- Stop safely when the API refuses work, required telemetry is stale/unavailable, the probe page is hidden, or the user cancels. Cancellation prevents future requests; an already authorized inference is allowed to finish through the API because active inference cannot be preempted.
- Keep the collector dependency-free and bound its HTTP listener to loopback on an ephemeral port.

## Non-goals

- Claim physical input-to-photon latency or compositor presentation timestamps.
- Install software, change kernel/driver/display settings, alter model/runtime configuration, or generate cloud requests.
- Automatically declare a universal pass/fail threshold for different displays and workstations.
- Implement GUI product features or choose the PR 32 framework.

## Approaches considered

1. **Extend resource polling only.** Reuses the existing CPU, RAM, GPU, and Desktop Guard telemetry with minimal code, but it does not measure visible rendering behavior. Rejected for PR 31 because it cannot answer the desktop responsiveness question.
2. **Local browser probe plus existing telemetry and guarded inference.** A small standard-library local collector serves a static page. The page records visible animation-frame intervals and key-event-to-next-frame timing; the collector records resource/guard samples and sends background inference through the current loopback API. Chosen because it measures a visible rendering loop without binding the project to a compositor or adding a Python dependency. Its timing is explicitly a browser-side proxy, not a physical display measurement.
3. **Desktop-environment/compositor instrumentation.** Could provide more direct presentation data, but it would tie validation to KDE/GNOME or another compositor, may require tools or permissions not present, and would add setup to the reference workstation. Deferred.

## Proposed behavior

- Add an opt-in `python -m openhybridai.desktop_validation` command with explicit runtime, authorized model, output path, and `--confirm-exclusive` / `--confirm-inference` flags.
- Bind the temporary probe server to `127.0.0.1` only, use an unguessable per-run token and validate the request origin. Open the probe in the existing default browser; do not install or launch a new browser package.
- Run three phases: 60 seconds idle baseline, up to 180 seconds of sequential background inference while the browser probe remains visible, then 60 seconds of recovery observation. Durations should be configurable within bounded limits.
- During the load phase, send one fixed, non-sensitive local prompt repeatedly through `POST /v1/inference`, using the selected runtime/model and `priority: background`. Do not start a request after the workload deadline. If the current request crosses it, allow that request to finish and record the actual elapsed time. Record only request timing, status, and approved metrics; discard prompt and response bodies.
- Poll the existing resource, Desktop Guard, and scheduler endpoints at a bounded interval. Keep missing readings null and label observed maxima/minima as sampled values.
- In the browser, record `requestAnimationFrame` interval distribution, gaps relative to the measured baseline cadence, page event-to-next-frame timing after a harmless key press, visibility state, and sample counts. Exclude intervals while the page is hidden and stop or mark the run incomplete if the probe is hidden for too long.
- Emit a JSON report with baseline/load/recovery percentiles, sampled CPU/RAM/GPU/temperature observations, inference success/refusal counts, Desktop Guard decisions, runtime/model labels, system metadata, and browser viewport/display scale metadata. Write only to the path explicitly supplied by the operator.
- Compare load and recovery observations to the same-run baseline, without hard-coded universal acceptance thresholds. PR 31 completion requires the owner to review the physical report and record its limitations.

## Safety and limitations

- Require explicit confirmation before sending inference requests and before assuming an exclusive validation session. The current scheduler is process-local and cannot verify external backend clients or other GPU workloads, so exclusivity is an operator attestation, not an automatic guarantee.
- Stop on API refusal, stale/unknown required Desktop Guard data, API scheduler uncertainty, page loss, or failed managed cleanup. Do not treat other-process workloads as detectable by this collector.
- Cancellation stops new work between requests/phases. An in-flight inference cannot be interrupted by the current API and is allowed to finish before the collector exits; the tool must say this clearly when started and document it.
- Use the existing API's normal guard, admission, authorization, and managed-runtime cleanup paths. Do not call Ollama or llama-server directly.
- The browser timings show when the page receives an event and schedules its next animation frame, not when a physical keypress reaches the system, when a frame is scanned out, or when photons are emitted. The test measures one visible browser surface and does not establish universal desktop performance.
- Reports remain on the workstation. The tool must never upload or journal prompts or responses.
- A successful run applies only to the recorded Bazzite/kernel/desktop/display/GPU/driver/runtime combination and test conditions.

## Validation plan

- Unit-test percentile and frame-gap summaries, hidden-page handling, cancellation, bounded sampling, report redaction, and API refusal behavior using fakes.
- Check that the listener accepts loopback only, enforces per-run token/origin checks, and that the fixed inference payload contains no user-supplied prompt text.
- Run the repository's existing Python test suite after implementation.
- Perform one guided physical run on the reference Bazzite workstation; inspect the generated report, verify no prompt/response data, and manually confirm runtime cleanup and unchanged configuration.
- Update the bilingual roadmap/README with measured results only after the owner reviews them.

## Approved decisions

- Treat browser frame and key-event timing as an observational proxy, not physical input-to-photon latency.
- Scope the workload to one explicitly selected runtime. Keep intelligent routing and mixed-engine coverage as separate PR 30 physical validation.
- Keep results observational until the reference workstation run gives evidence for any acceptance threshold.

## PR 32 boundary

PR 32 remains a separate design and implementation step after PR 31's physical result is reviewed. The roadmap approves a GUI foundation that exposes only implemented capabilities; React + TypeScript is still a candidate, not a selected dependency.

## Approved scope

PR 31 exercises one explicitly selected runtime and reports the same-run baseline/load/recovery comparison without a universal pass/fail threshold. Intelligent routing and mixed-engine coverage remain separate physical validation for PR 30 because they require additional candidates and configuration.
