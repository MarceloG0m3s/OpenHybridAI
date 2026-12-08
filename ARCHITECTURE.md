# OpenHybridAI — Architecture / Arquitetura

**Technical architecture proposal / Proposta de arquitetura técnica**  
**Status / Estado:** Draft — early development / Rascunho — desenvolvimento inicial  
**Document version / Versão do documento:** 0.2

> **Important / Importante**
>
> This document describes the intended architecture and engineering direction of OpenHybridAI. It does not claim that every component, integration, or behavior is already implemented.
>
> Este documento descreve a arquitetura pretendida e a direção de engenharia do OpenHybridAI. Ele não afirma que todos os componentes, integrações ou comportamentos já estejam implementados.

---

## Contents / Sumário

- [1. English](#1-english)
  - [1.1 Purpose and scope](#11-purpose-and-scope)
  - [1.2 Architecture principles](#12-architecture-principles)
  - [1.3 System context](#13-system-context)
  - [1.4 Logical components](#14-logical-components)
  - [1.5 Workload lifecycle](#15-workload-lifecycle)
  - [1.6 Hybrid and cloud authorization](#16-hybrid-and-cloud-authorization)
  - [1.7 Hardware and execution backends](#17-hardware-and-execution-backends)
  - [1.8 Scheduling and desktop protection](#18-scheduling-and-desktop-protection)
  - [1.9 Storage and persistence](#19-storage-and-persistence)
  - [1.10 Observability and diagnostics](#110-observability-and-diagnostics)
  - [1.11 Security and privacy](#111-security-and-privacy)
  - [1.12 Deployment and operation](#112-deployment-and-operation)
  - [1.13 Failure handling](#113-failure-handling)
  - [1.14 Implementation sequence](#114-implementation-sequence)
  - [1.15 Open decisions](#115-open-decisions)
- [2. Português](#2-português)
  - [2.1 Objetivo e escopo](#21-objetivo-e-escopo)
  - [2.2 Princípios de arquitetura](#22-princípios-de-arquitetura)
  - [2.3 Contexto do sistema](#23-contexto-do-sistema)
  - [2.4 Componentes lógicos](#24-componentes-lógicos)
  - [2.5 Ciclo de vida de uma tarefa](#25-ciclo-de-vida-de-uma-tarefa)
  - [2.6 Autorização híbrida e uso da nuvem](#26-autorização-híbrida-e-uso-da-nuvem)
  - [2.7 Hardware e backends de execução](#27-hardware-e-backends-de-execução)
  - [2.8 Escalonamento e proteção do desktop](#28-escalonamento-e-proteção-do-desktop)
  - [2.9 Armazenamento e persistência](#29-armazenamento-e-persistência)
  - [2.10 Observabilidade e diagnósticos](#210-observabilidade-e-diagnósticos)
  - [2.11 Segurança e privacidade](#211-segurança-e-privacidade)
  - [2.12 Implantação e operação](#212-implantação-e-operação)
  - [2.13 Tratamento de falhas](#213-tratamento-de-falhas)
  - [2.14 Sequência de implementação](#214-sequência-de-implementação)
  - [2.15 Decisões em aberto](#215-decisões-em-aberto)

---

# 1. English

## 1.1 Purpose and scope

OpenHybridAI is intended to be a local-first control and orchestration layer for AI workloads on personal workstations. It should help users discover hardware, identify usable execution backends, select where workloads run, and understand resource and cost implications.

The system targets heterogeneous environments, including workstations with AMD and NVIDIA GPUs. Local execution is the preferred path. Cloud execution is optional and must remain under explicit user control.

The architecture separates policy decisions, workload scheduling, hardware discovery, and inference runtimes. These boundaries should allow components to evolve without binding the project to one GPU vendor, inference engine, or cloud provider.

### Initial scope

- Read-only system and hardware discovery.
- Detection of relevant drivers and compute runtimes.
- A normalized description of backend capabilities.
- Integration with local inference runtimes.
- Workload classification and policy evaluation.
- Local-first workload scheduling and routing.
- Optional cloud execution with explicit authorization.
- User-defined cloud spending limits.
- Desktop responsiveness and background workload management.
- Persistent configuration, state, and operational data.
- Diagnostics and workload observability.

### Non-goals and limitations

The initial architecture does not assume:

- That VRAM from different GPUs can be combined into one memory pool.
- That models can automatically be split across AMD and NVIDIA GPUs.
- That every model or runtime supports every device.
- That a detected device is automatically a usable inference backend.
- That cloud execution is enabled by default.
- That candidate technologies are already integrated.
- That one workstation test proves universal compatibility.

These capabilities require separate implementation and reproducible validation before being described as supported.

## 1.2 Architecture principles

### Local-first

Prefer a suitable local backend whenever it can satisfy the workload requirements.

### Cloud by explicit authorization

Cloud is an optional execution route, not an automatic fallback after local failure. Paid cloud requests require explicit authorization under the user's policy.

### Permission by workload category

Cloud permission is evaluated by workload category. Authorization for one category must not silently authorize another. Unknown or unclassified workloads are not eligible for automatic cloud routing.

### User-controlled spending

The user defines the cloud budget. A budget of `R$ 0` prohibits paid cloud execution. If a request cannot be priced with sufficient confidence, it must not be dispatched automatically.

### Desktop-first resource management

Interactive desktop responsiveness has priority over background AI workloads. Scheduling decisions should account for system pressure and avoid making the workstation unusable.

### Hardware and vendor independence

Vendor-specific behavior belongs behind adapters. Core policy and scheduling logic should not depend directly on AMD-only or NVIDIA-only APIs.

### Observable decisions

The system should explain why a workload was selected, deferred, paused, rejected, or routed to a particular backend.

### Safe and reversible operation

Initial discovery is read-only. Changes that affect the host system require explicit user authorization and a clear explanation of their impact.

## 1.3 System context

The diagram shows intended boundaries. It is conceptual and does not represent a completed implementation.

```mermaid
flowchart TB
    USER["User"]
    CLIENTS["AI Applications and Interfaces"]
    CONTROL["OpenHybridAI Control Layer"]
    DISCOVERY["System Discovery"]
    CAPABILITIES["Capability Registry"]
    CLASSIFIER["Workload Classifier"]
    POLICY["Policy Engine"]
    SCHEDULER["Scheduler and Router"]
    LOCAL["Local Runtime Adapters"]
    HARDWARE["AMD / NVIDIA / CPU Backends"]
    CLOUD["Optional Cloud Adapter"]
    STORAGE["Configuration and State"]
    OBS["Observability"]

    USER --> CLIENTS
    CLIENTS --> CONTROL
    CONTROL --> DISCOVERY
    DISCOVERY --> CAPABILITIES
    CONTROL --> CLASSIFIER
    CONTROL --> POLICY
    CLASSIFIER --> POLICY
    POLICY --> SCHEDULER
    CAPABILITIES --> SCHEDULER
    SCHEDULER --> LOCAL
    LOCAL --> HARDWARE
    SCHEDULER --> CLOUD
    CONTROL --> STORAGE
    CONTROL --> OBS
    SCHEDULER --> OBS
```

The control layer coordinates discovery, policy, scheduling, persistence, and observability. It should not reimplement GPU drivers or inference engines. It communicates with supported runtimes through adapters.

Potential user-facing applications and integrations remain candidates for evaluation, not confirmed dependencies.

## 1.4 Logical components

The components may initially run in a single application process. The boundaries are logical and do not require a distributed deployment.

| Component | Responsibility | Status |
|---|---|---|
| System Discovery | Detect operating system, hardware, drivers, and runtimes | Implemented |
| Capability Registry | Normalize detected and validated backend capabilities | Implemented |
| Hardware Adapters | Isolate vendor-specific discovery and interfaces | AMD/NVIDIA telemetry implemented |
| Workload Classifier | Describe workload category, requirements, and priority | Initial contract; broader taxonomy planned |
| Policy Engine | Enforce local/cloud permissions and spending rules | NVIDIA Nemotron text API only with per-request approval in progress; other remote use denied |
| Scheduler and Router | Select, defer, pause, resume, or reject workloads | Implemented; concurrency experimental |
| Local Runtime Adapters | Connect to local inference engines | Ollama validated on reference hardware |
| Cloud Adapter | Connect only to explicitly authorized providers | Fixed NVIDIA Nemotron endpoint in progress; general adapter remains under evaluation |
| Desktop Guard | Protect interactive responsiveness | Experimental, opt-in |
| Storage Manager | Persist configuration, state, and operational data | Implemented |
| Observability | Explain decisions and report execution information | Implemented |

### System Discovery and Capability Registry

Discovery collects information such as operating system, kernel, CPU, system memory, GPU identity, driver availability, compute runtimes, device memory, and backend health where supported.

Discovery must distinguish:

- **Detected:** the device or runtime is visible to the system.
- **Available:** the relevant runtime appears installed and accessible.
- **Validated:** a defined test has successfully exercised the capability.

Detection alone must never be treated as proof that a workload can execute.

### Hardware Adapters

Vendor-specific detection and runtime communication should be isolated behind adapters. Initial areas of interest include AMD with `amdgpu` / ROCm and NVIDIA with its driver / CUDA stack. CPU execution may also be available through supported runtimes.

An adapter reports capabilities and errors. It does not make global permission or routing decisions.

### Workload Classifier

Each workload should carry structured metadata:

- Workload category.
- Required runtime and capabilities.
- Approximate resource requirements, when known.
- Foreground or background priority.
- Data sensitivity and remote-processing constraints.
- Whether remote execution is permitted by the task and user policy.

Unknown category or missing metadata must not be interpreted as cloud permission.

### Policy Engine

The policy engine is the authority for authorization and spending decisions. It evaluates user settings, workload category, provider permissions, budget, estimated cost, and data restrictions before any cloud dispatch.

### Scheduler and Router

Physical GPU admission now checks canonical PCI identities rather than runtime names alone. Alternate runtime names on one PCI address cannot occupy two internal admission slots, even before memory reservation. Reservations require fresh target telemetry carrying the matching PCI identity; duplicate readings for the same canonical PCI address are treated as unknown, not overwritten. The scheduler exposes `active_gpu_pci_addresses` and each reservation's `gpu_pci_address`. Public Ollama mappings remain distinct; mixed-engine admission requires a separate opt-in. This is not a cross-process GPU lease or proof of actual backend placement.

PR #27 reference validation ([report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): two successful Ollama requests with overlapping reservations on distinct PCI identities, 91.516 s total, 89.43 NVIDIA / 114.28 AMD generated tokens/s. Matching reservation releases, empty Ollama inventories and unchanged original configuration/container inventory were confirmed. Preflight refused insufficient RAM before dispatch; closing unused desktop applications restored headroom. No simultaneous compute telemetry or desktop frametime measurement.

Experimental mixed-engine concurrency (PR #28) is off by default. Explicitly set `managed_execution.mixed_concurrency` to true along with `managed_execution.enabled` and `concurrency.enabled`. Require adaptive Desktop Guard, two distinct mapped Ollama GPUs, managed alternatives on those GPUs, and complete positive budgets for both catalogs. The API combines the Ollama runtime budgets and managed startup budgets for per-process physical PCI admission; at most two distinct GPUs and one managed container lane, with legacy auto routing still exclusive and Ollama-only. Managed startup reserves the full budget before construction and rechecks aggregate RAM, target VRAM, PCI identity and freshness at actual startup. Generation requires another fresh guard/dispatch commitment. Managed checks require complete Ollama inventories, with the same mapped GPU empty; a complete nonempty inventory on the other mapped GPU is permitted. New Ollama dispatch is refused during managed startup/cleanup transitions; an already authorized opposite-GPU request can continue. A ready managed container is the only allowed labeled container during opposite-GPU Ollama dispatch. With residency disabled, cleanup remains mandatory before managed success and before slot release. Cleanup uncertainty and post-commit Ollama failure latch shared admission, while owned managed cleanup still proceeds. No automatic retry, active cancellation, simultaneous managed containers, cross-process lease or proof of actual Ollama GPU placement; optional managed residency is described below. Verify the backend device mappings independently and exclude external workloads. The operator must explicitly configure experimental budgets; these are not hard allocations. Reference physical mixed-engine validation completed ([PR #28 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): both Ollama/llama.cpp cross-GPU combinations returned successful local responses with matching reservation releases, unchanged permanent configuration and verified cleanup. The foreground-priority retest observed 39 dual-reservation samples, seven with both GPUs above 20% utilization. The earlier managed HTTP 503 was investigated; shorter prompts ended naturally on both engines, but the original failure's root cause remains unconfirmed. Different prompt lengths and sampled telemetry do not establish a comparative speedup, sustained stability or desktop frametime protection.

Experimental managed residency (PR #29): set `managed_execution.resident_idle_seconds` to an integer from 1 to 30 only in explicit mixed-concurrency mode. Zero (default) preserves per-request destruction and existing API behavior. One owned llama.cpp manager may be retained after a successful response; the same explicit runtime and authorized alias may reuse it with fresh device, inventory and guard/dispatch checks. The idle timer uses monotonic time and is renewed after successful generation. Idle reservations continue to count the full declared RAM budget and exclude the same physical PCI and any second managed runtime; legacy automatic routing remains Ollama-only and exclusive. Opposite-GPU Ollama may still run, subject to guard, admission and lifecycle checks. The scheduler exposes `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` and `resident_reservations`; `reservations` includes both active and idle reservations, while active counts exclude idle reservations. A cleanup claim temporarily occupies the slot. The process-local monitor polls every second and attempts eviction on expiry, queued competing work, background guard pressure/unavailable telemetry or shared uncertainty. Eviction is not an exact deadline or continuous cutoff and never preempts active inference. If a request claims an already expired manager, it is refused and cleaned without retry. Graceful API shutdown joins handlers, stops the monitor and cleans owned idle containers; a crash can leave labeled orphans and there is no automatic adoption. Failed cleanup latches shared uncertainty; no automatic retry. During monitor/cleanup transitions new Ollama dispatch may be refused. The request-level `keep_alive_seconds` remains unsupported for managed runtimes; this separate configuration option is required. With opt-in metrics, `managed_reused` indicates reuse, startup time is zero on reuse and `managed_cleanup_ms` is null when cleanup is deferred beyond the response; actual retention may be shorter or absent. Only lifecycle metadata is journaled. No prompt cache feature, OS memory allocation guarantee or second managed lane. Reference physical residency validated ([PR #29 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/29#issuecomment-7427459529)): same owned container and reservation reused, CUDA 97.087 to 1.057 s and Vulkan 6.541 to 0.902 s, both natural expiry and verified graceful shutdown on Vulkan. Single pairs, different output lengths and cold CUDA startup/prefill; not universal speedups or controlled benchmarks.

Experimental intelligent routing (PR #30): send `auto_route: true` and `intelligent_route: true` on `POST /v1/inference`, with parallel admission and adaptive Desktop Guard enabled. Do not combine with `prefer_resident` or an explicit runtime. The default and legacy routes are unchanged. In explicit mixed mode, the configured managed alternatives participate only after a successful managed inference for their exact alias in the same API process, current device verification and compatible complete Ollama inventory. Ollama requires a currently available authorized model and historical backend validation. Request-level keep-alive excludes managed candidates. Ranking checks current PCI identity, guard and memory headroom first (full new budgets; an already owned idle managed reservation remains fully accounted). Among eligible candidates, background/opportunistic prefer non-desktop GPUs; then lower 10-percentage-point utilization bands, confirmed residence, recent measured decode throughput when every finalist has evidence, exact utilization, free VRAM, default runtime and name. History is process-local, at most 128 runtime/model/identity entries with five successful samples each, at least two valid samples of 16 or more generated tokens within 900 seconds; Ollama identity includes its validation key. This is a heuristic, not a latency prediction or controlled benchmark. Diagnostic ranking precedes bounded priority admission; selected-runtime acquisition remains exclusive, including when reclaiming its own idle managed reservation. Other idle managers can be evicted by the existing competing-queue monitor. If conditions change, the ordinary runtime-specific validation, full startup reservation (when new), fresh adaptive guard and final dispatch authorization still apply; no automatic retry or rerouting. A selected event and successful response `routing` expose candidate metadata, exclusions and whether throughput was used, never prompt/response text. No automatic learning persisted across restarts, cloud fallback, active preemption or changes to GUI/security boundaries. Physical routing validation pending.


The scheduler chooses an eligible backend using workload requirements, validated capabilities, current resource availability, desktop protection rules, and policy decisions. It may select, defer, queue, pause, resume, or reject a workload.

### Runtime Adapters

The internal `LocalRuntimeAdapter` structural contract in `runtime_contract.py` defines status, read-only residency, generation, a validation key, and immutable implementation capabilities. The core constructs adapters through `create_runtime` and handles shared `RuntimeAdapterError` and pre-send `DispatchRefused` failures. The Ollama implementation preserves its existing loopback-only transport, explicit allowlists, validation keys and last pre-send hook. The API, CLI, router and configuration loader use the factory. The internal factory can now construct an experimental llama.cpp adapter, and the optional JSON managed catalog stays separate from default/automatic/CLI selection. Explicit managed API execution has a separate experimental opt-in. The factory rejects unimplemented engines rather than falling back. Capability declarations are not evidence of hardware validation or dynamic runtime availability. Before a second engine is enabled, its configuration, capabilities, authorization, failure normalization, endpoint identity and transport-boundary behavior must be implemented and tested; unsupported options must fail before dispatch. Initial llama.cpp adapter: trusted, manually provisioned direct llama-server with literal loopback HTTP or explicit native HTTP over a filesystem Unix socket, explicit absolute server-side GGUF path, exactly one authorized name:tag alias, one slot, offline operation and disabled idle sleep. Checks readiness, reported build, path and loaded model using /health, /props and /v1/models before sending a text-only, non-streamed /v1/chat/completions request (maximum 256 output tokens). An authorization callback is mandatory and runs immediately before generation transport. Non-stop or non-text responses are rejected. Normalized residency and keep-alive are unsupported and fail without sending generation. Validation keys include endpoint, reported build and a hash of the configured alias/path, not file contents. Internally, `create_runtime(engine="llama.cpp", socket_path=..., model_path=..., allowed_models=...)` selects the socket transport instead of `base_url`; both options together are refused. Use an absolute canonical `.sock` path (at most 107 filesystem bytes), with no symlinks, in a trusted parent hierarchy and a private directory owned by the effective user; the socket must also belong to that user. These checks run on each connection. No TCP fallback or DNS resolution occurs. Socket identity uses a hash of the configured socket path distinct from TCP keys; it does not bind an inode or authenticate a server process, and checks are not atomic against replacement. The operator must control the directory hierarchy and server. Direct adapter endpoint configuration is not exposed by API or CLI. Metadata is self-reported, not a proof of identity, GPU placement or offline isolation. PR #21 validated native Unix generation on the reference GPUs; public mixed-engine routing and concurrency remain pending. The local adapter must not be used as a substitute for scheduler/guard authorization. Protocol reference: [llama-server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

The experimental internal `LlamaServerManager` in `lifecycle.py` manages one supervised instance with explicit startup and dispatch callbacks. It verifies guarded assets, GGUF SHA-256, a pinned local image ID, rootless local Podman, private runtime directory, explicit CUDA UUID or Vulkan PCI render device and expected reported build. It creates a unique labeled container without network, with read-only model and private socket bind, and starts only after authorization. It serializes start/generate/stop in the instance, refuses repeat start, and removes only its inspected labeled container by ID. Startup failure attempts cleanup; uncertain dispatch or failed cleanup blocks further generation/start until explicit stop. No automatic restart, download, cross-process locking, crash recovery, hard resource reservation, continuous cutoff or authenticated endpoint lease. Caller supplies actual guard authorization and supervises exclusive GPU use; file hash and filesystem checks are not atomic against replacement. Readiness polling is bounded by per-operation timeouts and a polling deadline, not a hard overall deadline. Supervised lifecycle validated on both reference GPUs ([PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384)); abrupt process failure recovery remains unvalidated.

The optional top-level `managed_runtimes` JSON catalog contains up to eight explicit llama.cpp definitions, with unique names (no collisions with Ollama), distinct declared PCI addresses and backend devices within the catalog, a pinned image ID, absolute model file within configured assets, GGUF SHA-256, alias, expected build and optional startup timeout (1–600 s, default 240) and CUDA cache opt-in. Vulkan device must match the declared PCI address; CUDA UUID-to-PCI correspondence is not verified by configuration and is checked during opt-in managed admission. Ollama and managed definitions may refer to the same physical GPU as alternatives, not independent resources. `load_config` validates declarations without model or hardware access, `select_managed_runtime` selects explicitly, and `create_managed_runtime` constructs a stopped manager. Catalog alone does not enable startup, selection, routing, guard mapping or concurrency budget inclusion. Actual resource checks, model integrity, device access and authorization remain startup/dispatch obligations. See [MVP scope](docs/MVP_SCOPE.md) for schema.

Opt-in `managed_execution` enables explicitly named managed runtimes on `POST /v1/inference` only. It requires adaptive Desktop Guard and positive RAM/VRAM MiB startup budgets for every managed definition. In the default sequential managed mode, all API inference requests share one slot from admission through cleanup; the separate mixed-concurrency opt-in is described above. Managed requests require an exact authorized alias; keep_alive_seconds is refused, residency remains unsupported, and default/auto selection stays Ollama-only and direct CLI generation using this configuration is refused while enabled. Before creation, immediately before startup and immediately before generation, verify local PCI vendor/driver (and CUDA UUID-to-PCI via nvidia-smi), require all configured Ollama residency inventories completely empty in sequential mode (mixed mode uses the PCI-specific checks above), check the expected labeled container inventory, then collect fresh guard metrics and commit age/epoch. Startup adds the configured budgets to guard margins and refuses target utilization above 20% or unknown. With managed residency disabled, one request starts, generates and removes one container; no response success before confirmed cleanup. Failed cleanup retains the manager and latches all API inference off in that process; a post-authorization Ollama error also latches in this opt-in mode. On restart, remaining labeled containers block dispatch; no automatic adoption, retry, forced eviction or cloud fallback. Only operational metadata is journaled, not prompts or responses; transient Unix keys are not persisted as reusable backend validation. The guard status includes managed aliases only while enabled, and /v1/runtimes exposes a separate configuration-only managed catalog. These are advisory checks, not a hard memory reservation, cross-process GPU lease, authenticated backend identity or continuous thermal cutoff. A trusted operator must exclude other API processes, direct CLI, backend clients and unrelated GPU jobs; an empty Ollama inventory is not proof of exclusive device ownership. Rootless container SELinux labeling is disabled by the lifecycle manager; isolation is reduced accordingly. Sequential physical API integration validated on both reference GPUs ([PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579)).

Optional per-definition `cuda_cache_enabled: true` (boolean, default false) enables a persistent CUDA compilation cache only for the managed CUDA backend. Configuration loading and manager construction remain side-effect-free with respect to hardware and cache creation. During supervised startup, after normal model/image/device preflight, `cuda_cache.py` queries the selected GPU UUID and host driver version with a bounded local nvidia-smi call. It derives a SHA-256 namespace from cache schema version, GPU UUID, driver version, pinned image ID and expected build. The state directory must exist, be canonical and pass Storage Guard; at least 5 GiB free is required. Dedicated `state_dir/cuda-cache/<namespace>` directories must be canonical, user-owned and mode 0700. Existing cache contents are checked for foreign ownership, group/world write permission, symlinks, hardlinked files, special entries and filesystem changes. Only the selected namespace is mounted read/write at `/cuda-cache` with fixed `CUDA_CACHE_DISABLE=0`, `CUDA_CACHE_PATH=/cuda-cache`, `CUDA_CACHE_MAXSIZE=4294967296`. No custom cache paths or options, no cache operation for disabled definitions or Vulkan, no model retention, no change to admission or generation authorization. Unsafe/unavailable cache preparation refuses startup without fallback. Cache persists after container removal, and old namespaces are retained; disabling the option does not delete files. The 4 GiB limit is a driver cache setting, not a hard disk quota; total storage across namespaces can grow. Cache contents are executable-code artifacts from a trusted image/driver; ownership and path checks do not authenticate content or eliminate races in a trusted directory hierarchy. No automatic deletion, cross-process locking or recovery, no guarantee of speedup for other models/drivers. Experimental reference result ([report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7297345734)) used three sequential standalone lifecycle trials with two prompts each: baseline 100.031 s, empty cache 97.659 s, reused cache 9.481 s, 15 files / 24,442,144 bytes. First-prompt prefill 43,297.03 to 161.06 ms (35 tokens), decode 88.61 to 90.72 tokens/s. Strong evidence for cache-related cold latency, not direct profiling or a universal benchmark; integrated API validation completed ([PR #25](https://github.com/MarceloG0m3s/OpenHybridAI/pull/25#issuecomment-7298859210)): 96.278 s cold vs 11.497 s warm, 88.06% reduction, same 15 files and namespace, sequential cleanup verified.

An optional boolean `include_metrics: true` on `POST /v1/inference` adds `metrics.backend` to successful responses: backend-reported evaluated prompt/generated token counts, prompt evaluation/generation durations in milliseconds, computed tokens/s, and Ollama load/total durations where available. Native llama.cpp `timings` are used, not OpenAI usage as a substitute. Unavailable/malformed metrics are null, never guessed or zero-filled. Managed responses additionally contain measured `managed_startup_ms`, `managed_generation_ms`, `managed_cleanup_ms`; these intervals include relevant lifecycle checks, not pure model loading or kernel timings. Metrics do not change generation arguments, authorization, journal contents or the default response schema. Success still requires confirmed managed cleanup.

### Cloud Adapter

The cloud adapter is isolated from the core scheduler and may be invoked only after a positive policy decision. LiteLLM and provider-specific integrations may be evaluated, but none is assumed to be enabled by default.

### Desktop Guard

The Desktop Guard observes resource pressure and informs scheduling decisions. The first implementation should favor observation and workload scheduling over aggressive operating-system modifications.

### Storage Manager and Observability

The Storage Manager owns persistent configuration and state boundaries. Observability records decisions, workload status, backend selection, resource information, and errors while respecting privacy requirements.

### Implemented local execution boundary

Loopback local inference API → local policy → explicit/default selection or automatic routing request → priority admission → optional Desktop Guard and resource reservation → selected local adapter → final dispatch authorization immediately before generation transport. The separate NVIDIA Nemotron endpoint accepts only classified text generation after explicit per-request approval; it uses the server-side key, does not persist prompt/response content, and never falls back to local inference. Other remote providers remain denied. SQLite stores operational metadata, not prompt or response bodies. Independent configured runtimes have independent GPU mappings; two-runtime admission is opt-in and advisory, not hard memory allocation. Automatic local routing remains exclusive. No retry, live preemption or continuous cutoff is implemented. Read-only `/v1/residency/{name}` queries Ollama `/api/ps` without modifying residency. Optional `keep_alive_seconds` (1–300) is passed with a normal guarded generation request, not as a separate unload or preload operation. See [MVP scope](docs/MVP_SCOPE.md) and [roadmap](ROADMAP.md) for evidence and limitations.

## 1.5 Workload lifecycle

The intended lifecycle is:

1. An application submits a workload.
2. OpenHybridAI validates the request and metadata.
3. The classifier determines category, priority, and requirements.
4. Discovery and the Capability Registry provide backend information.
5. The Policy Engine evaluates local and remote permissions.
6. The Scheduler checks suitable backends and resource availability.
7. A suitable local backend is preferred.
8. If local execution cannot proceed, the scheduler evaluates eligible alternatives.
9. Cloud execution is considered only when explicitly authorized and all policy and budget checks pass.
10. The system returns the result or a clear status, with relevant diagnostics.

```mermaid
flowchart TD
    A["Workload received"] --> B["Validate request and metadata"]
    B --> C["Classify workload"]
    C --> D["Load capabilities and policy"]
    D --> E{"Suitable local backend?"}
    E -->|Yes| F["Check desktop and resource pressure"]
    F --> G{"Can run now?"}
    G -->|Yes| H["Execute locally"]
    G -->|No| I["Queue or defer"]
    E -->|No| J["Evaluate authorized alternatives"]
    J --> K{"Cloud explicitly permitted?"}
    K -->|No| L["Explain, queue, or cancel"]
    K -->|Yes| M{"Budget and provider checks pass?"}
    M -->|No| L
    M -->|Yes| N["Execute through cloud adapter"]
    H --> O["Return result and diagnostics"]
    N --> O
    I --> P["Re-evaluate when conditions change"]
```

The exact retry, timeout, queue persistence, and cancellation behavior must be specified during implementation.

## 1.6 Hybrid and cloud authorization

Cloud is a controlled capability, not an automatic fallback.

A cloud request may proceed only when all applicable conditions are true:

- Cloud use is enabled by the user.
- The workload category is explicitly authorized.
- The selected provider is allowed.
- The budget permits the request.
- The expected cost can be evaluated.
- The task's data and execution requirements permit remote processing.

### Zero-budget behavior

`R$ 0` is a hard prohibition on paid cloud execution. It must not be interpreted as an unlimited budget, a missing setting, or permission to use a free trial.

### Budget accounting

The design should distinguish configured budget, estimated cost, reserved or committed cost where supported, actual reported cost, and remaining budget. Currency handling, billing reconciliation, and provider-specific pricing remain implementation decisions.

### Denial and fallback

If cloud is denied, over budget, or cannot be priced reliably, it must not be dispatched. The system should explain the reason and offer an eligible local, queued, deferred, or cancelled outcome. A local failure must never silently authorize a paid cloud request.

## 1.7 Hardware and execution backends

OpenHybridAI targets heterogeneous workstations. Initial development and validation have considered a Linux workstation with AMD and NVIDIA GPUs.

The architecture treats each GPU and execution backend as an independent resource unless a specific shared-execution capability is implemented and validated.

It does not assume:

- Shared or pooled VRAM across devices.
- Automatic model splitting across vendors.
- Interchangeability of AMD and NVIDIA runtimes.
- Compatibility across all models, drivers, kernels, or distributions.

A workload is assigned to a backend only when that backend independently satisfies its requirements. The Capability Registry must retain the distinction between detected, available, and validated capabilities.

## 1.8 Scheduling and desktop protection

The workstation is both an AI execution environment and an interactive desktop. Scheduling must protect the interactive experience.

The intended priority order is:

1. Interactive desktop responsiveness.
2. User-requested foreground workloads.
3. Background workloads.
4. Opportunistic or queued workloads.

The scheduler should consider, when reliable telemetry is available:

- GPU utilization and available device memory.
- System memory pressure.
- CPU load.
- Backend availability and health.
- Workload priority and resource requirements.

### Resource-pressure response

The intended response is graduated rather than all-or-nothing:

1. Observe resource pressure and identify affected workloads.
2. Reduce concurrency or defer new background work.
3. Reduce workload intensity where the runtime supports safe controls.
4. Pause eligible background workloads when pressure remains high.
5. Preserve foreground and interactive work wherever possible.
6. Re-evaluate conditions periodically or after relevant state changes.
7. Resume paused or deferred work gradually when resources are available.

The scheduler must not assume every runtime supports live throttling, pause, or resume. Each capability must be detected and validated. If a safe control is unavailable, the system should use a conservative alternative such as queueing or declining to start the workload.

The implemented opt-in guard uses documented thresholds and conservative admission checks; hardware-specific thresholds, sustained desktop performance and any stronger controls still require validation.

## 1.9 Storage and persistence

Persistent data should be separated by purpose so that model assets and workload data do not become entangled with application configuration and operational state.

The reference Linux development layout uses two separately mounted storage locations:

| Location | Intended contents |
|---|---|
| `/var/mnt/openhybridai/` | Large AI assets and workload data, such as models, containers, datasets, workflows, outputs, cache, and temporary data |
| `/var/mnt/openhybridai-data/` | Persistent application data, including configuration, databases, logs, state, and volumes |

The persistent-data volume has the following initial directory groups:

- `configs/`
- `databases/`
- `logs/`
- `state/`
- `volumes/`

These paths describe the reference development environment, not mandatory paths for every installation. The application should use configurable storage locations and must not rely on fixed device names such as `/dev/sdb` or `/dev/sdc`.

Storage requirements:

- Keep configuration and state separate from replaceable model and cache data.
- Make storage locations explicit and inspectable.
- Avoid deleting or formatting user data automatically.
- Validate mount availability and write permissions before using a configured location.
- Handle unavailable volumes without silently redirecting large writes to the system disk.
- Document backup and recovery behavior before introducing automatic cleanup.

The exact directory ownership, retention policy, backup mechanism, and migration process remain implementation decisions.

## 1.10 Observability and diagnostics

Diagnostics should make it possible to answer:

- Which devices and runtimes were detected?
- Which backends are available and validated?
- Why was a workload assigned, deferred, paused, resumed, or rejected?
- Which policy authorized or denied cloud execution?
- What resource information influenced a scheduling decision?
- What errors occurred and what recovery action was taken?

Logs should distinguish discovery, validation, scheduling, execution, and policy decisions. Sensitive prompts, payloads, credentials, and private user data must not be logged by default.

## 1.11 Security and privacy

Security and user control are mandatory architectural requirements.

- Keep credentials out of source control and ordinary logs.
- Store secrets using an appropriate protected mechanism.
- Minimize collection and retention of personal data.
- Do not transmit local user data to remote services without explicit authorization.
- Apply workload-category and provider policy before cloud dispatch.
- Do not treat a network failure or local runtime failure as consent to use cloud.
- Validate inputs at component boundaries.
- Prefer least privilege for processes and integrations.
- Explain operations that affect the host system and obtain authorization before destructive or irreversible changes.

The detailed threat model, secret-storage mechanism, and permission interface must be defined before production use.

## 1.12 Deployment and operation

The initial target is Linux workstations, with Bazzite serving as the current reference development environment. The architecture should avoid hard-coding assumptions that prevent support for other Linux distributions later.

Deployment should be incremental:

- Begin with read-only discovery and diagnostics.
- Keep application data in configurable persistent locations.
- Isolate runtime integrations behind adapters.
- Avoid modifying drivers, kernel settings, or system services without explicit approval.
- Provide clear installation, upgrade, and removal procedures before a public end-user release.

The project is not yet declaring a stable installer or production deployment method.

## 1.13 Failure handling

Failures must be explicit, observable, and safe.

Examples include:

- A device is detected but its runtime is unavailable.
- A runtime is installed but fails validation.
- A backend becomes unavailable during execution.
- Memory or system resources are insufficient.
- A storage volume is missing or read-only.
- A workload category is unknown.
- Cloud permission is denied or budget is exhausted.
- A provider's price cannot be determined reliably.

The system should report the failure, preserve user data, and choose only an authorized recovery path. It may retry, queue, defer, cancel, or select another eligible local backend when the policy and workload permit. It must never silently switch to paid cloud execution.

## 1.14 Implementation sequence

The implementation should proceed in small, testable stages:

1. **Repository and project foundation:** maintain clear documentation, contribution rules, and scope.
2. **Read-only system discovery:** identify operating system, CPU, memory, GPUs, drivers, and runtimes.
3. **Capability Registry:** normalize discovery results and validation evidence.
4. **Local runtime proof of concept:** connect one selected local inference runtime through an adapter.
5. **Workload contract and classification:** define task metadata, categories, priorities, and requirements.
6. **Policy Engine:** implement local-first rules and explicit cloud authorization, with zero-budget protection.
7. **Initial scheduler:** select eligible local backends and explain decisions.
8. **Desktop protection:** add resource observation, queueing, deferral, and validated pause/resume controls.
9. **Persistent state and observability:** make configuration, state, and execution decisions inspectable.
10. **Optional cloud integration:** only after policy, pricing, and authorization controls are tested.
11. **Compatibility expansion:** validate additional hardware, runtimes, and Linux environments.

Each stage must have defined acceptance criteria and reproducible tests. The sequence may be adjusted when implementation evidence justifies it, without silently expanding the approved MVP.

## 1.15 Open decisions

The following decisions remain open and should be resolved when the relevant implementation stage is reached:

- Ollama is the initial validated integration; which additional runtimes should be supported?
- What is the initial workload-category taxonomy?
- Which telemetry sources are reliable across supported Linux environments?
- Which runtimes expose safe pause, resume, and resource-control capabilities?
- What queue persistence and cancellation guarantees are required?
- Which configuration and secret-storage mechanisms should be used?
- Which cloud providers, if any, should be supported first?
- How should budget reservation and provider billing reconciliation work?
- How should the documented MVP acceptance criteria and reference hardware validation be expanded into a supported hardware matrix?

Do not introduce these decisions as settled until they are explicitly reviewed and approved.

---

# 2. Português

## 2.1 Objetivo e escopo

O OpenHybridAI pretende ser uma camada local-first de controle e orquestração de tarefas de IA em estações de trabalho pessoais. O objetivo é ajudar o usuário a identificar o hardware, reconhecer backends de execução utilizáveis, escolher onde as tarefas serão executadas e compreender os impactos sobre recursos e custos.

O sistema considera ambientes heterogêneos, incluindo estações com GPUs AMD e NVIDIA. A execução local é o caminho preferencial. A execução em nuvem é opcional e deve permanecer sob controle explícito do usuário.

A arquitetura separa decisões de políticas, escalonamento de tarefas, descoberta de hardware e runtimes de inferência. Essas divisões permitem evoluir os componentes sem vincular todo o projeto a um fabricante de GPU, mecanismo de inferência ou provedor de nuvem.

### Escopo inicial

- Descoberta somente de leitura do sistema e do hardware.
- Identificação de drivers e runtimes de computação relevantes.
- Descrição normalizada das capacidades dos backends.
- Integração com runtimes de inferência locais.
- Classificação de tarefas e avaliação de políticas.
- Escalonamento e roteamento priorizando execução local.
- Execução opcional em nuvem com autorização explícita.
- Limites de gastos definidos pelo usuário.
- Proteção da fluidez do desktop e gerenciamento de tarefas em segundo plano.
- Persistência de configurações, estado e dados operacionais.
- Diagnósticos e observabilidade das tarefas.

### Fora do escopo e limitações

A arquitetura inicial não presume:

- Que a VRAM de GPUs diferentes possa ser combinada em um único pool de memória.
- Que modelos possam ser divididos automaticamente entre GPUs AMD e NVIDIA.
- Que todo modelo ou runtime seja compatível com qualquer dispositivo.
- Que um dispositivo identificado seja automaticamente um backend de inferência utilizável.
- Que a execução em nuvem esteja habilitada por padrão.
- Que tecnologias candidatas já estejam integradas.
- Que um teste em uma estação comprove compatibilidade universal.

Essas capacidades exigem implementação separada e validação reproduzível antes de serem anunciadas como suportadas.

## 2.2 Princípios de arquitetura

### Execução local em primeiro lugar

Priorizar um backend local adequado sempre que ele puder atender aos requisitos da tarefa.

### Nuvem mediante autorização explícita

A nuvem é uma rota opcional, não um fallback automático após falhas locais. Solicitações pagas exigem autorização explícita conforme a política do usuário.

### Permissões por categoria de tarefa

A permissão de nuvem é avaliada por categoria. A autorização para uma categoria não deve autorizar silenciosamente outra. Tarefas desconhecidas ou não classificadas não são elegíveis para roteamento automático à nuvem.

### Gastos sob controle do usuário

O usuário define o orçamento de nuvem. Um orçamento de `R$ 0` proíbe execução paga em nuvem. Se o custo de uma solicitação não puder ser estimado com confiabilidade suficiente, ela não deve ser enviada automaticamente.

### Proteção dos recursos do desktop

A fluidez do desktop interativo tem prioridade sobre tarefas de IA em segundo plano. As decisões de escalonamento devem considerar a pressão sobre os recursos e evitar tornar a estação de trabalho impraticável.

### Independência de hardware e fabricantes

Comportamentos específicos de fabricantes devem ficar atrás de adaptadores. A lógica central de políticas e escalonamento não deve depender diretamente de APIs exclusivas da AMD ou da NVIDIA.

### Decisões observáveis

O sistema deve explicar por que uma tarefa foi selecionada, adiada, pausada, rejeitada ou direcionada a determinado backend.

### Operação segura e reversível

A descoberta inicial é somente de leitura. Alterações que afetem o sistema hospedeiro exigem autorização explícita e explicação clara de seus impactos.

## 2.3 Contexto do sistema

O diagrama apresenta os limites pretendidos. É conceitual e não representa uma implementação concluída.

```mermaid
flowchart TB
    USER["Usuário"]
    CLIENTS["Aplicativos e interfaces de IA"]
    CONTROL["Camada de controle OpenHybridAI"]
    DISCOVERY["Descoberta do sistema"]
    CAPABILITIES["Registro de capacidades"]
    CLASSIFIER["Classificador de tarefas"]
    POLICY["Mecanismo de políticas"]
    SCHEDULER["Escalonador e roteador"]
    LOCAL["Adaptadores de runtimes locais"]
    HARDWARE["Backends AMD / NVIDIA / CPU"]
    CLOUD["Adaptador opcional de nuvem"]
    STORAGE["Configuração e estado"]
    OBS["Observabilidade"]

    USER --> CLIENTS
    CLIENTS --> CONTROL
    CONTROL --> DISCOVERY
    DISCOVERY --> CAPABILITIES
    CONTROL --> CLASSIFIER
    CONTROL --> POLICY
    CLASSIFIER --> POLICY
    POLICY --> SCHEDULER
    CAPABILITIES --> SCHEDULER
    SCHEDULER --> LOCAL
    LOCAL --> HARDWARE
    SCHEDULER --> CLOUD
    CONTROL --> STORAGE
    CONTROL --> OBS
    SCHEDULER --> OBS
```

A camada de controle coordena descoberta, políticas, escalonamento, persistência e observabilidade. Ela não deve reimplementar drivers de GPU ou mecanismos de inferência. A comunicação com runtimes suportados ocorre por meio de adaptadores.

Aplicativos e integrações potenciais continuam sendo candidatos à avaliação, não dependências confirmadas.

## 2.4 Componentes lógicos

Os componentes podem inicialmente executar em um único processo. As divisões são lógicas e não exigem uma implantação distribuída.

| Componente | Responsabilidade | Status |
|---|---|---|
| System Discovery | Identificar sistema operacional, hardware, drivers e runtimes | Implementado |
| Capability Registry | Normalizar capacidades identificadas e validadas | Implementado |
| Hardware Adapters | Isolar descoberta e interfaces específicas de fabricantes | Telemetria AMD/NVIDIA implementada |
| Workload Classifier | Descrever categoria, requisitos e prioridade da tarefa | Contrato inicial; taxonomia ampliada planejada |
| Policy Engine | Aplicar permissões locais/nuvem e regras de gastos | API de texto NVIDIA Nemotron somente com aprovação por envio em implementação; outros usos remotos negados |
| Scheduler and Router | Selecionar, adiar, pausar, retomar ou rejeitar tarefas | Implementado; concorrência experimental |
| Local Runtime Adapters | Conectar mecanismos locais de inferência | Ollama validado no hardware de referência |
| Cloud Adapter | Conectar somente provedores explicitamente autorizados | Endpoint fixo NVIDIA Nemotron em implementação; adaptador geral continua em avaliação |
| Desktop Guard | Proteger a fluidez do uso interativo | Experimental, opcional |
| Storage Manager | Persistir configurações, estado e dados operacionais | Implementado |
| Observability | Explicar decisões e apresentar informações de execução | Implementado |

### System Discovery e Capability Registry

A descoberta coleta informações como sistema operacional, kernel, CPU, memória do sistema, identidade das GPUs, disponibilidade de drivers, runtimes de computação, memória dos dispositivos e saúde dos backends, quando suportado.

A descoberta deve distinguir:

- **Identificado:** o dispositivo ou runtime está visível para o sistema.
- **Disponível:** o runtime pertinente aparenta estar instalado e acessível.
- **Validado:** um teste definido executou a capacidade com sucesso.

A simples identificação nunca deve ser considerada prova de que uma tarefa pode ser executada.

### Hardware Adapters

A identificação específica de fabricantes e a comunicação com runtimes devem ficar isoladas em adaptadores. As áreas iniciais de interesse incluem AMD com `amdgpu` / ROCm e NVIDIA com sua pilha de driver / CUDA. A execução por CPU também poderá estar disponível por meio de runtimes compatíveis.

O adaptador informa capacidades e erros. Ele não toma decisões globais de autorização ou roteamento.

### Workload Classifier

Cada tarefa deve possuir metadados estruturados:

- Categoria da tarefa.
- Runtime e capacidades necessários.
- Requisitos aproximados de recursos, quando conhecidos.
- Prioridade em primeiro plano ou segundo plano.
- Sensibilidade dos dados e restrições de processamento remoto.
- Permissão de execução remota definida pela tarefa e pela política do usuário.

Categoria desconhecida ou metadados ausentes não significam permissão para usar a nuvem.

### Policy Engine

O mecanismo de políticas é a autoridade para decisões de autorização e gastos. Antes de qualquer envio à nuvem, ele avalia configurações do usuário, categoria da tarefa, permissões do provedor, orçamento, custo estimado e restrições dos dados.

### Scheduler and Router

A admissão por GPU física verifica agora identidades PCI canônicas, não apenas nomes de runtimes. Nomes alternativos no mesmo PCI não podem ocupar dois slots internos, mesmo antes da reserva de memória. Reservas exigem telemetria atual do alvo com identidade PCI correspondente; leituras duplicadas do mesmo PCI canônico são consideradas desconhecidas, sem sobrescrita. O escalonador expõe `active_gpu_pci_addresses` e `gpu_pci_address` em cada reserva. Mapeamentos Ollama públicos continuam distintos; admissão multimotor exige opção separada. Não é lease de GPU entre processos ou prova de execução efetiva no dispositivo.

Validação de referência do PR #27 ([relatório](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): duas solicitações Ollama bem-sucedidas com reservas sobrepostas em PCIs distintos, 91,516 s no total, geração de 89,43 tokens/s NVIDIA e 114,28 AMD. Liberações correspondentes, inventários Ollama vazios e configuração/inventário original de contêineres preservados. A verificação prévia recusou RAM insuficiente antes do despacho; fechar aplicativos não utilizados recuperou a folga. Sem telemetria de computação simultânea ou medição de frametime.

A concorrência multimotor experimental (PR #28) fica desativada por padrão. Defina explicitamente `managed_execution.mixed_concurrency` como true juntamente com `managed_execution.enabled` e `concurrency.enabled`. Exige Desktop Guard adaptativo, duas GPUs Ollama distintas mapeadas, alternativas gerenciadas nessas GPUs e orçamentos positivos completos para os dois catálogos. A API combina orçamentos Ollama e de início gerenciado para admissão por PCI físico no processo; no máximo duas GPUs distintas e uma vaga de contêiner gerenciado, com roteamento automático legado ainda exclusivo e somente Ollama. O início gerenciado reserva o orçamento integral antes da construção e revalida RAM agregada, VRAM alvo, identidade PCI e atualidade no início efetivo. A geração exige novo guard atual e confirmação de despacho. As verificações gerenciadas exigem inventários Ollama completos, com a GPU mapeada correspondente vazia; inventário completo não vazio na outra GPU mapeada é permitido. Novos despachos Ollama são recusados durante transições de início/limpeza gerenciada; uma solicitação já autorizada na outra GPU pode continuar. Um contêiner gerenciado pronto é o único contêiner rotulado permitido durante despacho Ollama na outra GPU. Com residência desativada, a limpeza é obrigatória antes do sucesso gerenciado e da liberação da vaga. Incerteza de limpeza e falha Ollama após confirmação bloqueiam admissão compartilhada, mantendo a limpeza gerenciada própria. Sem retry automático, cancelamento ativo, contêineres gerenciados simultâneos, lease entre processos ou prova da GPU efetivamente utilizada pelo Ollama; residência gerenciada opcional descrita abaixo. Verifique os mapeamentos dos backends de forma independente e exclua cargas externas. O operador deve configurar explicitamente os orçamentos experimentais; não são alocações rígidas. Validação física multimotor de referência concluída ([relatório do PR #28](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): ambas as combinações Ollama/llama.cpp entre GPUs retornaram respostas locais bem-sucedidas, com liberações correspondentes, configuração permanente intacta e limpeza verificada. O reteste em prioridade foreground observou 39 amostras com duas reservas, sete com ambas as GPUs acima de 20% de utilização. O HTTP 503 gerenciado anterior foi investigado; prompts mais curtos terminaram naturalmente nos dois motores, mas a causa original permanece não confirmada. Comprimentos de prompts diferentes e telemetria amostral não estabelecem ganho comparativo, estabilidade prolongada ou proteção do frametime.

Residência gerenciada experimental (PR #29): defina `managed_execution.resident_idle_seconds` como inteiro de 1 a 30 apenas no modo multimotor explicitamente habilitado. Zero (padrão) preserva a destruição por solicitação e o comportamento existente da API. Um gerenciador llama.cpp próprio pode permanecer após resposta bem-sucedida; o mesmo runtime explícito e alias autorizado podem reutilizá-lo com novas verificações de dispositivo, inventário, guard e despacho. O prazo ocioso usa relógio monotônico e é renovado após geração bem-sucedida. Reservas ociosas continuam contabilizando todo o orçamento declarado de RAM e excluem o mesmo PCI físico e qualquer segundo runtime gerenciado; roteamento automático legado continua exclusivo e somente Ollama. Ollama na outra GPU pode executar, sujeito ao guard, à admissão e às verificações de ciclo de vida. O escalonador expõe `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` e `resident_reservations`; `reservations` inclui reservas ativas e ociosas, enquanto as contagens ativas excluem as ociosas. A obtenção exclusiva para limpeza ocupa temporariamente a vaga. O monitor no processo verifica a cada segundo e tenta remover por expiração, tarefa concorrente na fila, pressão do guard em background/telemetria indisponível ou incerteza compartilhada. A remoção não é prazo exato nem corte contínuo e nunca interrompe inferência ativa. Se uma solicitação obtiver gerenciador já expirado, é recusada e limpa sem retry. Encerramento normal da API aguarda handlers, para o monitor e limpa contêineres ociosos próprios; crash pode deixar órfãos rotulados sem adoção automática. Falha de limpeza ativa bloqueio compartilhado por incerteza; sem retry automático. Durante transições de monitor/limpeza novos despachos Ollama podem ser recusados. `keep_alive_seconds` por solicitação continua não suportado para runtimes gerenciados; exige-se esta opção separada de configuração. Com métricas opcionais, `managed_reused` indica reutilização, tempo de início é zero na reutilização e `managed_cleanup_ms` é null quando a limpeza é adiada para depois da resposta; permanência real pode ser menor ou inexistente. Somente metadados do ciclo de vida são registrados. Sem recurso de cache de prompt, garantia de alocação de memória pelo SO ou segunda vaga gerenciada. Residência física validada na referência ([relatório PR #29](https://github.com/MarceloG0m3s/OpenHybridAI/pull/29#issuecomment-7427459529)): mesmo contêiner próprio e reserva reutilizados, CUDA 97,087 para 1,057 s e Vulkan 6,541 para 0,902 s, expiração natural em ambos e encerramento normal verificado no Vulkan. Pares únicos, tamanhos de saída diferentes e início/prefill CUDA frio; não são ganhos universais nem benchmarks controlados.

Roteamento inteligente experimental (PR #30): envie `auto_route: true` e `intelligent_route: true` em `POST /v1/inference`, com admissão paralela e Desktop Guard adaptativo habilitados. Não combine com `prefer_resident` ou runtime explícito. Padrão e roteamento legado permanecem inalterados. No modo multimotor explícito, alternativas gerenciadas configuradas só participam após uma inferência gerenciada bem-sucedida para seu alias exato no mesmo processo da API, verificação atual do dispositivo e inventário Ollama completo compatível. Ollama exige modelo autorizado disponível e validação histórica do backend. Keep-alive por solicitação exclui candidatos gerenciados. A ordenação verifica primeiro PCI, guard e margem de memória (orçamentos integrais para novos inícios; reserva gerenciada ociosa própria permanece integralmente contabilizada). Entre elegíveis, background/opportunistic preferem GPU não usada pelo desktop; depois faixas de utilização de 10 pontos percentuais, residência confirmada, taxa recente de geração quando todos os finalistas têm evidência, utilização exata, VRAM livre, runtime padrão e nome. Histórico no processo, até 128 entradas runtime/modelo/identidade com cinco amostras bem-sucedidas cada, mínimo de duas amostras válidas de 16 ou mais tokens gerados em 900 segundos; identidade Ollama inclui chave de validação. É heurística, não previsão de latência nem benchmark controlado. Ordenação diagnóstica precede admissão limitada por prioridade; obtenção da vaga selecionada permanece exclusiva, inclusive reutilizando sua reserva gerenciada ociosa. Outros gerenciadores ociosos podem ser removidos pelo monitor de fila existente. Se condições mudarem, validação normal do runtime, reserva integral no novo início, guard adaptativo atual e autorização final continuam obrigatórios; sem retry ou redirecionamento automático. Evento de seleção e campo `routing` da resposta bem-sucedida expõem metadados dos candidatos, exclusões e uso do desempenho, nunca texto de prompt/resposta. Sem aprendizado persistente após reinício, fallback nuvem, interrupção ativa ou mudanças de GUI/segurança. Validação física do roteamento pendente.


O escalonador escolhe um backend elegível considerando requisitos da tarefa, capacidades validadas, disponibilidade atual de recursos, regras de proteção do desktop e decisões de política. Ele pode selecionar, adiar, enfileirar, pausar, retomar ou rejeitar uma tarefa.

### Runtime Adapters

O contrato estrutural interno `LocalRuntimeAdapter`, em `runtime_contract.py`, define disponibilidade, residência somente de leitura, geração, chave de validação e capacidades imutáveis da implementação. O núcleo cria adaptadores por `create_runtime` e trata as falhas comuns `RuntimeAdapterError` e `DispatchRefused` antes do envio. A implementação Ollama preserva transporte restrito ao loopback, listas de autorização explícitas, chaves de validação e o último gancho antes do envio. API, CLI, roteador e carregador de configuração usam a fábrica. A fábrica interna já pode construir um adaptador experimental llama.cpp, e o catálogo gerenciado opcional em JSON fica separado da seleção padrão/automática/CLI. Execução explícita gerenciada pela API tem opção experimental separada. A fábrica rejeita motores não implementados em vez de realizar fallback. Declarações de capacidade não comprovam validação de hardware nem disponibilidade dinâmica. Antes de habilitar um segundo motor, sua configuração, capacidades, autorização, normalização de falhas, identidade do endpoint e comportamento no limite de transporte precisam ser implementados e testados; opções não suportadas devem falhar antes do despacho. Adaptador inicial llama.cpp: llama-server direto confiável e provisionado manualmente com HTTP em loopback literal ou HTTP nativo por socket Unix de sistema de arquivos explícito, caminho GGUF absoluto explícito no servidor, exatamente um alias name:tag autorizado, um slot, operação offline e suspensão por inatividade desabilitada. Verifica disponibilidade, build, caminho e modelo carregado reportados por /health, /props e /v1/models antes de enviar uma solicitação somente texto sem streaming a /v1/chat/completions (máximo de 256 tokens de saída). O callback de autorização é obrigatório e executado imediatamente antes do transporte de geração. Respostas sem término stop ou sem texto são rejeitadas. Residência normalizada e keep-alive não são suportados e falham sem enviar geração. Chaves de validação incluem endpoint, build reportado e hash do alias/caminho configurado, não do conteúdo do arquivo. Internamente, `create_runtime(engine="llama.cpp", socket_path=..., model_path=..., allowed_models=...)` seleciona o transporte por socket em vez de `base_url`; ambas as opções juntas são recusadas. Use um caminho `.sock` absoluto canônico (até 107 bytes no sistema de arquivos), sem links simbólicos, em hierarquia confiável e diretório privado pertencente ao usuário efetivo; o socket também deve pertencer a esse usuário. As verificações ocorrem a cada conexão. Não há fallback TCP nem resolução DNS. A identidade usa hash do caminho configurado do socket, distinto das chaves TCP; não vincula inode nem autentica o processo servidor, e as verificações não são atômicas contra substituição. O operador deve controlar a hierarquia de diretórios e o servidor. Configuração direta de endpoints do adaptador não é exposta por API ou CLI. Metadados são autodeclarados, não comprovam identidade, GPU ou isolamento offline. O PR #21 validou geração Unix nativa nas GPUs de referência; roteamento público multimotor e concorrência permanecem pendentes. O adaptador local não substitui autorização pelo escalonador/guard. Referência do protocolo: [documentação do llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

O `LlamaServerManager` interno experimental em `lifecycle.py` gerencia uma instância supervisionada com callbacks explícitos de inicialização e despacho. Verifica ativos protegidos, SHA-256 do GGUF, ID fixo de imagem local, Podman local rootless, diretório privado, UUID CUDA ou dispositivo render PCI Vulkan explícito e build reportado esperado. Cria contêiner único rotulado sem rede, modelo somente de leitura e socket privado, e inicia somente após autorização. Serializa início/geração/encerramento na instância, recusa início repetido e remove apenas o próprio contêiner inspecionado e rotulado por ID. Falha de início tenta limpeza; despacho incerto ou falha de limpeza bloqueiam nova geração/início até encerramento explícito. Sem reinício automático, download, bloqueio entre processos, recuperação após crash, reserva rígida, corte contínuo ou lease autenticado do endpoint. O chamador fornece autorização real do guard e supervisiona uso exclusivo da GPU; hash e verificações de arquivos não são atômicos contra substituição. A espera de disponibilidade usa limites por operação e prazo de polling, não prazo total rígido. Ciclo de vida supervisionado validado nas duas GPUs de referência ([PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384)); recuperação após falha abrupta do processo permanece não validada.

O catálogo JSON opcional de nível raiz `managed_runtimes` contém até oito definições explícitas llama.cpp, com nomes únicos (sem colisões com Ollama), endereços PCI declarados e dispositivos de backend distintos dentro do catálogo, ID fixo da imagem, arquivo absoluto de modelo dentro dos ativos configurados, SHA-256 do GGUF, alias, build esperado e prazo opcional de inicialização (1–600 s, padrão 240) e opção de cache CUDA. O dispositivo Vulkan deve coincidir com o PCI declarado; a correspondência UUID CUDA–PCI não é verificada pela configuração e é verificada na admissão gerenciada opcional. Definições Ollama e gerenciadas podem apontar para a mesma GPU física como alternativas, não recursos independentes. `load_config` valida declarações sem acessar modelo ou hardware, `select_managed_runtime` seleciona explicitamente e `create_managed_runtime` constrói um gerenciador parado. O catálogo sozinho não habilita início, seleção, roteamento, mapeamento do guard ou inclusão em orçamento de concorrência. Verificação real de recursos, integridade do modelo, acesso ao dispositivo e autorização continuam obrigatórios no início/despacho. Consulte o [escopo do MVP](docs/MVP_SCOPE.md) para o esquema.

A opção `managed_execution` habilita runtimes gerenciados com nome explícito somente em `POST /v1/inference`. Exige Desktop Guard adaptativo e orçamentos positivos de RAM/VRAM em MiB para iniciar cada definição gerenciada. No modo gerenciado sequencial padrão, todas as inferências da API compartilham uma vaga desde a admissão até a limpeza; a opção multimotor separada está descrita acima. Solicitações gerenciadas exigem alias autorizado exato; keep_alive_seconds é recusado, residência permanece não suportada e seleção padrão/automática continua somente Ollama e geração direta pela CLI usando esta configuração é recusada enquanto habilitada. Antes da criação, imediatamente antes do início e da geração, verifica fornecedor/driver PCI local (e UUID CUDA–PCI via nvidia-smi), exige inventários de residência de todos os Ollama configurados completamente vazios no modo sequencial (modo multimotor usa as verificações por PCI acima), verifica inventário esperado de contêineres rotulados, coleta métricas atuais do guard e confirma idade/época. O início acrescenta os orçamentos às margens do guard e recusa utilização da GPU alvo acima de 20% ou desconhecida. Com residência gerenciada desativada, cada solicitação inicia, gera e remove um contêiner; não retorna sucesso antes de confirmar a limpeza. Falha de limpeza retém o gerenciador e bloqueia todas as inferências da API no processo; erro Ollama após autorização também ativa bloqueio nesse modo opcional. Após reinício, contêineres rotulados restantes bloqueiam despacho; sem adoção automática, retry, descarregamento forçado ou fallback cloud. Registra somente metadados operacionais, não prompts ou respostas; chaves Unix transitórias não são persistidas como validação reutilizável. O status do guard inclui aliases gerenciados somente quando habilitado e /v1/runtimes apresenta catálogo gerenciado separado, apenas de configuração. São verificações consultivas, não reserva rígida, lease de GPU entre processos, identidade autenticada do backend ou corte térmico contínuo. O operador confiável deve excluir outros processos da API, CLI direta, clientes de backend e outras cargas de GPU; inventário Ollama vazio não comprova exclusividade física. O gerenciador desativa rotulagem SELinux dos contêineres rootless, reduzindo o isolamento. Integração física sequencial pela API validada nas duas GPUs de referência ([PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579)).

A opção por definição `cuda_cache_enabled: true` (booleano, padrão false) habilita cache persistente de compilação CUDA somente no backend CUDA gerenciado. Carregar configuração e construir gerenciador continuam sem consultar hardware ou criar cache. Durante início supervisionado, após verificações normais de modelo/imagem/dispositivo, `cuda_cache.py` consulta UUID da GPU selecionada e versão do driver do host com nvidia-smi local e timeout. Deriva namespace SHA-256 da versão do esquema, UUID da GPU, versão do driver, ID fixo da imagem e build esperado. O diretório de estado deve existir, ser canônico e passar pelo Storage Guard; exige pelo menos 5 GiB livres. Diretórios dedicados `state_dir/cuda-cache/<namespace>` devem ser canônicos, pertencentes ao usuário e modo 0700. Conteúdo existente é verificado quanto a proprietário diferente, escrita por grupo/outros, links simbólicos, arquivos com hardlinks, entradas especiais e mudança de sistema de arquivos. Somente o namespace selecionado é montado em leitura/escrita em `/cuda-cache` com valores fixos `CUDA_CACHE_DISABLE=0`, `CUDA_CACHE_PATH=/cuda-cache`, `CUDA_CACHE_MAXSIZE=4294967296`. Sem caminhos/opções arbitrários, sem operações de cache para definições desabilitadas ou Vulkan, sem retenção de modelos, sem alteração de admissão ou autorização de geração. Preparação insegura/indisponível recusa início sem fallback. Cache permanece após remover o contêiner e namespaces antigos são preservados; desabilitar não exclui arquivos. O limite de 4 GiB é configuração do driver, não quota rígida de disco; o espaço total entre namespaces pode crescer. Conteúdo do cache é código compilado de imagem/driver confiáveis; verificações de proprietário/caminho não autenticam conteúdo nem eliminam corridas em hierarquia confiável. Sem exclusão automática, bloqueio entre processos ou recuperação, sem garantia de ganho para outros modelos/drivers. Resultado experimental de referência ([relatório](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7297345734)) utilizou três ensaios sequenciais de ciclo de vida isolado com dois prompts cada: referência 100,031 s, cache vazio 97,659 s, cache reutilizado 9,481 s, 15 arquivos / 24.442.144 bytes. Prefill do primeiro prompt de 43.297,03 para 161,06 ms (35 tokens), geração de 88,61 para 90,72 tokens/s. Evidência forte de latência a frio associada ao cache, não perfilamento direto ou benchmark universal; validação integrada pela API concluída ([PR #25](https://github.com/MarceloG0m3s/OpenHybridAI/pull/25#issuecomment-7298859210)): 96,278 s frio e 11,497 s aquecido, redução de 88,06%, mesmos 15 arquivos e namespace, limpeza sequencial confirmada.

O booleano opcional `include_metrics: true` em `POST /v1/inference` acrescenta `metrics.backend` a respostas bem-sucedidas: contagem de tokens de prompt avaliados/gerados reportada pelo backend, duração de avaliação/geração em milissegundos, tokens/s calculados e duração de carga/total Ollama quando disponível. Usa `timings` nativo do llama.cpp, não substituição por usage OpenAI. Métricas ausentes/inválidas são null, nunca estimadas ou preenchidas com zero. Respostas gerenciadas acrescentam `managed_startup_ms`, `managed_generation_ms`, `managed_cleanup_ms` medidos; incluem verificações do ciclo de vida, não tempos puros de carga do modelo ou kernels. Métricas não alteram argumentos de geração, autorização, registros ou esquema padrão de resposta. Sucesso continua exigindo limpeza gerenciada confirmada.

### Cloud Adapter

O adaptador de nuvem fica isolado do escalonador central e só pode ser chamado após uma decisão positiva de política. LiteLLM e integrações específicas de provedores podem ser avaliados, mas nenhum deles é considerado habilitado por padrão.

### Desktop Guard

O Desktop Guard observa a pressão sobre os recursos e informa as decisões de escalonamento. A primeira implementação deve priorizar observação e gerenciamento de tarefas em vez de modificações agressivas no sistema operacional.

### Storage Manager e Observability

O Storage Manager administra os limites de persistência de configurações e estado. A observabilidade registra decisões, status das tarefas, seleção de backends, informações de recursos e erros, respeitando os requisitos de privacidade.

### Fronteira de execução local implementada

API loopback de inferência local → política local → seleção explícita/padrão ou roteamento automático → admissão por prioridade → Desktop Guard e reserva de recursos opcionais → adaptador local selecionado → autorização final antes do transporte da geração. O endpoint NVIDIA Nemotron separado aceita somente geração de texto classificada após aprovação explícita por envio; usa a chave mantida no servidor, não persiste prompts/respostas e nunca recorre à inferência local. Os demais provedores remotos continuam negados. SQLite registra metadados operacionais, não prompts ou respostas. Runtimes configurados independentes têm mapeamentos de GPU independentes; admissão de dois runtimes é opcional e consultiva, não alocação rígida. Roteamento automático local permanece exclusivo. Não há retry, preempção durante execução ou corte contínuo. A consulta somente de leitura `/v1/residency/{name}` utiliza `/api/ps` do Ollama sem modificar a residência. O campo opcional `keep_alive_seconds` (1–300) acompanha uma geração normal protegida, não uma operação separada de descarregamento ou pré-carregamento. Consulte [escopo do MVP](docs/MVP_SCOPE.md) e [roadmap](ROADMAP.md) para evidências e limitações.

## 2.5 Ciclo de vida de uma tarefa

O ciclo pretendido é:

1. Um aplicativo envia uma tarefa.
2. O OpenHybridAI valida a solicitação e seus metadados.
3. O classificador determina categoria, prioridade e requisitos.
4. A descoberta e o Capability Registry fornecem informações dos backends.
5. O Policy Engine avalia permissões locais e remotas.
6. O Scheduler verifica backends adequados e disponibilidade de recursos.
7. Um backend local adequado tem preferência.
8. Se a execução local não puder prosseguir, o escalonador avalia alternativas elegíveis.
9. A nuvem só é considerada quando explicitamente autorizada e quando todas as verificações de política e orçamento são aprovadas.
10. O sistema retorna o resultado ou um status claro, acompanhado dos diagnósticos pertinentes.

```mermaid
flowchart TD
    A["Tarefa recebida"] --> B["Validar solicitação e metadados"]
    B --> C["Classificar tarefa"]
    C --> D["Consultar capacidades e políticas"]
    D --> E{"Backend local adequado?"}
    E -->|Sim| F["Verificar desktop e pressão de recursos"]
    F --> G{"Pode executar agora?"}
    G -->|Sim| H["Executar localmente"]
    G -->|Não| I["Enfileirar ou adiar"]
    E -->|Não| J["Avaliar alternativas autorizadas"]
    J --> K{"Nuvem explicitamente permitida?"}
    K -->|Não| L["Explicar, enfileirar ou cancelar"]
    K -->|Sim| M{"Orçamento e provedor aprovados?"}
    M -->|Não| L
    M -->|Sim| N["Executar pelo adaptador de nuvem"]
    H --> O["Retornar resultado e diagnósticos"]
    N --> O
    I --> P["Reavaliar quando as condições mudarem"]
```

O comportamento exato de novas tentativas, timeouts, persistência da fila e cancelamento deverá ser especificado durante a implementação.

## 2.6 Autorização híbrida e uso da nuvem

A nuvem é uma capacidade controlada, não um fallback automático.

Uma solicitação à nuvem só poderá prosseguir quando todas as condições aplicáveis forem verdadeiras:

- O uso da nuvem está habilitado pelo usuário.
- A categoria da tarefa está explicitamente autorizada.
- O provedor selecionado é permitido.
- O orçamento permite a solicitação.
- O custo esperado pode ser avaliado.
- Os requisitos dos dados e da execução permitem processamento remoto.

### Comportamento com orçamento zero

`R$ 0` é uma proibição absoluta de execução paga em nuvem. Não deve ser interpretado como orçamento ilimitado, configuração ausente ou permissão para utilizar testes gratuitos.

### Contabilização do orçamento

O projeto deve distinguir orçamento configurado, custo estimado, custo reservado ou comprometido quando suportado, custo efetivamente informado e saldo restante. Tratamento de moedas, conciliação de cobrança e preços específicos de provedores continuam como decisões de implementação.

### Negação e fallback

Se a nuvem for negada, ultrapassar o orçamento ou não puder ser precificada com confiabilidade, a solicitação não deve ser enviada. O sistema deve explicar o motivo e oferecer um resultado local, enfileirado, adiado ou cancelado que seja elegível. Uma falha local nunca deve autorizar silenciosamente uma solicitação paga à nuvem.

## 2.7 Hardware e backends de execução

O OpenHybridAI pretende atender estações de trabalho heterogêneas. O desenvolvimento e a validação iniciais consideraram uma estação Linux com GPUs AMD e NVIDIA.

A arquitetura trata cada GPU e backend de execução como um recurso independente, a menos que uma capacidade específica de execução compartilhada seja implementada e validada.

Não se presume:

- VRAM compartilhada ou agrupada entre dispositivos.
- Divisão automática de modelos entre fabricantes.
- Intercambiabilidade dos runtimes AMD e NVIDIA.
- Compatibilidade com todos os modelos, drivers, kernels ou distribuições.

Uma tarefa só será atribuída a um backend quando ele atender individualmente aos requisitos. O Capability Registry deve manter a distinção entre capacidades identificadas, disponíveis e validadas.

## 2.8 Escalonamento e proteção do desktop

A estação de trabalho é simultaneamente um ambiente de execução de IA e um desktop interativo. O escalonamento deve proteger a experiência interativa.

A ordem de prioridade pretendida é:

1. Fluidez do desktop interativo.
2. Tarefas solicitadas pelo usuário em primeiro plano.
3. Tarefas em segundo plano.
4. Tarefas oportunistas ou enfileiradas.

O escalonador deve considerar, quando houver telemetria confiável:

- Utilização da GPU e memória disponível nos dispositivos.
- Pressão sobre a memória do sistema.
- Carga da CPU.
- Disponibilidade e saúde dos backends.
- Prioridade e requisitos de recursos da tarefa.

### Resposta à pressão de recursos

A resposta pretendida é gradual, não simplesmente ligar ou desligar tudo:

1. Observar a pressão dos recursos e identificar as tarefas afetadas.
2. Reduzir a concorrência ou adiar o início de novas tarefas em segundo plano.
3. Reduzir a intensidade da tarefa quando o runtime oferecer controles seguros.
4. Pausar tarefas elegíveis em segundo plano se a pressão persistir.
5. Preservar, sempre que possível, tarefas em primeiro plano e a interação do usuário.
6. Reavaliar as condições periodicamente ou após mudanças relevantes de estado.
7. Retomar gradualmente tarefas pausadas ou adiadas quando houver recursos disponíveis.

O escalonador não deve presumir que todo runtime oferece redução dinâmica de intensidade, pausa ou retomada. Cada capacidade deve ser identificada e validada. Se um controle seguro não estiver disponível, o sistema deverá adotar uma alternativa conservadora, como enfileirar a tarefa ou não iniciar sua execução.

A proteção opcional implementada usa limites documentados e verificações conservadoras de admissão; limites específicos de hardware, desempenho prolongado do desktop e controles mais fortes ainda exigem validação.

## 2.9 Armazenamento e persistência

Os dados persistentes devem ser separados por finalidade para evitar que modelos e dados de tarefas fiquem misturados às configurações e ao estado operacional da aplicação.

O ambiente de desenvolvimento Linux de referência utiliza dois locais de armazenamento montados separadamente:

| Local | Conteúdo pretendido |
|---|---|
| `/var/mnt/openhybridai/` | Ativos grandes de IA e dados de tarefas, como modelos, containers, datasets, workflows, resultados, cache e dados temporários |
| `/var/mnt/openhybridai-data/` | Dados persistentes da aplicação, incluindo configurações, bancos de dados, logs, estado e volumes |

O volume de dados persistentes possui os seguintes grupos iniciais de diretórios:

- `configs/`
- `databases/`
- `logs/`
- `state/`
- `volumes/`

Esses caminhos descrevem o ambiente de desenvolvimento de referência, não caminhos obrigatórios para toda instalação. A aplicação deverá permitir locais configuráveis e não poderá depender de nomes fixos de dispositivos, como `/dev/sdb` ou `/dev/sdc`.

Requisitos de armazenamento:

- Manter configurações e estado separados de modelos e caches substituíveis.
- Tornar os locais de armazenamento explícitos e verificáveis.
- Não excluir ou formatar dados do usuário automaticamente.
- Validar a disponibilidade da montagem e as permissões de escrita antes de usar um local configurado.
- Tratar volumes indisponíveis sem redirecionar silenciosamente grandes gravações para o disco do sistema.
- Documentar backup e recuperação antes de introduzir limpeza automática.

Propriedade dos diretórios, retenção, mecanismo de backup e migração continuam como decisões de implementação.

## 2.10 Observabilidade e diagnósticos

Os diagnósticos devem permitir responder:

- Quais dispositivos e runtimes foram identificados?
- Quais backends estão disponíveis e validados?
- Por que uma tarefa foi atribuída, adiada, pausada, retomada ou rejeitada?
- Qual política autorizou ou negou a execução em nuvem?
- Quais informações de recursos influenciaram a decisão de escalonamento?
- Quais erros ocorreram e qual ação de recuperação foi tomada?

Os logs devem distinguir descoberta, validação, escalonamento, execução e decisões de política. Prompts sensíveis, payloads, credenciais e dados privados do usuário não devem ser registrados por padrão.

## 2.11 Segurança e privacidade

Segurança e controle do usuário são requisitos arquiteturais obrigatórios.

- Manter credenciais fora do controle de versão e de logs comuns.
- Armazenar segredos por meio de mecanismo protegido apropriado.
- Minimizar a coleta e a retenção de dados pessoais.
- Não transmitir dados locais do usuário a serviços remotos sem autorização explícita.
- Aplicar políticas de categoria e provedor antes de qualquer envio à nuvem.
- Não tratar falha de rede ou de runtime local como consentimento para usar nuvem.
- Validar entradas nos limites entre componentes.
- Preferir privilégio mínimo para processos e integrações.
- Explicar operações que afetem o sistema hospedeiro e obter autorização antes de alterações destrutivas ou irreversíveis.

O modelo detalhado de ameaças, o mecanismo de armazenamento de segredos e a interface de permissões deverão ser definidos antes do uso em produção.

## 2.12 Implantação e operação

O alvo inicial são estações Linux, com Bazzite como ambiente de desenvolvimento de referência. A arquitetura deve evitar premissas fixas que impeçam suporte futuro a outras distribuições Linux.

A implantação deverá ser incremental:

- Começar pela descoberta e pelos diagnósticos somente de leitura.
- Manter os dados da aplicação em locais persistentes configuráveis.
- Isolar integrações de runtimes por meio de adaptadores.
- Evitar modificar drivers, configurações do kernel ou serviços do sistema sem aprovação explícita.
- Fornecer procedimentos claros de instalação, atualização e remoção antes de uma versão pública para usuários finais.

O projeto ainda não declara um instalador estável ou método de implantação pronto para produção.

## 2.13 Tratamento de falhas

As falhas devem ser explícitas, observáveis e seguras.

Exemplos:

- Um dispositivo é identificado, mas seu runtime está indisponível.
- Um runtime está instalado, mas falha na validação.
- Um backend fica indisponível durante a execução.
- A memória ou os recursos do sistema são insuficientes.
- Um volume de armazenamento está ausente ou somente para leitura.
- A categoria de uma tarefa é desconhecida.
- A permissão de nuvem é negada ou o orçamento se esgota.
- O preço de um provedor não pode ser determinado com confiabilidade.

O sistema deve informar a falha, preservar os dados do usuário e escolher somente um caminho de recuperação autorizado. Poderá tentar novamente, enfileirar, adiar, cancelar ou selecionar outro backend local elegível quando a política e a tarefa permitirem. Nunca poderá mudar silenciosamente para execução paga em nuvem.

## 2.14 Sequência de implementação

A implementação deverá avançar em etapas pequenas e testáveis:

1. **Fundação do projeto e repositório:** manter documentação, regras de contribuição e escopo claros.
2. **Descoberta somente de leitura:** identificar sistema operacional, CPU, memória, GPUs, drivers e runtimes.
3. **Capability Registry:** normalizar resultados de descoberta e evidências de validação.
4. **Prova de conceito de runtime local:** conectar um runtime local selecionado por meio de adaptador.
5. **Contrato e classificação de tarefas:** definir metadados, categorias, prioridades e requisitos.
6. **Policy Engine:** implementar regras local-first e autorização explícita de nuvem, com proteção de orçamento zero.
7. **Escalonador inicial:** selecionar backends locais elegíveis e explicar decisões.
8. **Proteção do desktop:** adicionar observação de recursos, filas, adiamento e controles validados de pausa e retomada.
9. **Estado persistente e observabilidade:** tornar configurações, estado e decisões de execução verificáveis.
10. **Integração opcional com nuvem:** somente após testar políticas, preços e controles de autorização.
11. **Expansão de compatibilidade:** validar hardware, runtimes e ambientes Linux adicionais.

Cada etapa deverá possuir critérios de aceitação e testes reproduzíveis. A sequência poderá ser ajustada quando evidências de implementação justificarem, sem ampliar silenciosamente o MVP aprovado.

## 2.15 Decisões em aberto

As decisões a seguir continuam em aberto e deverão ser resolvidas quando a etapa de implementação correspondente for alcançada:

- Ollama é a integração inicial validada; quais runtimes adicionais deverão ser suportados?
- Qual será a taxonomia inicial de categorias de tarefas?
- Quais fontes de telemetria são confiáveis nos ambientes Linux suportados?
- Quais runtimes oferecem capacidades seguras de pausa, retomada e controle de recursos?
- Quais garantias de persistência de fila e cancelamento serão necessárias?
- Quais mecanismos de configuração e armazenamento de segredos serão utilizados?
- Quais provedores de nuvem, se houver, serão suportados primeiro?
- Como funcionarão a reserva de orçamento e a conciliação de cobranças dos provedores?
- Como ampliar os critérios documentados de aceitação do MVP e a validação de referência para uma matriz de hardware suportada?

Essas decisões não devem ser tratadas como definitivas até serem revisadas e aprovadas explicitamente.
