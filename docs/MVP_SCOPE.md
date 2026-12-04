# OpenHybridAI MVP Scope / Escopo do MVP

**Release target / Versão-alvo:** 0.1.0-alpha  
**Status / Estado:** Approved scope; implementation in progress / Escopo aprovado; implementação em andamento

---

# English

## 1. MVP objective

Deliver the smallest usable local-first foundation for a Linux AI workstation. The first release must discover the host without changing it, report backend capability states honestly, execute inference through a local runtime, and expose inspectable operational status.

## 2. Included scope

- Read-only discovery of operating system, CPU, memory, GPUs, drivers, and relevant runtime tools.
- Capability reporting that distinguishes detected, available, and validated states.
- One local inference runtime adapter, initially Ollama, subject to validation on the reference workstation.
- Workload metadata and conservative foreground/background prioritization.
- A local-only execution policy. Cloud execution is disabled and unsupported in this MVP.
- A loopback-only local HTTP API and command-line interface.
- Persistent application configuration, SQLite operational events, and inspectable diagnostics.
- Configurable application state and AI asset locations.

## 3. Explicit non-goals

- Cloud providers, paid execution, or automatic remote fallback.
- Remote access or network exposure of the local API.
- Shared VRAM, automatic model sharding, or cooperative execution across AMD and NVIDIA GPUs.
- Automatic driver installation, kernel changes, overclocking, formatting, partitioning, or destructive storage operations.
- A graphical interface, agent automation, ComfyUI, Whisper, n8n, or other optional integrations.
- Claims of hardware compatibility without reproducible validation.

## 4. Storage and optional external disk

The application must not depend on a particular disk device name or require a dedicated backup disk to build, run, or test the MVP.

Default paths use per-user Linux directories. Configuration, persistent state, and AI assets must be configurable independently. If a separate data volume is added later, its mount and target paths can be configured without changing the application architecture.

The MVP does not implement backup or restore automation. A dedicated backup disk can be introduced at any stage as a separate optional backup target, but that will require a later, explicit backup/restore implementation and validation. The application must never format a disk, repartition storage, or move user data automatically. The absence of that disk does not block MVP development.

### Storage Guard configuration

On Linux, configure required filesystem identities in the process environment (not in a file on a potentially unavailable disk). Example with illustrative UUIDs:

```sh
export OPENHYBRIDAI_CONFIG_DIR=/mnt/project-state/configs
export OPENHYBRIDAI_STATE_DIR=/mnt/project-state/state
export OPENHYBRIDAI_ASSETS_DIR=/mnt/project-assets
export OPENHYBRIDAI_STORAGE_GUARDS='{"config":{"mountpoint":"/mnt/project-state","uuid":"REPLACE-WITH-STATE-UUID"},"state":{"mountpoint":"/mnt/project-state","uuid":"REPLACE-WITH-STATE-UUID"},"assets":{"mountpoint":"/mnt/project-assets","uuid":"REPLACE-WITH-ASSETS-UUID"}}'
PYTHONPATH=src python3 -m openhybridai storage status
```

Replace the examples with local mount paths and filesystem UUIDs. Keep this environment in a trusted local startup configuration outside the guarded volumes. The default home-based installation needs no separate disk; locations outside the user home require explicit mount identities. For separately mounted locations inside the home, also specify a guard. The guard uses Linux util-linux `findmnt`, checks exact mountpoints, UUIDs, nested mounts, read-only status and access permissions, and blocks unsafe operations. A status check is read-only and exits nonzero when blocked. Service startup, inference and SQLite access recheck the configured requirements. Missing or mismatched mounts are never automatically mounted or replaced with a fallback. The optional backup disk is not a required role.

Limitations: checks are point-in-time, not a guarantee against sudden device failure or unmount between a check and I/O. This does not guard direct Podman/Ollama invocations or arbitrary host writes; runtime deployment needs its own mount dependencies. It is not a backup system or a SMART health monitor. Do not omit the local startup environment when launching the project.

### Local inference security

Use a trusted loopback Ollama service with cloud disabled. In the local config.json, explicitly authorize installed GGUF models, for example:

```json
{"ollama":{"base_url":"http://127.0.0.1:11434","allowed_models":["qwen3:4b-instruct-2507-q4_K_M"]}}
```

The default allowlist is empty. Only explicit simple name:tag entries are supported. Direct literal loopback HTTP connections bypass proxies and never follow redirects. Model listing and metadata are checked before sending prompts, and completed matching nonempty responses are required for historical endpoint/version validation. Use --prompt-stdin rather than --prompt for sensitive text (avoid embedding secrets in shell history). The API accepts only numeric loopback Host headers, rejects browser Origin headers and non-JSON inference, limits active handlers to eight and concurrent inference to one per API process. Excess connections can be closed. Metadata requests use a five-second socket timeout; generation uses 300 seconds, not an absolute wall-clock deadline.

Limitations: trust the local service and its configuration; model names and metadata do not cryptographically authenticate model weights, and model replacement between checks is possible. This is not an outbound network sandbox, authentication system, or global scheduler. Direct Ollama access and other CLI processes are outside the API concurrency limit. Historical validation does not attest GPU execution or current hardware identity, and can become stale after runtime replacement at the same endpoint/version. No new host changes are required by this patch.

### Multiple local runtimes

The legacy single-runtime Ollama configuration remains supported. To configure multiple independent services, replace the ollama section with a named mapping and an explicit default, for example:

```json
{
  "ollama": {
    "default_runtime": "nvidia",
    "runtimes": {
      "nvidia": {"base_url": "http://127.0.0.1:11434", "allowed_models": ["qwen3:4b-instruct-2507-q4_K_M"]},
      "amd": {"base_url": "http://127.0.0.1:11435", "allowed_models": ["qwen3:4b-instruct-2507-q4_K_M"]}
    }
  }
}
```

Use `ollama runtimes` to probe all configured services and `ollama status --runtime amd`, `ollama models --runtime amd` or `ollama run --runtime amd --model qwen3:4b-instruct-2507-q4_K_M --prompt-stdin` to select one. Omitting the selector uses the configured default; an invalid or unavailable selection never falls back. The API exposes GET /v1/runtimes and GET /v1/runtimes/ollama/{name}; POST /v1/inference accepts an optional runtime identifier. The existing GET /v1/runtimes/ollama selects the default.

Each endpoint has an independent allowlist and historical validation keyed by endpoint/version. Named capabilities use runtime:ollama:{name}; the legacy capability name is unchanged for single-runtime configuration. A runtime name is a trusted operator label, not GPU identity attestation. Runtime probes are sequential; an unavailable service does not prevent reporting others. The API retains the existing single-inference limit per process across all runtimes. Automatic routing, GPU scheduling, cross-process limits, shared VRAM and desktop protection are not implemented by this change.

### Hardware resource monitoring

Use `resources status` for a fresh JSON snapshot, or `resources watch --samples 20 --interval 1` for bounded JSON lines. The local API also exposes GET /v1/resources. These read-only diagnostics do not require storage readiness, although API startup still requires it. No telemetry is automatically persisted.

CPU utilization is estimated from aggregate /proc/stat counter deltas over a short interval; RAM and swap use /proc/meminfo. AMD amdgpu uses PCI sysfs and labeled hwmon sensors; NVIDIA uses nvidia-smi with a three-second subprocess timeout and PCI-address matching. Memory is in bytes, temperature in degrees Celsius, power in watts and utilization in percent. AMD power1_average is preferred to power1_input; NVIDIA power.draw follows driver semantics. Missing, unsupported or invalid metrics are null, not zero. Partial results are expected (e.g. NVIDIA hotspot and memory temperature are not queried).

Snapshots are sequential, not atomic; timestamps delimit the collection, and watch sleeps between samples rather than promising an exact cadence. Polling may wake devices. GPU activity alone does not identify which process used it. No automatic GPU assignment, temperature cutoff, scheduling, tuning or Desktop Guard is implemented here.

### Initial local scheduler and router

Manual runtime selection and the configured default remain unchanged. Automatic selection is opt-in via `ollama run --auto-route --model NAME:TAG --prompt-stdin` or the JSON inference field `"auto_route": true`; do not combine it with an explicit runtime. Configure trusted, distinct runtime-to-GPU PCI mappings under the top-level routing section, e.g. `{"routing":{"gpu_pci_addresses":{"nvidia":"0000:04:00.0","amd":"0000:2d:00.0"}}}` (illustrative addresses, not automatic hardware attestation). Only explicitly mapped, available, historically validated endpoints with the authorized installed model and known utilization/VRAM readings are eligible. Rank by lower observed GPU utilization, then more free VRAM, then the configured default and identifier. No eligible endpoint means a visible error; no retry or fallback after generation starts. Actual model fit, GPU ownership, and current desktop workload are not guaranteed by a snapshot.

The loopback API accepts foreground (default), background and opportunistic priorities. One inference is active per API process, with at most four waiting requests, one pending place reserved against background/opportunistic admission, and a 30-second queue wait limit. Foreground precedes waiting background work, then opportunistic work, FIFO within each priority; active work is not preempted. GET /v1/scheduler exposes counts. Requests remain synchronous, in memory only; a disconnected client may still have its request processed. CLI inference remains synchronous and outside the API admission limit. No global/cross-process resource reservation, automatic thermal limit, desktop detection, or resource-pressure deferral is implemented here.

### Initial Desktop Guard (experimental, opt-in)

Desktop Guard evaluates a fresh resource snapshot after API admission and runtime selection, immediately before dispatch. Enable explicitly in the top-level configuration, for example `{"desktop_guard":{"enabled":true,"desktop_gpu_pci_address":"0000:2d:00.0"}}` (example address, not desktop detection). All configured runtimes must have distinct explicit PCI mappings in `routing.gpu_pci_addresses`. Restart the API after configuration changes. Disabled by default to preserve existing behavior.

Configurable integer thresholds and illustrative defaults: `min_available_ram_mib` 2048, `min_free_vram_mib` 512, `max_gpu_temperature_c` 85, `max_gpu_hotspot_c` 95, `max_gpu_memory_temperature_c` 95, `max_desktop_gpu_utilization_percent` 70, `max_cpu_utilization_percent` 90, `max_swap_used_percent` 90. Minimums reject readings below their thresholds; maximums reject readings at or above them. These are conservative application policy defaults, not device-specific safety limits or proof that a model fits.

All API priorities require known adequate available RAM, target VRAM and target core temperature. Known target hotspot and memory temperatures are checked; absent secondary sensors are not treated as zero and do not alone prevent dispatch. Background and opportunistic additionally require known acceptable CPU utilization, swap occupancy and desktop GPU utilization and thermal readings (where present). Swap occupancy is only a heuristic, not a measurement of swap activity or memory pressure. Missing required telemetry refuses dispatch. A refused request returns HTTP 503 with fixed reason codes; the admission slot is released, no prompt is dispatched and no automatic retry or alternate routing occurs. Clients may decide whether to retry later. The local event journal records runtime, priority, decision and reason codes only, without prompts or generated content.

Limitations: this is an instantaneous admission check, not continuous protection, a temperature cutoff, desktop detection, preemption, hysteresis, global resource reservation or a hardware attestation. It does not alter the host, throttle running tasks, monitor other processes, or apply to direct Ollama or CLI inference. Resource measurements are sequential and may change before dispatch. Test with short supervised inference, using /v1/events to inspect decision metadata; simulated pressure tests are preferred over deliberately heating hardware.

### Adaptive Resource Manager (experimental, opt-in)

Enable `desktop_guard.adaptive_enabled` together with `desktop_guard.enabled`; retain the explicit desktop PCI address and runtime mappings. Restart the API. Defaults: `sample_interval_seconds` 5 (range 2–60), `background_recovery_samples` 2, `opportunistic_recovery_samples` 3 (both 1–20, opportunistic at least background). Adaptive mode is disabled by default and adds no polling when disabled.

A single read-only monitoring thread collects immediately and then waits the configured interval between collections. Each runtime has a bounded consecutive healthy-sample counter using the background guard policy. Any observed pressure resets its counter immediately, including pressure observed by a fresh request check; only periodic healthy samples count toward recovery. A gap longer than twice the interval plus four seconds invalidates recovery credit. Foreground still requires a fresh ordinary Desktop Guard check but does not wait for periodic recovery. Background/opportunistic require both a fresh passing guard check and sufficient recent consecutive healthy samples. A missing/stale periodic sample or insufficient recovery returns HTTP 503 with `adaptive_telemetry_stale` or `adaptive_recovery_pending`; actual pressure reason codes take precedence. Clients must retry explicitly. This is temporal hysteresis, not a separate numeric threshold band.

GET /v1/desktop-guard reports enabled state, sampling interval, age/staleness and per-runtime recovery counters/reasons. Adaptive guard decisions record bounded allowlisted numeric fresh and most recent periodic readings, age, counter, pressure reasons and configured numeric limits in the existing journal. Missing/invalid readings remain null. No raw collector errors, prompts or responses are added; periodic observations themselves do not write journal entries. The monitor stops on API close.

Limitations: snapshots are non-atomic; polling may wake hardware, fresh checks serialize with periodic collection, and recovery is not a timed guarantee. No running inference is interrupted, no automatic retry, new concurrency, automatic runtime switching, global reservation, routing hysteresis, continuous thermal cutoff or host modification. The CLI/direct runtime remains outside API protection. Use simulated pressure or adjusted thresholds for validation, not deliberate overheating. 

### Resource-aware scheduler (experimental, opt-in)

By default, the existing one-active-inference API admission is unchanged. The optional top-level `concurrency` section requires adaptive Desktop Guard, at least two named runtimes, distinct explicit PCI mappings, and positive integer RAM/VRAM budgets in MiB for every runtime. For example, the following illustrates the syntax, not recommended memory values: `{"concurrency":{"enabled":true,"runtime_budgets":{"nvidia":{"ram_mib":1024,"vram_mib":2048},"amd":{"ram_mib":1024,"vram_mib":2048}}}}`. Budgets must be chosen by the operator for actual models/context and measured headroom. Restart the API after configuration changes.

The experimental admission controller permits at most two distinct explicitly selected runtime slots, one per runtime (and therefore per configured PCI mapping). Automatic routing remains exclusive, uses the existing ranking, and never retries or reroutes. Strict priority/FIFO queue ordering is preserved, with four pending places, one reserved against non-foreground admission, and a 30-second wait. A blocked queue head may leave another slot idle; no preemption. Slots include validation/guard checks and generation, not only actual compute.

Before dispatch, require an available historically validated endpoint with the authorized installed model, adaptive guard approval and fresh numeric readings. Under an in-process lock, compare available system RAM against the guard minimum plus this runtime's declared RAM budget and all other committed active RAM budgets. Compare target free VRAM against the guard minimum plus the target's declared VRAM budget. Missing readings or insufficient headroom refuse generation (HTTP 503). This deliberately conservative accounting may double-count memory already reflected in readings. It is not model-fit prediction, a hard OS allocation or a unified GPU memory pool. Diagnostic endpoint calls may occur before admission checks, but no prompt is dispatched on refusal. All acquired slots are released in finally paths. The scheduler endpoint adds active runtimes, exclusive-auto flag, reservation records and an execution uncertainty flag in parallel mode. The journal records reservation/decline/release metadata with matching IDs for committed reservations, never prompt/response bodies. Release journaling is best effort if storage becomes unavailable.

An Ollama generation error or unexpected generation exception latches execution uncertainty in this process and refuses new admissions (including waiting requests), because a failed client call does not prove backend work stopped. Already admitted/reserved work may complete; there is no cancellation. The latch is not persistent: verify all runtimes are idle and investigate failures before restarting the API; restarting alone does not stop backend work. Direct CLI/Ollama and other API processes are outside these controls. Run only one controlling API process and avoid outside inference while using experimental concurrency. Actual simultaneous GPU inference, desktop frametimes and memory headroom require supervised validation; passing mocked concurrency tests is not hardware validation. No automatic routing hysteresis, environment bootstrap, driver/system changes, or thermal cutoff are included.

### Physical GPU identity (PR #27)

Physical GPU admission now checks canonical PCI identities rather than runtime names alone. Alternate runtime names on one PCI address cannot occupy two internal admission slots, even before memory reservation. Reservations require fresh target telemetry carrying the matching PCI identity; duplicate readings for the same canonical PCI address are treated as unknown, not overwritten. The scheduler exposes `active_gpu_pci_addresses` and each reservation's `gpu_pci_address`. Public Ollama mappings remain distinct; mixed-engine admission requires a separate opt-in. This is not a cross-process GPU lease or proof of actual backend placement.

PR #27 reference validation ([report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): two successful Ollama requests with overlapping reservations on distinct PCI identities, 91.516 s total, 89.43 NVIDIA / 114.28 AMD generated tokens/s. Matching reservation releases, empty Ollama inventories and unchanged original configuration/container inventory were confirmed. Preflight refused insufficient RAM before dispatch; closing unused desktop applications restored headroom. No simultaneous compute telemetry or desktop frametime measurement.

Experimental mixed-engine concurrency (PR #28) is off by default. Explicitly set `managed_execution.mixed_concurrency` to true along with `managed_execution.enabled` and `concurrency.enabled`. Require adaptive Desktop Guard, two distinct mapped Ollama GPUs, managed alternatives on those GPUs, and complete positive budgets for both catalogs. The API combines the Ollama runtime budgets and managed startup budgets for per-process physical PCI admission; at most two distinct GPUs and one managed container lane, with auto routing still exclusive and Ollama-only. Managed startup reserves the full budget before construction and rechecks aggregate RAM, target VRAM, PCI identity and freshness at actual startup. Generation requires another fresh guard/dispatch commitment. Managed checks require complete Ollama inventories, with the same mapped GPU empty; a complete nonempty inventory on the other mapped GPU is permitted. New Ollama dispatch is refused during managed startup/cleanup transitions; an already authorized opposite-GPU request can continue. A ready managed container is the only allowed labeled container during opposite-GPU Ollama dispatch. With residency disabled, cleanup remains mandatory before managed success and before slot release. Cleanup uncertainty and post-commit Ollama failure latch shared admission, while owned managed cleanup still proceeds. No automatic retry, active cancellation, simultaneous managed containers, cross-process lease or proof of actual Ollama GPU placement; optional managed residency is described below. Verify the backend device mappings independently and exclude external workloads. The operator must explicitly configure experimental budgets; these are not hard allocations. Reference physical mixed-engine validation completed ([PR #28 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): both Ollama/llama.cpp cross-GPU combinations returned successful local responses with matching reservation releases, unchanged permanent configuration and verified cleanup. The foreground-priority retest observed 39 dual-reservation samples, seven with both GPUs above 20% utilization. The earlier managed HTTP 503 was investigated; shorter prompts ended naturally on both engines, but the original failure's root cause remains unconfirmed. Different prompt lengths and sampled telemetry do not establish a comparative speedup, sustained stability or desktop frametime protection.

Experimental managed residency (PR #29): set `managed_execution.resident_idle_seconds` to an integer from 1 to 30 only in explicit mixed-concurrency mode. Zero (default) preserves per-request destruction and existing API behavior. One owned llama.cpp manager may be retained after a successful response; the same explicit runtime and authorized alias may reuse it with fresh device, inventory and guard/dispatch checks. The idle timer uses monotonic time and is renewed after successful generation. Idle reservations continue to count the full declared RAM budget and exclude the same physical PCI and any second managed runtime; automatic routing remains Ollama-only and exclusive. Opposite-GPU Ollama may still run, subject to guard, admission and lifecycle checks. The scheduler exposes `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` and `resident_reservations`; `reservations` includes both active and idle reservations, while active counts exclude idle reservations. A cleanup claim temporarily occupies the slot. The process-local monitor polls every second and attempts eviction on expiry, queued competing work, background guard pressure/unavailable telemetry or shared uncertainty. Eviction is not an exact deadline or continuous cutoff and never preempts active inference. If a request claims an already expired manager, it is refused and cleaned without retry. Graceful API shutdown joins handlers, stops the monitor and cleans owned idle containers; a crash can leave labeled orphans and there is no automatic adoption. Failed cleanup latches shared uncertainty; no automatic retry. During monitor/cleanup transitions new Ollama dispatch may be refused. The request-level `keep_alive_seconds` remains unsupported for managed runtimes; this separate configuration option is required. With opt-in metrics, `managed_reused` indicates reuse, startup time is zero on reuse and `managed_cleanup_ms` is null when cleanup is deferred beyond the response; actual retention may be shorter or absent. Only lifecycle metadata is journaled. No retained-model automatic routing, prompt cache feature, OS memory allocation guarantee or second managed lane. Physical residency validation remains pending.

### Adaptive admission safety boundaries

Adaptive collection waits at most four seconds for each collector call after acquiring the manager lock. A timed-out call may remain in a daemon worker; only one collector call per manager can remain outstanding, late results are discarded and no replacement call starts until it finishes. Unexpected collector/observation errors invalidate recovery credit and outstanding decision epochs atomically; exception text is not retained. Slow observations and shutdown refuse new adaptive decisions. Periodic age is measured from collection start, not completion. Monitor shutdown joins the periodic thread for at most five seconds; this does not forcibly terminate a stuck collector or guarantee the whole server's shutdown time. The listening socket is closed in a finally path even if monitor cleanup fails.

For adaptive inference, fresh readings expire five seconds after collection starts. Parallel reservation checks this age under the admission lock; after reservation journaling and storage checks, revalidate observation age and failure epoch before generation. Parallel dispatch also commits a single-use authorization under the uncertainty latch's lock. Expired or invalidated decisions and newly latched uncertainty refuse generation with HTTP 503 and release the slot/reservation; the dispatch refusal has fixed reason codes in the journal. Absolute monotonic timestamps and internal decision epochs are not persisted by the HTTP API. No automatic recollection/retry. An authorization is a logical boundary, not atomic network transmission: a later failure does not cancel already authorized work. Readings can still change between checks; no continuous hardware cutoff, hard memory guarantee or protection against external processes. The manager lock serializes collection and may delay other requests. Direct diagnostics and non-adaptive collectors are not covered by this timeout. Parallel mode remains disabled by default.

### Final dispatch boundary

Adaptive API inference rechecks the original observation age, failure epoch and storage readiness after Ollama version, installed-model and GGUF metadata validation, after serializing the generation payload and immediately before calling the local HTTP generation transport. The optional internal callback commits parallel dispatch under manager-then-admission lock order; no network I/O is held under either lock. Known pre-send refusals return HTTP 503 with fixed reason codes, journal the dispatch refusal and release admission/reservation without setting execution uncertainty. Metadata errors before authorization do not latch uncertainty; errors after authorization conservatively do. No automatic recollection, retry, or cancellation. This is a logical boundary before the HTTP request call, not an atomic socket send or continuous hardware protection; changes after authorization and external workloads remain outside the guarantee. The failure epoch does not track every new pressure observation. Non-adaptive and direct CLI behavior is unchanged.

### Resident Model Manager — read-only inventory

Query `GET /v1/residency` for the configured default runtime or `GET /v1/residency/{name}` for an explicit runtime. Each request reads only that service's local Ollama `GET /api/ps` ([API reference](https://docs.ollama.com/api/ps)); no generation, model pull, unload, background polling or journal write. Existing loopback request and storage checks apply. Example: `curl --noproxy '*' -fsS http://127.0.0.1:8765/v1/residency/amd`.

The response reports runtime, state, reported and omitted model counts, and allowlisted model metadata: explicit local name:tag, whether the name is authorized by configuration, runtime-reported size and VRAM bytes, UTC expiration timestamp and context length. Invalid or missing numeric/timestamp values are null. Unsupported names (including untagged names), remote entries, mismatched names and duplicates are omitted and counted; raw model metadata is not forwarded. At most 128 entries and the existing 2 MiB backend response limit are accepted. State available means the accepted report is complete; partial means some data is missing, invalid or omitted. Total reported VRAM is null if entries are omitted or any VRAM value is unknown; an actually empty list reports zero. Unavailable or malformed list returns HTTP 503 with unknown (null) inventory, not an empty list; unknown runtime returns HTTP 404. An available or partial report returns HTTP 200.

Residency is a point-in-time observation, not proof of active computation, model identity, GPU placement, actual incremental allocation, future expiration or safe eviction. Reported size is not an estimate of additional RAM required. Do not subtract reported resident VRAM from configured admission budgets: hardware telemetry already accounts for current usage and future context allocation may vary. The scheduler, routing, budgets, keep-alive policy and all safety limits remain unchanged. No cross-process coordination or automatic model lifecycle control is implemented in this inventory step.

### Bounded explicit model retention

An optional JSON integer `keep_alive_seconds` from 1 to 300 is accepted on `POST /v1/inference`. Example: add `"keep_alive_seconds": 30` to an otherwise valid authorized generation request. Omission preserves the runtime default (the adapter sends no keep_alive field); explicit null, booleans, strings, fractions, zero, negative and out-of-range values return HTTP 400 before backend access. The adapter forwards valid seconds as Ollama `keep_alive` only in the ordinary generation payload, after local model validation and under existing dispatch safeguards. No arbitrary model load/unload operation, infinite retention, CLI flag, new polling, automatic retry or admission discount is introduced. A requested interval is advisory to Ollama, not a guarantee of residency, expiry timing, free memory or external process coordination. Validate by comparing `/v1/residency/{name}` with `/api/ps` after a supervised short inference and after natural expiration; no deliberate stress or forced eviction. Explicit intervals were validated on both reference runtimes ([PR #17](https://github.com/MarceloG0m3s/OpenHybridAI/pull/17#issuecomment-7265578247)). The initial inventory was validated through natural expiration on both reference GPUs ([PR #16](https://github.com/MarceloG0m3s/OpenHybridAI/pull/16#issuecomment-7265260727)).

### Resident-aware automatic routing (experimental, opt-in)

Add `"auto_route": true, "prefer_resident": true` to a normal local inference request with adaptive Desktop Guard enabled. The boolean is false by default and cannot be combined with an explicit runtime when true. No configuration change or CLI flag is needed. The API retains its exclusive automatic admission slot in parallel mode. The router probes historically validated, authorized endpoints for read-only residency before collecting hardware telemetry, filters candidates by the requested priority's ordinary Desktop Guard policy and, in parallel mode, by the full configured RAM/VRAM budgets plus guard margins. A complete single authorized matching resident model with an expiration more than ten seconds in the future is a ranking hint only. Among candidates with exactly equal observed GPU utilization, prefer this hint before the existing free-VRAM/default-runtime tie breaks. Missing, invalid, partial, expired or unavailable residency does not provide a hint. Hardware readings and residency can change; the existing fresh/adaptive guard, full reservation, final transport authorization and uncertainty checks remain authoritative. No retries, eviction, automatic routing fallback after dispatch, resource discount, or residence guarantee. Sequential mode retains its existing ordinary guard (no new parallel reservation). Additional loopback probes may increase routing latency; this option is experimental and needs hardware validation.

Two supervised sequential cold/warm pairs per reference runtime (Qwen3 4B, 4096 context, 60 s retention) observed NVIDIA cold 11.688/11.678 s versus warm 1.881/1.990 s; AMD cold 7.931/11.291 s versus warm 1.477/1.817 s. Peak additional sampled VRAM cold/warm: NVIDIA 3139/0 MiB, AMD up to 3298.93/5.55 MiB; largest observed warm available-RAM decreases 91.04 MiB and 189.09 MiB. Second round used distinct prompts, not matched token counts; warm samples 5–7, no continuous high-water measurement, cache and host workload remain confounders. The Ollama residency and keep_alive interfaces do not establish a conditional no-reload dispatch lease; do not use these observations to reduce a reservation. Actual resident-aware budget reduction remains deferred until a reliable runtime contract is validated.

### Experimental second engine and supervised lifecycle

The internal llama.cpp adapter was validated on RTX 2060 CUDA and RX 6800 Vulkan via native Unix sockets ([PR #21](https://github.com/MarceloG0m3s/OpenHybridAI/pull/21#issuecomment-7268235786)). The supervised internal lifecycle manager is configurable through the separate managed catalog, and dispatchable only through the separate experimental explicit API opt-in, not through CLI; see [architecture](../ARCHITECTURE.md). Explicit operator authorization and guard checks remain mandatory; supervised lifecycle was validated on both reference GPUs ([PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384)). No automatic model load, cloud fallback or crash recovery is enabled; mixed-engine concurrency is a separate experimental opt-in.

#### Managed runtime catalog (experimental)

Add the optional top-level section alongside the existing `ollama` settings. The example is illustrative: replace image ID, absolute model path inside configured assets, digest, build and PCI with operator-approved values. CUDA uses `backend: "cuda"` and an explicit `GPU-...` UUID as `device`, with a separately declared PCI address; the correspondence is not validated by the loader. All fields except startup_timeout and cuda_cache_enabled are required. Unknown fields, duplicate managed PCI/device, conflicting names, cloud aliases, outside-assets paths and unpinned image IDs are rejected. One managed definition per GPU; sharing PCI with an Ollama alternative is allowed but does not authorize concurrent use. Existing default, automatic routing and parallel concurrency settings apply only to Ollama. Empty/omitted catalog means no managed runtimes. Configuration loading and manager construction perform no container operations, model hashing or device probing. No public dispatch or automatic startup from the catalog alone. The runtime directory is supplied by a supervised caller when constructing a manager. Real startup and generation require separate authorization.

```json
{
  "managed_runtimes": {
    "llama-amd": {
      "engine": "llama.cpp",
      "image_id": "<64 lowercase hex characters / 64 caracteres hex minúsculos>",
      "model_file": "/absolute/assets/model.gguf",
      "model_sha256": "<64 lowercase hex characters / 64 caracteres hex minúsculos>",
      "model_alias": "qwen:4b",
      "backend": "vulkan",
      "device": "0000:2d:00.0",
      "gpu_pci_address": "0000:2d:00.0",
      "expected_build": "b12843-918fe468d",
      "startup_timeout": 240
    }
  }
}
```

#### Explicit managed API admission (experimental, opt-in)

Opt-in `managed_execution` enables explicitly named managed runtimes on `POST /v1/inference` only. It requires adaptive Desktop Guard and positive RAM/VRAM MiB startup budgets for every managed definition. In the default sequential managed mode, all API inference requests share one slot from admission through cleanup; the separate mixed-concurrency opt-in is described above. Managed requests require an exact authorized alias; keep_alive_seconds is refused, residency remains unsupported, and default/auto selection stays Ollama-only and direct CLI generation using this configuration is refused while enabled. Before creation, immediately before startup and immediately before generation, verify local PCI vendor/driver (and CUDA UUID-to-PCI via nvidia-smi), require all configured Ollama residency inventories completely empty in sequential mode (mixed mode uses the PCI-specific checks above), check the expected labeled container inventory, then collect fresh guard metrics and commit age/epoch. Startup adds the configured budgets to guard margins and refuses target utilization above 20% or unknown. With managed residency disabled, one request starts, generates and removes one container; no response success before confirmed cleanup. Failed cleanup retains the manager and latches all API inference off in that process; a post-authorization Ollama error also latches in this opt-in mode. On restart, remaining labeled containers block dispatch; no automatic adoption, retry, forced eviction or cloud fallback. Only operational metadata is journaled, not prompts or responses; transient Unix keys are not persisted as reusable backend validation. The guard status includes managed aliases only while enabled, and /v1/runtimes exposes a separate configuration-only managed catalog. These are advisory checks, not a hard memory reservation, cross-process GPU lease, authenticated backend identity or continuous thermal cutoff. A trusted operator must exclude other API processes, direct CLI, backend clients and unrelated GPU jobs; an empty Ollama inventory is not proof of exclusive device ownership. Rootless container SELinux labeling is disabled by the lifecycle manager; isolation is reduced accordingly. Sequential physical API integration validated on both reference GPUs ([PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579)).

Example for a catalog containing only llama-amd; include a budget for every configured managed name. Disabled by default. Budget values are illustrative, not universally safe. Use an explicit runtime, e.g. `{"runtime":"llama-amd","model":"qwen:4b","prompt":"Example"}`. Use the existing configured alias. Do not run direct CLI or external backend clients during managed operation.

```json
{
  "managed_execution": {
    "enabled": true,
    "startup_budgets": {
      "llama-amd": {"ram_mib": 3072, "vram_mib": 4096}
    }
  }
}
```

#### Persistent CUDA compilation cache (experimental, opt-in)

Optional per-definition `cuda_cache_enabled: true` (boolean, default false) enables a persistent CUDA compilation cache only for the managed CUDA backend. Configuration loading and manager construction remain side-effect-free with respect to hardware and cache creation. During supervised startup, after normal model/image/device preflight, `cuda_cache.py` queries the selected GPU UUID and host driver version with a bounded local nvidia-smi call. It derives a SHA-256 namespace from cache schema version, GPU UUID, driver version, pinned image ID and expected build. The state directory must exist, be canonical and pass Storage Guard; at least 5 GiB free is required. Dedicated `state_dir/cuda-cache/<namespace>` directories must be canonical, user-owned and mode 0700. Existing cache contents are checked for foreign ownership, group/world write permission, symlinks, hardlinked files, special entries and filesystem changes. Only the selected namespace is mounted read/write at `/cuda-cache` with fixed `CUDA_CACHE_DISABLE=0`, `CUDA_CACHE_PATH=/cuda-cache`, `CUDA_CACHE_MAXSIZE=4294967296`. No custom cache paths or options, no cache operation for disabled definitions or Vulkan, no model retention, no change to admission or generation authorization. Unsafe/unavailable cache preparation refuses startup without fallback. Cache persists after container removal, and old namespaces are retained; disabling the option does not delete files. The 4 GiB limit is a driver cache setting, not a hard disk quota; total storage across namespaces can grow. Cache contents are executable-code artifacts from a trusted image/driver; ownership and path checks do not authenticate content or eliminate races in a trusted directory hierarchy. No automatic deletion, cross-process locking or recovery, no guarantee of speedup for other models/drivers. Experimental reference result ([report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7297345734)) used three sequential standalone lifecycle trials with two prompts each: baseline 100.031 s, empty cache 97.659 s, reused cache 9.481 s, 15 files / 24,442,144 bytes. First-prompt prefill 43,297.03 to 161.06 ms (35 tokens), decode 88.61 to 90.72 tokens/s. Strong evidence for cache-related cold latency, not direct profiling or a universal benchmark; integrated API validation completed ([PR #25](https://github.com/MarceloG0m3s/OpenHybridAI/pull/25#issuecomment-7298859210)): 96.278 s cold vs 11.497 s warm, 88.06% reduction, same 15 files and namespace, sequential cleanup verified.

Add `"cuda_cache_enabled": true` inside an existing managed CUDA definition (not at the root). Leave other fields and managed execution requirements unchanged. The API reports the declared option in the separate managed catalog, not actual cache hits. To disable, set false or omit the field. No cache is automatically removed.

#### Matched runtime benchmark (experimental)

An optional boolean `include_metrics: true` on `POST /v1/inference` adds `metrics.backend` to successful responses: backend-reported evaluated prompt/generated token counts, prompt evaluation/generation durations in milliseconds, computed tokens/s, and Ollama load/total durations where available. Native llama.cpp `timings` are used, not OpenAI usage as a substitute. Unavailable/malformed metrics are null, never guessed or zero-filled. Managed responses additionally contain measured `managed_startup_ms`, `managed_generation_ms`, `managed_cleanup_ms`; these intervals include relevant lifecycle checks, not pure model loading or kernel timings. Metrics do not change generation arguments, authorization, journal contents or the default response schema. Success still requires confirmed managed cleanup.

The experimental benchmark runner (`PYTHONPATH=src python3 -m openhybridai.benchmark --model <local-alias> --runtime nvidia --runtime amd --runtime llama-nvidia --runtime llama-amd --rounds 3 --confirm-exclusive`) runs the actual local API on a temporary loopback port using the operator-supplied guarded configuration/state. Use dedicated temporary directories, two Ollama and two managed definitions mapped to the same two GPUs, the same authorized local model alias, equal managed GGUF digests, adaptive guard, sequential admission, explicit startup budgets, and opt-in persistent CUDA cache. Stop other API processes, backend clients, games and GPU workloads first. The operator must independently verify the Ollama model artifact and backend settings; equal aliases alone do not establish equal weights or chat templates. Three fixed Portuguese prompts are warmed once on each runtime, followed by three matched prompt rounds with rotating runtime order (12 warmups + 12 measured requests). Each request begins with empty complete Ollama residency and no labeled managed containers, waits for resource recovery and uses background priority. Ollama requests use one-second retention and wait for natural release; managed requests create and remove containers as usual. No automatic retry, forced eviction, cloud execution, permanent configuration writes or concurrent workloads. The runner prints JSON records without prompt/response content, medians, min/max and valid sample counts. Request latency includes API checks and managed cleanup but excludes pre-request recovery and post-response Ollama release. One-second-delay resource sampling during requests reports observed maxima/minima and mean sampled watts, not energy in joules, true peaks or desktop frametime. Sampling adds overhead. Warmed cache/model-unloaded is not a machine cold start, resident-model test or controlled identical token workload. Sampling/decoding defaults and templates may differ. Reference benchmark completed ([PR #26](https://github.com/MarceloG0m3s/OpenHybridAI/pull/26#issuecomment-7300725987)): 12 warmups and 12 measured requests, verified identical GGUF weights, three matched prompts per runtime, unloaded models and warmed caches. Median API latency / generated tokens/s: Ollama CUDA 5.584 s / 91.49, Ollama ROCm 2.915 s / 116.31, llama.cpp CUDA 8.607 s / 91.51, llama.cpp Vulkan 6.619 s / 136.64. Both inventories empty and configuration preserved after cleanup. These are workstation-specific short-request results, not a universal ranking; no desktop frametime or energy measurement.

## 5. Acceptance criteria

- Diagnostics run without elevated privileges and do not modify the host.
- GPU discovery reports vendor, PCI identity, and driver when available.
- A detected device is not automatically labelled as a validated inference backend.
- Ollama availability is distinguished from successful inference validation.
- Local inference can be requested explicitly through the CLI or loopback API.
- Cloud execution is rejected by policy, including when a caller requests a remote provider.
- The API binds only to 127.0.0.1.
- Persistent events contain operational metadata, not prompts or generated response bodies.
- Foreground tasks are ordered ahead of background tasks in the scheduler.
- Storage paths can be changed without depending on /dev/sdX names.
- Unit tests and CI pass on the supported Python versions.
- Known limitations and the reference hardware/software validation results are documented.

## 6. Delivery approach

Implement in small pull requests. Each pull request must include focused tests and must not be merged without project-owner approval. A passing unit-test suite does not replace validation on the reference Bazzite workstation.

---

# Português

## 1. Objetivo do MVP

Entregar a menor base utilizável local-first para uma estação Linux voltada à IA. A primeira versão deverá identificar o sistema sem modificá-lo, informar honestamente os estados das capacidades dos backends, executar inferência por meio de um runtime local e disponibilizar status operacional verificável.

## 2. Escopo incluído

- Descoberta somente de leitura do sistema operacional, CPU, memória, GPUs, drivers e ferramentas de runtime relevantes.
- Relato de capacidades diferenciando os estados identificado, disponível e validado.
- Um adaptador de runtime de inferência local, inicialmente Ollama, sujeito à validação na estação de referência.
- Metadados de tarefas e priorização conservadora entre primeiro plano e segundo plano.
- Política de execução exclusivamente local. A execução em nuvem permanece desabilitada e não suportada neste MVP.
- API HTTP local, limitada ao loopback, e interface de linha de comando.
- Configuração persistente, eventos operacionais em SQLite e diagnósticos verificáveis.
- Locais configuráveis para estado da aplicação e ativos de IA.

## 3. Fora do escopo explícito

- Provedores de nuvem, execução paga ou fallback remoto automático.
- Acesso remoto ou exposição da API local à rede.
- VRAM compartilhada, divisão automática de modelos ou execução cooperativa entre GPUs AMD e NVIDIA.
- Instalação automática de drivers, alterações no kernel, overclock, formatação, particionamento ou operações destrutivas de armazenamento.
- Interface gráfica, automação de agentes, ComfyUI, Whisper, n8n ou outras integrações opcionais.
- Declarações de compatibilidade de hardware sem validação reproduzível.

## 4. Armazenamento e disco externo opcional

A aplicação não poderá depender do nome de um dispositivo de armazenamento específico nem exigir um HD dedicado para backup para desenvolver, executar ou testar o MVP.

Os caminhos padrão utilizarão diretórios Linux do próprio usuário. Configuração, estado persistente e ativos de IA deverão permitir destinos configuráveis de forma independente. Se um volume de dados separado for adicionado posteriormente, seus pontos de montagem e caminhos de destino poderão ser configurados sem alterar a arquitetura da aplicação.

O MVP não implementa automação de backup ou restauração. Um HD dedicado para backup poderá ser integrado em qualquer etapa como destino opcional, mas isso exigirá uma implementação e validação específicas de backup/restauração em uma etapa posterior. A aplicação nunca deverá formatar discos, reparticionar armazenamento ou mover dados do usuário automaticamente. A ausência desse HD não bloqueia o desenvolvimento do MVP.

### Configuração do Storage Guard

No Linux, configure as identidades dos sistemas de arquivos exigidos no ambiente do processo (não em um arquivo num disco potencialmente indisponível). Exemplo com UUIDs ilustrativos:

```sh
export OPENHYBRIDAI_CONFIG_DIR=/mnt/project-state/configs
export OPENHYBRIDAI_STATE_DIR=/mnt/project-state/state
export OPENHYBRIDAI_ASSETS_DIR=/mnt/project-assets
export OPENHYBRIDAI_STORAGE_GUARDS='{"config":{"mountpoint":"/mnt/project-state","uuid":"REPLACE-WITH-STATE-UUID"},"state":{"mountpoint":"/mnt/project-state","uuid":"REPLACE-WITH-STATE-UUID"},"assets":{"mountpoint":"/mnt/project-assets","uuid":"REPLACE-WITH-ASSETS-UUID"}}'
PYTHONPATH=src python3 -m openhybridai storage status
```

Substitua os exemplos pelos caminhos e UUIDs dos sistemas de arquivos locais. Mantenha esse ambiente em uma configuração local de inicialização confiável, fora dos volumes protegidos. A instalação padrão no diretório do usuário não exige outro disco; locais fora do diretório do usuário exigem identidades explícitas das montagens. Para locais montados separadamente dentro do diretório do usuário, configure também a proteção. O guard usa o `findmnt` do util-linux no Linux, verifica pontos de montagem exatos, UUIDs, montagens aninhadas, estado somente leitura e permissões de acesso, e bloqueia operações inseguras. A consulta de status é somente leitura e retorna código diferente de zero quando bloqueada. A inicialização do serviço, inferência e acesso ao SQLite verificam novamente os requisitos configurados. Montagens ausentes ou divergentes nunca são montadas automaticamente nem substituídas por um destino alternativo. O disco opcional de backup não é uma função obrigatória.

Limitações: as verificações são pontuais, não garantem proteção contra falha repentina do dispositivo ou desmontagem entre a verificação e a operação de E/S. A proteção não cobre chamadas diretas ao Podman/Ollama nem escritas arbitrárias no sistema; a implantação do runtime precisa de dependências de montagem próprias. Não é um sistema de backup nem um monitor SMART. Não omita o ambiente local de inicialização ao executar o projeto.

### Segurança da inferência local

Use um serviço Ollama confiável no loopback, com a nuvem desabilitada. No config.json local, autorize explicitamente os modelos GGUF instalados, por exemplo:

```json
{"ollama":{"base_url":"http://127.0.0.1:11434","allowed_models":["qwen3:4b-instruct-2507-q4_K_M"]}}
```

A lista de autorização padrão é vazia. Apenas nomes simples explícitos nome:tag são aceitos. Conexões HTTP diretas com endereços literais de loopback ignoram proxies e não seguem redirecionamentos. A lista e os metadados dos modelos são verificados antes do envio de prompts; respostas concluídas, correspondentes ao modelo e não vazias são necessárias para a validação histórica por endpoint e versão. Use --prompt-stdin em vez de --prompt para textos sensíveis (evite inserir segredos no histórico do shell). A API aceita somente cabeçalhos Host de loopback numérico, rejeita cabeçalhos Origin de navegadores e inferência sem JSON, limita os handlers ativos a oito e a inferência concorrente a uma por processo da API. Conexões excedentes podem ser encerradas. Solicitações de metadados usam timeout de socket de cinco segundos; a geração usa 300 segundos, não um prazo absoluto.

Limitações: confie no serviço local e em sua configuração; nomes e metadados não autenticam criptograficamente os pesos, e o modelo pode ser substituído entre verificações. Isso não é um isolamento de rede de saída, sistema de autenticação ou escalonador global. Acesso direto ao Ollama e outros processos CLI estão fora do limite de concorrência da API. A validação histórica não comprova execução na GPU nem a identidade atual do hardware e pode ficar desatualizada após substituição do runtime no mesmo endpoint e versão. Esta alteração não exige novas mudanças no sistema hospedeiro.

### Múltiplos runtimes locais

A configuração legada de runtime único do Ollama permanece compatível. Para configurar serviços independentes, substitua a seção ollama por um mapeamento nomeado com um padrão explícito, por exemplo:

```json
{
  "ollama": {
    "default_runtime": "nvidia",
    "runtimes": {
      "nvidia": {"base_url": "http://127.0.0.1:11434", "allowed_models": ["qwen3:4b-instruct-2507-q4_K_M"]},
      "amd": {"base_url": "http://127.0.0.1:11435", "allowed_models": ["qwen3:4b-instruct-2507-q4_K_M"]}
    }
  }
}
```

Use `ollama runtimes` para consultar todos os serviços e `ollama status --runtime amd`, `ollama models --runtime amd` ou `ollama run --runtime amd --model qwen3:4b-instruct-2507-q4_K_M --prompt-stdin` para selecionar um deles. Omitir o seletor utiliza o padrão configurado; uma seleção inválida ou indisponível nunca aciona fallback. A API oferece GET /v1/runtimes e GET /v1/runtimes/ollama/{name}; POST /v1/inference aceita um identificador runtime opcional. O GET /v1/runtimes/ollama existente seleciona o padrão.

Cada endpoint tem lista de autorização independente e validação histórica por endpoint/versão. Capacidades nomeadas usam runtime:ollama:{name}; o nome legado permanece na configuração de runtime único. O nome de um runtime é um rótulo confiável definido pelo operador, não uma comprovação da identidade da GPU. As consultas são sequenciais; um serviço indisponível não impede relatar os outros. A API mantém o limite existente de uma inferência por processo entre todos os runtimes. Roteamento automático, escalonamento de GPUs, limites entre processos, VRAM compartilhada e proteção do desktop não são implementados por esta alteração.

### Monitoramento de recursos de hardware

Use `resources status` para obter uma amostra JSON atual, ou `resources watch --samples 20 --interval 1` para uma sequência limitada de linhas JSON. A API local também oferece GET /v1/resources. Esses diagnósticos somente de leitura não exigem armazenamento pronto, embora a inicialização da API ainda o exija. Nenhuma telemetria é persistida automaticamente.

A utilização da CPU é estimada pela diferença dos contadores agregados de /proc/stat em um intervalo curto; RAM e swap usam /proc/meminfo. AMD amdgpu utiliza sysfs PCI e sensores hwmon rotulados; NVIDIA utiliza nvidia-smi com timeout de três segundos e correspondência por endereço PCI. Memória em bytes, temperatura em graus Celsius, potência em watts e utilização em porcentagem. AMD prioriza power1_average sobre power1_input; NVIDIA power.draw segue a semântica do driver. Métricas ausentes, incompatíveis ou inválidas são null, não zero. Resultados parciais são esperados (por exemplo, hotspot e temperatura de memória NVIDIA não são consultados).

As amostras são sequenciais, não atômicas; os timestamps delimitam a coleta, e watch aguarda entre amostras sem prometer cadência exata. Consultas podem despertar dispositivos. Atividade da GPU não identifica por si só qual processo a utilizou. Esta alteração não implementa atribuição automática de GPU, corte térmico, escalonamento, ajustes ou Desktop Guard.

### Escalonador e roteador local inicial

A seleção manual e o runtime padrão permanecem inalterados. A seleção automática é opcional via `ollama run --auto-route --model NOME:TAG --prompt-stdin` ou pelo campo JSON de inferência `"auto_route": true`; não combine com runtime explícito. Configure associações confiáveis e distintas de runtime para GPU PCI na seção routing de nível superior, por exemplo `{"routing":{"gpu_pci_addresses":{"nvidia":"0000:04:00.0","amd":"0000:2d:00.0"}}}` (endereços ilustrativos, não comprovação automática de hardware). Somente endpoints explicitamente associados, disponíveis, historicamente validados, com modelo autorizado instalado e utilização/VRAM conhecidas são elegíveis. Ordenação por menor utilização observada da GPU, mais VRAM livre, runtime padrão e identificador. Ausência de endpoint elegível gera erro visível; não há repetição ou fallback após o início da geração. A adequação do modelo à memória, a identidade da GPU e a carga atual do desktop não são garantidas pela amostra.

A API loopback aceita prioridades foreground (padrão), background e opportunistic. Uma inferência ativa por processo de API, até quatro solicitações aguardando, uma vaga de espera reservada contra admissão de background/opportunistic e limite de espera de 30 segundos. Foreground precede tarefas background em espera, depois opportunistic, FIFO na mesma prioridade; trabalho ativo não é interrompido. GET /v1/scheduler expõe contagens. Solicitações síncronas, somente em memória; uma solicitação de cliente desconectado ainda pode ser processada. A inferência CLI permanece síncrona e fora do limite de admissão da API. Não há reserva global/entre processos, limite térmico automático, detecção do desktop ou adiamento por pressão de recursos nesta alteração.

### Desktop Guard inicial (experimental, opcional)

O Desktop Guard avalia uma nova amostra de recursos após a admissão pela API e a seleção do runtime, imediatamente antes do envio. Habilite explicitamente na configuração de nível superior, por exemplo `{"desktop_guard":{"enabled":true,"desktop_gpu_pci_address":"0000:2d:00.0"}}` (endereço ilustrativo, não detecção do desktop). Todos os runtimes configurados precisam de associações PCI distintas e explícitas em `routing.gpu_pci_addresses`. Reinicie a API após mudanças na configuração. Desativado por padrão para preservar o comportamento existente.

Limites inteiros configuráveis e valores padrão ilustrativos: `min_available_ram_mib` 2048, `min_free_vram_mib` 512, `max_gpu_temperature_c` 85, `max_gpu_hotspot_c` 95, `max_gpu_memory_temperature_c` 95, `max_desktop_gpu_utilization_percent` 70, `max_cpu_utilization_percent` 90, `max_swap_used_percent` 90. Os mínimos recusam leituras abaixo dos limites; os máximos recusam leituras iguais ou superiores. São padrões conservadores de política da aplicação, não limites de segurança específicos dos dispositivos nem comprovação de que um modelo cabe na memória.

Todas as prioridades da API exigem RAM disponível, VRAM livre e temperatura do núcleo da GPU alvo conhecidas e adequadas. Temperaturas conhecidas de hotspot e memória da GPU alvo são verificadas; sensores secundários ausentes não são tratados como zero nem impedem o envio por si só. Background e opportunistic exigem adicionalmente utilização da CPU, ocupação de swap e utilização da GPU do desktop conhecidas e aceitáveis e suas leituras térmicas (quando presentes). Ocupação de swap é apenas uma heurística, não uma medida de atividade de swap ou pressão de memória. Ausência de telemetria obrigatória recusa o envio. Uma recusa retorna HTTP 503 com códigos fixos de motivo; a vaga é liberada, nenhum prompt é enviado e não há nova tentativa automática nem roteamento alternativo. O cliente decide se tenta novamente depois. O registro local guarda apenas runtime, prioridade, decisão e códigos de motivo, sem prompts ou conteúdo gerado.

Limitações: esta é uma verificação pontual de admissão, não proteção contínua, corte térmico, detecção do desktop, preempção, histerese, reserva global ou comprovação de hardware. Não altera o host, limita tarefas em andamento, monitora outros processos nem se aplica à inferência CLI ou ao acesso direto ao Ollama. As medições são sequenciais e podem mudar antes do envio. Teste com inferências curtas e supervisionadas, consultando /v1/events para ver as decisões; prefira simular pressão em vez de aquecer hardware deliberadamente.

### Adaptive Resource Manager (experimental, opcional)

Habilite `desktop_guard.adaptive_enabled` juntamente com `desktop_guard.enabled`; preserve o endereço PCI explícito do desktop e as associações dos runtimes. Reinicie a API. Padrões: `sample_interval_seconds` 5 (faixa 2–60), `background_recovery_samples` 2, `opportunistic_recovery_samples` 3 (ambos 1–20, opportunistic no mínimo igual a background). O modo adaptativo é desativado por padrão e não adiciona consultas periódicas quando desativado.

Uma única thread de monitoramento somente leitura coleta imediatamente e depois aguarda o intervalo configurado entre coletas. Cada runtime tem um contador limitado de amostras saudáveis consecutivas pela política background do Guard. Qualquer pressão observada zera imediatamente seu contador, inclusive pressão observada na verificação de uma solicitação; somente amostras periódicas saudáveis contam para recuperação. Uma lacuna superior ao dobro do intervalo mais quatro segundos invalida o crédito de recuperação. Foreground ainda exige verificação atual do Desktop Guard comum, mas não aguarda recuperação periódica. Background/opportunistic exigem tanto aprovação na verificação atual quanto amostras saudáveis consecutivas recentes suficientes. Uma amostra periódica ausente/desatualizada ou recuperação insuficiente retorna HTTP 503 com `adaptive_telemetry_stale` ou `adaptive_recovery_pending`; motivos reais de pressão têm precedência. O cliente precisa tentar novamente explicitamente. Trata-se de histerese temporal, não uma faixa numérica separada de limiares.

GET /v1/desktop-guard informa ativação, intervalo de coleta, idade/validade e contadores/motivos de recuperação por runtime. Decisões adaptativas registram no diário existente métricas numéricas atuais e da última coleta periódica limitadas a campos permitidos, idade, contador, motivos de pressão e limites numéricos configurados. Leituras inválidas/ausentes permanecem nulas. Não são adicionados erros brutos de coleta, prompts ou respostas; observações periódicas não escrevem eventos por si só. O monitor encerra ao fechar a API.

Limitações: amostras não são atômicas; consultas podem despertar hardware, verificações atuais são serializadas com a coleta periódica e a recuperação não é uma garantia temporal. Não interrompe inferências em andamento, não faz novas tentativas automáticas, nova concorrência, troca automática de runtime, reserva global, histerese de roteamento, corte térmico contínuo nem alteração do sistema. CLI/acesso direto ao runtime permanecem fora da proteção da API. Valide com pressão simulada ou limiares ajustados, não superaquecimento deliberado.

### Escalonador ciente de recursos (experimental, opcional)

Por padrão, a admissão existente de uma inferência ativa pela API não muda. A seção opcional `concurrency` de nível superior exige Desktop Guard adaptativo, pelo menos dois runtimes nomeados, associações PCI distintas e explícitas e orçamentos inteiros positivos de RAM/VRAM em MiB para todos os runtimes. Por exemplo, a sintaxe a seguir é ilustrativa, não uma recomendação de valores: `{"concurrency":{"enabled":true,"runtime_budgets":{"nvidia":{"ram_mib":1024,"vram_mib":2048},"amd":{"ram_mib":1024,"vram_mib":2048}}}}`. O operador deve escolher orçamentos de acordo com modelos/contexto reais e folga medida. Reinicie a API após alterar a configuração.

O controlador experimental permite até duas vagas de runtimes distintos selecionados explicitamente, uma por runtime (e portanto por associação PCI configurada). Roteamento automático permanece exclusivo, usa a ordenação existente e nunca repete ou redireciona a execução. Preserva-se prioridade/FIFO estrita, quatro vagas pendentes, uma reservada contra admissão não foreground e espera de 30 segundos. Uma cabeça de fila bloqueada pode deixar outra vaga ociosa; sem preempção. Vagas incluem validação/verificações do Guard e geração, não apenas processamento efetivo.

Antes do envio, exige endpoint disponível historicamente validado com modelo autorizado instalado, aprovação do Guard adaptativo e leituras numéricas atuais. Sob trava no processo, compara RAM disponível com o mínimo do Guard mais orçamento declarado de RAM deste runtime e todos os outros orçamentos ativos confirmados. Compara VRAM livre alvo com mínimo do Guard mais orçamento de VRAM do alvo. Leituras ausentes ou folga insuficiente recusam geração (HTTP 503). Essa contabilização deliberadamente conservadora pode contar duas vezes memória já refletida nas leituras. Não é previsão de adequação do modelo, alocação rígida pelo SO ou pool unificado de memória GPU. Consultas diagnósticas ao endpoint podem ocorrer antes das verificações, mas nenhum prompt é enviado em caso de recusa. Todas as vagas adquiridas são liberadas no finally. O endpoint do escalonador acrescenta runtimes ativos, indicador de exclusividade automática, reservas e indicador de incerteza de execução no modo paralelo. O diário registra metadados de reserva/recusa/liberação com IDs correspondentes para reservas confirmadas, nunca corpos de prompts/respostas. O registro de liberação é por melhor esforço caso armazenamento fique indisponível.

Erro de geração do Ollama ou exceção inesperada durante a geração trava o estado de incerteza neste processo e recusa novas admissões (inclusive solicitações aguardando), pois falha do cliente não comprova término do trabalho no backend. Trabalho já admitido/reservado pode concluir; não há cancelamento. A trava não é persistente: verifique todos os runtimes ociosos e investigue falhas antes de reiniciar a API; reiniciar por si só não encerra trabalho no backend. CLI/Ollama direto e outros processos da API ficam fora desses controles. Use apenas um processo controlador da API e evite inferências externas durante a concorrência experimental. Inferência simultânea real nas GPUs, frametimes e folga de memória exigem validação supervisionada; testes com mocks não validam hardware. Não inclui histerese do roteamento automático, carregamento do ambiente, mudanças de drivers/sistema ou corte térmico.

### Identidade física da GPU (PR #27)

A admissão por GPU física verifica agora identidades PCI canônicas, não apenas nomes de runtimes. Nomes alternativos no mesmo PCI não podem ocupar dois slots internos, mesmo antes da reserva de memória. Reservas exigem telemetria atual do alvo com identidade PCI correspondente; leituras duplicadas do mesmo PCI canônico são consideradas desconhecidas, sem sobrescrita. O escalonador expõe `active_gpu_pci_addresses` e `gpu_pci_address` em cada reserva. Mapeamentos Ollama públicos continuam distintos; admissão multimotor exige opção separada. Não é lease de GPU entre processos ou prova de execução efetiva no dispositivo.

Validação de referência do PR #27 ([relatório](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): duas solicitações Ollama bem-sucedidas com reservas sobrepostas em PCIs distintos, 91,516 s no total, geração de 89,43 tokens/s NVIDIA e 114,28 AMD. Liberações correspondentes, inventários Ollama vazios e configuração/inventário original de contêineres preservados. A verificação prévia recusou RAM insuficiente antes do despacho; fechar aplicativos não utilizados recuperou a folga. Sem telemetria de computação simultânea ou medição de frametime.

A concorrência multimotor experimental (PR #28) fica desativada por padrão. Defina explicitamente `managed_execution.mixed_concurrency` como true juntamente com `managed_execution.enabled` e `concurrency.enabled`. Exige Desktop Guard adaptativo, duas GPUs Ollama distintas mapeadas, alternativas gerenciadas nessas GPUs e orçamentos positivos completos para os dois catálogos. A API combina orçamentos Ollama e de início gerenciado para admissão por PCI físico no processo; no máximo duas GPUs distintas e uma vaga de contêiner gerenciado, com roteamento automático ainda exclusivo e somente Ollama. O início gerenciado reserva o orçamento integral antes da construção e revalida RAM agregada, VRAM alvo, identidade PCI e atualidade no início efetivo. A geração exige novo guard atual e confirmação de despacho. As verificações gerenciadas exigem inventários Ollama completos, com a GPU mapeada correspondente vazia; inventário completo não vazio na outra GPU mapeada é permitido. Novos despachos Ollama são recusados durante transições de início/limpeza gerenciada; uma solicitação já autorizada na outra GPU pode continuar. Um contêiner gerenciado pronto é o único contêiner rotulado permitido durante despacho Ollama na outra GPU. Com residência desativada, a limpeza é obrigatória antes do sucesso gerenciado e da liberação da vaga. Incerteza de limpeza e falha Ollama após confirmação bloqueiam admissão compartilhada, mantendo a limpeza gerenciada própria. Sem retry automático, cancelamento ativo, contêineres gerenciados simultâneos, lease entre processos ou prova da GPU efetivamente utilizada pelo Ollama; residência gerenciada opcional descrita abaixo. Verifique os mapeamentos dos backends de forma independente e exclua cargas externas. O operador deve configurar explicitamente os orçamentos experimentais; não são alocações rígidas. Validação física multimotor de referência concluída ([relatório do PR #28](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): ambas as combinações Ollama/llama.cpp entre GPUs retornaram respostas locais bem-sucedidas, com liberações correspondentes, configuração permanente intacta e limpeza verificada. O reteste em prioridade foreground observou 39 amostras com duas reservas, sete com ambas as GPUs acima de 20% de utilização. O HTTP 503 gerenciado anterior foi investigado; prompts mais curtos terminaram naturalmente nos dois motores, mas a causa original permanece não confirmada. Comprimentos de prompts diferentes e telemetria amostral não estabelecem ganho comparativo, estabilidade prolongada ou proteção do frametime.

Residência gerenciada experimental (PR #29): defina `managed_execution.resident_idle_seconds` como inteiro de 1 a 30 apenas no modo multimotor explicitamente habilitado. Zero (padrão) preserva a destruição por solicitação e o comportamento existente da API. Um gerenciador llama.cpp próprio pode permanecer após resposta bem-sucedida; o mesmo runtime explícito e alias autorizado podem reutilizá-lo com novas verificações de dispositivo, inventário, guard e despacho. O prazo ocioso usa relógio monotônico e é renovado após geração bem-sucedida. Reservas ociosas continuam contabilizando todo o orçamento declarado de RAM e excluem o mesmo PCI físico e qualquer segundo runtime gerenciado; roteamento automático continua exclusivo e somente Ollama. Ollama na outra GPU pode executar, sujeito ao guard, à admissão e às verificações de ciclo de vida. O escalonador expõe `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` e `resident_reservations`; `reservations` inclui reservas ativas e ociosas, enquanto as contagens ativas excluem as ociosas. A obtenção exclusiva para limpeza ocupa temporariamente a vaga. O monitor no processo verifica a cada segundo e tenta remover por expiração, tarefa concorrente na fila, pressão do guard em background/telemetria indisponível ou incerteza compartilhada. A remoção não é prazo exato nem corte contínuo e nunca interrompe inferência ativa. Se uma solicitação obtiver gerenciador já expirado, é recusada e limpa sem retry. Encerramento normal da API aguarda handlers, para o monitor e limpa contêineres ociosos próprios; crash pode deixar órfãos rotulados sem adoção automática. Falha de limpeza ativa bloqueio compartilhado por incerteza; sem retry automático. Durante transições de monitor/limpeza novos despachos Ollama podem ser recusados. `keep_alive_seconds` por solicitação continua não suportado para runtimes gerenciados; exige-se esta opção separada de configuração. Com métricas opcionais, `managed_reused` indica reutilização, tempo de início é zero na reutilização e `managed_cleanup_ms` é null quando a limpeza é adiada para depois da resposta; permanência real pode ser menor ou inexistente. Somente metadados do ciclo de vida são registrados. Sem roteamento automático de modelos gerenciados residentes, recurso de cache de prompt, garantia de alocação de memória pelo SO ou segunda vaga gerenciada. Validação física de residência pendente.

### Limites de segurança da admissão adaptativa

A coleta adaptativa espera no máximo quatro segundos por chamada ao coletor após adquirir a trava do gerenciador. Uma chamada expirada pode permanecer em uma thread daemon; apenas uma coleta por gerenciador pode ficar pendente, resultados tardios são descartados e nenhuma chamada substituta inicia até a anterior terminar. Erros inesperados de coleta/observação invalidam atomicamente os créditos de recuperação e as épocas de decisões pendentes; o texto das exceções não é retido. Observações lentas e encerramento recusam novas decisões adaptativas. A idade periódica é medida desde o início da coleta, não sua conclusão. O encerramento aguarda a thread periódica por no máximo cinco segundos; isso não termina à força um coletor travado nem garante a duração do encerramento de todo o servidor. O socket de escuta é fechado em finally mesmo se a limpeza do monitor falhar.

Na inferência adaptativa, as leituras atuais expiram cinco segundos após o início da coleta. A reserva paralela verifica essa idade sob a trava de admissão; após o registro da reserva e as verificações de armazenamento, revalida idade e época de falha antes da geração. O despacho paralelo também confirma autorização de uso único sob a mesma trava do estado de incerteza. Decisões expiradas ou invalidadas e incerteza recém-ativada recusam geração com HTTP 503 e liberam a vaga/reserva; a recusa do despacho tem códigos fixos registrados no diário. Timestamps monotônicos absolutos e épocas internas não são persistidos pela API HTTP. Sem nova coleta/tentativa automática. A autorização é uma fronteira lógica, não transmissão atômica pela rede: falha posterior não cancela trabalho já autorizado. Leituras ainda podem mudar entre verificações; sem corte contínuo de hardware, garantia rígida de memória ou proteção contra processos externos. A trava do gerenciador serializa a coleta e pode atrasar outras solicitações. Diagnósticos diretos e coletores não adaptativos não são cobertos por esse prazo. O modo paralelo permanece desativado por padrão.

### Fronteira final de despacho

A inferência adaptativa pela API revalida a idade da observação original, a época de falha e a disponibilidade do armazenamento depois de validar versão, modelo instalado e metadados GGUF do Ollama, após serializar o corpo da geração e imediatamente antes de chamar o transporte HTTP local de geração. A função interna opcional confirma o despacho paralelo sob a ordem de travas gerenciador-depois-admissão; nenhuma operação de rede ocorre sob essas travas. Recusas conhecidas antes do envio retornam HTTP 503 com códigos fixos, registram a recusa de despacho e liberam a admissão/reserva sem ativar incerteza de execução. Erros de metadados antes da autorização não ativam incerteza; erros posteriores à autorização ativam-na conservadoramente. Sem nova coleta, repetição ou cancelamento automático. É uma fronteira lógica antes da chamada HTTP, não envio atômico no socket ou proteção contínua de hardware; mudanças após autorização e cargas externas permanecem fora da garantia. A época de falha não acompanha toda nova observação de pressão. O comportamento não adaptativo e da CLI direta permanece inalterado.

### Resident Model Manager — inventário somente de leitura

Consulte `GET /v1/residency` para o runtime padrão configurado ou `GET /v1/residency/{name}` para um runtime explícito. Cada solicitação consulta somente o `GET /api/ps` local do respectivo serviço Ollama ([referência da API](https://docs.ollama.com/api/ps)); sem geração, download, descarregamento, coleta periódica ou escrita no diário. As verificações existentes de requisição loopback e armazenamento continuam aplicáveis. Exemplo: `curl --noproxy '*' -fsS http://127.0.0.1:8765/v1/residency/amd`.

A resposta informa runtime, estado, contagens de modelos reportados e omitidos e metadados permitidos: nome:tag local explícito, se o nome está autorizado pela configuração, tamanho e VRAM em bytes informados pelo runtime, timestamp de expiração em UTC e comprimento de contexto. Valores numéricos/timestamps inválidos ou ausentes ficam null. Nomes não suportados (inclusive sem tag), entradas remotas, nomes divergentes e duplicatas são omitidos e contabilizados; metadados brutos não são encaminhados. São aceitas no máximo 128 entradas e o limite existente de 2 MiB na resposta do backend. Estado available significa que o relatório aceito está completo; partial indica dados ausentes, inválidos ou omitidos. O total de VRAM reportada fica null se houver entradas omitidas ou VRAM desconhecida; lista realmente vazia informa zero. Lista indisponível ou malformada retorna HTTP 503 com inventário desconhecido (null), não uma lista vazia; runtime desconhecido retorna HTTP 404. Relatório disponível ou parcial retorna HTTP 200.

Residência é uma observação pontual, não prova de computação ativa, identidade do modelo, alocação em GPU específica, alocação incremental real, expiração futura ou descarregamento seguro. Tamanho reportado não estima RAM adicional necessária. Não subtraia a VRAM residente reportada dos orçamentos de admissão: a telemetria de hardware já considera o uso atual e a alocação futura de contexto pode variar. Escalonador, roteamento, orçamentos, política keep-alive e todos os limites de segurança permanecem inalterados. Não há coordenação entre processos ou controle automático do ciclo de vida de modelos nesta etapa de inventário.

### Permanência explícita limitada de modelos

Um inteiro JSON opcional `keep_alive_seconds` de 1 a 300 é aceito em `POST /v1/inference`. Exemplo: acrescente `"keep_alive_seconds": 30` a uma solicitação de geração autorizada válida. A omissão preserva o padrão do runtime (o adaptador não envia keep_alive); null explícito, booleanos, strings, frações, zero, negativos e valores fora do intervalo retornam HTTP 400 antes do acesso ao backend. O adaptador encaminha segundos válidos como `keep_alive` do Ollama somente no payload normal de geração, após validação local do modelo e com as proteções de despacho existentes. Não são introduzidos carregamento/descarregamento arbitrário, permanência infinita, flag CLI, nova coleta periódica, retry automático ou desconto na admissão. O intervalo solicitado é consultivo ao Ollama, não garantia de residência, instante de expiração, memória livre ou coordenação de processos externos. Valide comparando `/v1/residency/{name}` com `/api/ps` após uma inferência curta supervisionada e depois da expiração natural; sem estresse deliberado ou descarregamento forçado. Intervalos explícitos validados nos dois runtimes de referência ([PR #17](https://github.com/MarceloG0m3s/OpenHybridAI/pull/17#issuecomment-7265578247)). O inventário inicial foi validado até a expiração natural nas duas GPUs de referência ([PR #16](https://github.com/MarceloG0m3s/OpenHybridAI/pull/16#issuecomment-7265260727)).

### Roteamento automático ciente de residência (experimental, opcional)

Acrescente `"auto_route": true, "prefer_resident": true` a uma inferência local normal com Desktop Guard adaptativo habilitado. O booleano é false por padrão e, quando true, não pode ser combinado com runtime explícito. Não exige mudança de configuração nem flag CLI. A API conserva a vaga automática exclusiva no modo paralelo. O roteador consulta residência somente de leitura de endpoints historicamente validados e autorizados antes de coletar telemetria, filtra candidatos pela política normal do Desktop Guard da prioridade solicitada e, em modo paralelo, pelos orçamentos integrais de RAM/VRAM mais as margens de proteção. Um relatório completo de um único modelo residente correspondente e autorizado, com expiração mais de dez segundos no futuro, serve apenas como preferência de ordenação. Entre candidatos com exatamente a mesma utilização observada de GPU, essa preferência precede os desempates existentes de VRAM livre/runtime padrão. Residência ausente, inválida, parcial, expirada ou indisponível não gera preferência. Telemetria e residência podem mudar; proteções adaptativas/frescas, reserva integral, autorização final de transporte e verificações de incerteza existentes continuam determinantes. Sem retry, descarregamento, fallback automático de roteamento após despacho, desconto de recursos ou garantia de residência. O modo sequencial mantém a proteção normal existente (sem nova reserva paralela). Consultas loopback adicionais podem aumentar a latência de roteamento; opção experimental ainda requer validação no hardware.

Dois pares cold/warm sequenciais supervisionados por runtime de referência (Qwen3 4B, contexto 4096, permanência 60 s) observaram NVIDIA cold 11,688/11,678 s contra warm 1,881/1,990 s; AMD cold 7,931/11,291 s contra warm 1,477/1,817 s. Pico de VRAM adicional amostrado cold/warm: NVIDIA 3139/0 MiB, AMD até 3298,93/5,55 MiB; maiores quedas warm observadas de RAM disponível 91,04 MiB e 189,09 MiB. Segunda rodada com prompts diferentes, sem igualdade de contagem de tokens; 5–7 amostras warm, sem medição contínua do pico, cache e carga do host permanecem fatores de confusão. As interfaces de residência e keep_alive do Ollama não estabelecem uma garantia condicional de despacho sem recarregamento; não use essas observações para reduzir reservas. A redução efetiva de orçamento ciente de residência permanece adiada até validar um contrato confiável do runtime.

### Segundo motor experimental e ciclo de vida supervisionado

O adaptador interno llama.cpp foi validado na RTX 2060 CUDA e RX 6800 Vulkan via socket Unix nativo ([PR #21](https://github.com/MarceloG0m3s/OpenHybridAI/pull/21#issuecomment-7268235786)). O gerenciador interno supervisionado é configurável pelo catálogo gerenciado separado, e despachável somente pela opção experimental explícita da API, não pela CLI; consulte a [arquitetura](../ARCHITECTURE.md). Autorização explícita do operador e verificações do guard continuam obrigatórias; ciclo de vida supervisionado validado nas duas GPUs de referência ([PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384)). Sem carregamento automático de modelos, fallback em nuvem ou recuperação após crash; concorrência multimotor exige opção experimental separada.

#### Catálogo de runtimes gerenciados (experimental)

Acrescente a seção opcional de nível raiz junto das configurações `ollama` existentes. O exemplo é ilustrativo: substitua ID da imagem, caminho absoluto dentro dos ativos configurados, hash, build e PCI por valores aprovados pelo operador. CUDA usa `backend: "cuda"` e UUID explícito `GPU-...` como `device`, com endereço PCI declarado separadamente; o carregador não valida a correspondência. Todos os campos exceto startup_timeout e cuda_cache_enabled são obrigatórios. Campos desconhecidos, PCI/dispositivo duplicado no catálogo, nomes conflitantes, aliases cloud, caminhos fora dos ativos e IDs de imagem não fixos são recusados. Uma definição gerenciada por GPU; compartilhar PCI com alternativa Ollama é permitido, mas não autoriza uso simultâneo. Padrão, roteamento automático e concorrência paralela existentes se aplicam somente ao Ollama. Catálogo vazio/omitido significa nenhum runtime gerenciado. Carregamento da configuração e construção do gerenciador não operam contêineres, calculam hash de modelos ou consultam dispositivos. Sem despacho público ou início automático a partir do catálogo sozinho. O diretório de runtime é fornecido pelo chamador supervisionado na construção. Início e geração reais exigem autorização separada.

```json
{
  "managed_runtimes": {
    "llama-amd": {
      "engine": "llama.cpp",
      "image_id": "<64 lowercase hex characters / 64 caracteres hex minúsculos>",
      "model_file": "/absolute/assets/model.gguf",
      "model_sha256": "<64 lowercase hex characters / 64 caracteres hex minúsculos>",
      "model_alias": "qwen:4b",
      "backend": "vulkan",
      "device": "0000:2d:00.0",
      "gpu_pci_address": "0000:2d:00.0",
      "expected_build": "b12843-918fe468d",
      "startup_timeout": 240
    }
  }
}
```

#### Admissão gerenciada explícita pela API (experimental, opcional)

A opção `managed_execution` habilita runtimes gerenciados com nome explícito somente em `POST /v1/inference`. Exige Desktop Guard adaptativo e orçamentos positivos de RAM/VRAM em MiB para iniciar cada definição gerenciada. No modo gerenciado sequencial padrão, todas as inferências da API compartilham uma vaga desde a admissão até a limpeza; a opção multimotor separada está descrita acima. Solicitações gerenciadas exigem alias autorizado exato; keep_alive_seconds é recusado, residência permanece não suportada e seleção padrão/automática continua somente Ollama e geração direta pela CLI usando esta configuração é recusada enquanto habilitada. Antes da criação, imediatamente antes do início e da geração, verifica fornecedor/driver PCI local (e UUID CUDA–PCI via nvidia-smi), exige inventários de residência de todos os Ollama configurados completamente vazios no modo sequencial (modo multimotor usa as verificações por PCI acima), verifica inventário esperado de contêineres rotulados, coleta métricas atuais do guard e confirma idade/época. O início acrescenta os orçamentos às margens do guard e recusa utilização da GPU alvo acima de 20% ou desconhecida. Com residência gerenciada desativada, cada solicitação inicia, gera e remove um contêiner; não retorna sucesso antes de confirmar a limpeza. Falha de limpeza retém o gerenciador e bloqueia todas as inferências da API no processo; erro Ollama após autorização também ativa bloqueio nesse modo opcional. Após reinício, contêineres rotulados restantes bloqueiam despacho; sem adoção automática, retry, descarregamento forçado ou fallback cloud. Registra somente metadados operacionais, não prompts ou respostas; chaves Unix transitórias não são persistidas como validação reutilizável. O status do guard inclui aliases gerenciados somente quando habilitado e /v1/runtimes apresenta catálogo gerenciado separado, apenas de configuração. São verificações consultivas, não reserva rígida, lease de GPU entre processos, identidade autenticada do backend ou corte térmico contínuo. O operador confiável deve excluir outros processos da API, CLI direta, clientes de backend e outras cargas de GPU; inventário Ollama vazio não comprova exclusividade física. O gerenciador desativa rotulagem SELinux dos contêineres rootless, reduzindo o isolamento. Integração física sequencial pela API validada nas duas GPUs de referência ([PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579)).

Exemplo para catálogo contendo apenas llama-amd; inclua orçamento para cada nome gerenciado configurado. Desabilitado por padrão. Valores ilustrativos, não universalmente seguros. Use runtime explícito, por exemplo `{"runtime":"llama-amd","model":"qwen:4b","prompt":"Exemplo"}`. Use o alias configurado. Não execute CLI direta ou clientes externos dos backends durante a operação gerenciada.

```json
{
  "managed_execution": {
    "enabled": true,
    "startup_budgets": {
      "llama-amd": {"ram_mib": 3072, "vram_mib": 4096}
    }
  }
}
```

#### Cache persistente de compilação CUDA (experimental, opcional)

A opção por definição `cuda_cache_enabled: true` (booleano, padrão false) habilita cache persistente de compilação CUDA somente no backend CUDA gerenciado. Carregar configuração e construir gerenciador continuam sem consultar hardware ou criar cache. Durante início supervisionado, após verificações normais de modelo/imagem/dispositivo, `cuda_cache.py` consulta UUID da GPU selecionada e versão do driver do host com nvidia-smi local e timeout. Deriva namespace SHA-256 da versão do esquema, UUID da GPU, versão do driver, ID fixo da imagem e build esperado. O diretório de estado deve existir, ser canônico e passar pelo Storage Guard; exige pelo menos 5 GiB livres. Diretórios dedicados `state_dir/cuda-cache/<namespace>` devem ser canônicos, pertencentes ao usuário e modo 0700. Conteúdo existente é verificado quanto a proprietário diferente, escrita por grupo/outros, links simbólicos, arquivos com hardlinks, entradas especiais e mudança de sistema de arquivos. Somente o namespace selecionado é montado em leitura/escrita em `/cuda-cache` com valores fixos `CUDA_CACHE_DISABLE=0`, `CUDA_CACHE_PATH=/cuda-cache`, `CUDA_CACHE_MAXSIZE=4294967296`. Sem caminhos/opções arbitrários, sem operações de cache para definições desabilitadas ou Vulkan, sem retenção de modelos, sem alteração de admissão ou autorização de geração. Preparação insegura/indisponível recusa início sem fallback. Cache permanece após remover o contêiner e namespaces antigos são preservados; desabilitar não exclui arquivos. O limite de 4 GiB é configuração do driver, não quota rígida de disco; o espaço total entre namespaces pode crescer. Conteúdo do cache é código compilado de imagem/driver confiáveis; verificações de proprietário/caminho não autenticam conteúdo nem eliminam corridas em hierarquia confiável. Sem exclusão automática, bloqueio entre processos ou recuperação, sem garantia de ganho para outros modelos/drivers. Resultado experimental de referência ([relatório](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7297345734)) utilizou três ensaios sequenciais de ciclo de vida isolado com dois prompts cada: referência 100,031 s, cache vazio 97,659 s, cache reutilizado 9,481 s, 15 arquivos / 24.442.144 bytes. Prefill do primeiro prompt de 43.297,03 para 161,06 ms (35 tokens), geração de 88,61 para 90,72 tokens/s. Evidência forte de latência a frio associada ao cache, não perfilamento direto ou benchmark universal; validação integrada pela API concluída ([PR #25](https://github.com/MarceloG0m3s/OpenHybridAI/pull/25#issuecomment-7298859210)): 96,278 s frio e 11,497 s aquecido, redução de 88,06%, mesmos 15 arquivos e namespace, limpeza sequencial confirmada.

Acrescente `"cuda_cache_enabled": true` dentro de uma definição CUDA gerenciada existente (não na raiz). Mantenha demais campos e requisitos de execução gerenciada. A API informa a opção declarada no catálogo gerenciado separado, não acertos reais do cache. Para desabilitar, use false ou omita o campo. Nenhum cache é removido automaticamente.

#### Benchmark comparável de runtimes (experimental)

O booleano opcional `include_metrics: true` em `POST /v1/inference` acrescenta `metrics.backend` a respostas bem-sucedidas: contagem de tokens de prompt avaliados/gerados reportada pelo backend, duração de avaliação/geração em milissegundos, tokens/s calculados e duração de carga/total Ollama quando disponível. Usa `timings` nativo do llama.cpp, não substituição por usage OpenAI. Métricas ausentes/inválidas são null, nunca estimadas ou preenchidas com zero. Respostas gerenciadas acrescentam `managed_startup_ms`, `managed_generation_ms`, `managed_cleanup_ms` medidos; incluem verificações do ciclo de vida, não tempos puros de carga do modelo ou kernels. Métricas não alteram argumentos de geração, autorização, registros ou esquema padrão de resposta. Sucesso continua exigindo limpeza gerenciada confirmada.

O executor experimental (`PYTHONPATH=src python3 -m openhybridai.benchmark --model <alias-local> --runtime nvidia --runtime amd --runtime llama-nvidia --runtime llama-amd --rounds 3 --confirm-exclusive`) executa a API local real em porta loopback temporária usando configuração/estado protegidos fornecidos pelo operador. Use diretórios temporários dedicados, dois Ollama e dois runtimes gerenciados nas mesmas duas GPUs, mesmo alias local autorizado, hashes GGUF gerenciados iguais, guard adaptativo, admissão sequencial, orçamentos explícitos e cache CUDA persistente habilitado. Encerre outras APIs, clientes de backend, jogos e cargas de GPU antes. O operador deve verificar independentemente artefato Ollama e configuração do backend; aliases iguais não comprovam pesos ou templates iguais. Três prompts fixos em português são aquecidos uma vez em cada runtime, seguidos por três rodadas comparáveis com ordem alternada (12 aquecimentos + 12 solicitações medidas). Cada solicitação começa com residência Ollama completamente vazia e sem contêiner gerenciado rotulado, aguarda recuperação dos recursos e usa prioridade background. Ollama usa permanência de um segundo e aguarda liberação natural; runtimes gerenciados criam/removem contêineres normalmente. Sem retry automático, descarregamento forçado, nuvem, escrita na configuração permanente ou concorrência. O executor imprime registros JSON sem conteúdo de prompts/respostas, medianas, mínimo/máximo e contagens válidas. A latência inclui verificações da API e limpeza gerenciada, mas exclui recuperação anterior e liberação Ollama posterior à resposta. Amostragem durante solicitação com intervalo de um segundo entre coletas informa máximos/mínimos observados e média de watts amostrados, não energia em joules, picos reais ou frametime do desktop. Amostragem gera overhead. Cache aquecido/modelo descarregado não equivale a máquina fria, modelo residente ou carga de tokens rigorosamente idêntica. Parâmetros de amostragem/geração e templates podem diferir. Benchmark de referência concluído ([PR #26](https://github.com/MarceloG0m3s/OpenHybridAI/pull/26#issuecomment-7300725987)): 12 aquecimentos e 12 solicitações medidas, pesos GGUF idênticos verificados, três prompts comparáveis por runtime, modelos descarregados e caches aquecidos. Mediana de latência da API / tokens gerados por segundo: Ollama CUDA 5,584 s / 91,49, Ollama ROCm 2,915 s / 116,31, llama.cpp CUDA 8,607 s / 91,51, llama.cpp Vulkan 6,619 s / 136,64. Inventários vazios e configuração preservada após limpeza. Resultados de solicitações curtas nesta estação, não ranking universal; sem medição de frametime ou energia.

## 5. Critérios de aceitação

- Os diagnósticos executam sem privilégios elevados e não modificam o sistema.
- A descoberta de GPUs informa fabricante, identidade PCI e driver quando disponíveis.
- Um dispositivo identificado não é automaticamente classificado como backend de inferência validado.
- A disponibilidade do Ollama é diferenciada da validação por inferência bem-sucedida.
- A inferência local pode ser solicitada explicitamente pela CLI ou pela API limitada ao loopback.
- A política rejeita execução em nuvem, inclusive quando um solicitante pede um provedor remoto.
- A API escuta somente em 127.0.0.1.
- Os eventos persistidos contêm metadados operacionais, não prompts nem conteúdo das respostas geradas.
- Tarefas em primeiro plano são ordenadas antes das tarefas em segundo plano no escalonador.
- Os caminhos de armazenamento podem ser alterados sem depender de nomes como /dev/sdX.
- Os testes unitários e o CI passam nas versões de Python suportadas.
- As limitações conhecidas e os resultados de validação do hardware e software de referência estão documentados.

## 6. Estratégia de entrega

Implementar em pull requests pequenos. Cada pull request deverá incluir testes focados e não poderá ser integrado sem aprovação do responsável pelo projeto. A aprovação dos testes unitários não substitui a validação na estação Bazzite de referência.
