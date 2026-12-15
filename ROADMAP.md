# OpenHybridAI — Project Roadmap / Roadmap do Projeto

**Published prerelease / Pré-lançamento publicado** — [v0.1.0-alpha](https://github.com/MarceloG0m3s/OpenHybridAI/releases/tag/v0.1.0-alpha) · Linux/Bazzite

## Próximos passos / Next steps

**#47 · Instalador Linux.** Validar o atalho no menu real do Bazzite. Abrir duas vezes deve levar à conversa usando uma única API e preservar configurações e modelos. Conferir também a abertura com Ollama parado. O instalador ainda não faz parte dos anexos da alfa.

**#48 · Primeira configuração opcional.** Ajudar quem instala do zero a obter a primeira resposta local. Detectar o Ollama local, explicar como instalar ou iniciar se necessário e reconhecer modelos existentes. Se não houver modelo autorizado, oferecer o catálogo. Analisar o hardware, baixar um modelo e enviar a primeira mensagem exigem decisões separadas. Sem envio automático à nuvem.

**Critério de conclusão.** Em um perfil novo no Bazzite, chegar do atalho à primeira resposta e reabrir o aplicativo com a dispensa das boas-vindas preservada e uma nova escolha de destino. Testar também a recusa do download e a instalação com modelos existentes. Windows continua previsto para a versão seguinte.

**#47 · Linux installer.** Verify the real Bazzite menu shortcut. Opening it twice should reach chat using one API instance and preserve settings and models. Check startup with Ollama stopped. The installer is not yet attached to the alpha release.

**#48 · Optional first-run setup.** Guide a new user to a first local response. Detect local Ollama, explain how to install or start it when needed, and recognize existing models. Offer the catalog if no model is authorized. Keep hardware analysis, download and first message separate user decisions. Never switch to cloud automatically.

**Acceptance.** On a fresh Bazzite profile, reach a first response from the shortcut and remember the skipped welcome panel on reopening, with a fresh destination choice. Also test declining a download and installing with existing models. Windows remains planned for the following version.

**Platform requirement (owner-approved, 2026-12-08):** Windows installation and operation are planned requirements alongside Linux/Bazzite. Future implementation must account for platform-specific paths, installation, runtime startup, and hardware discovery. Windows support must be tested and documented before being advertised as supported; GPU compatibility must be assessed per operating system, driver, and runtime. Windows is deferred to the version after the Linux/Bazzite alpha; it is not yet validated.

**Requisito de plataforma (aprovado pelo responsável, 2026-12-08):** Instalação e funcionamento no Windows são requisitos planejados junto ao Linux/Bazzite. As próximas implementações devem considerar caminhos, instalação, inicialização dos runtimes e identificação de hardware específicos de cada sistema. O suporte ao Windows deve ser testado e documentado antes de ser anunciado como disponível; a compatibilidade das GPUs deve ser avaliada por sistema operacional, driver e runtime. Windows fica para a versão seguinte à alfa Linux/Bazzite; ainda não está validado.

**Skills requirement (owner-approved, 2026-12-08):** Plan support for installing and using skills in OpenHybridAI, including Windows and Linux installation compatibility. Supported skill formats, sources, permissions, and integration behavior remain to be specified and validated. This is planned functionality, not currently implemented support.

**Requisito de skills (aprovado pelo responsável, 2026-12-08):** Planejar suporte à instalação e ao uso de skills no OpenHybridAI, considerando compatibilidade de instalação no Windows e Linux. Formatos, fontes, permissões e comportamento da integração ainda serão especificados e validados. É uma funcionalidade planejada, ainda não implementada.

> **Scope note / Nota de escopo**
>
> This roadmap records the current development direction and the proposed sequence of work. A phase marked as planned is not an implemented feature. Technologies named in this document are candidates for evaluation unless explicitly approved and validated.
>
> Este roadmap registra a direção atual do desenvolvimento e a sequência de trabalho proposta. Uma fase marcada como planejada não representa uma funcionalidade implementada. As tecnologias citadas são candidatas à avaliação, salvo quando explicitamente aprovadas e validadas.

---

## Contents / Sumário

- [1. English](#1-english)
  - [1.1 Purpose](#11-purpose)
  - [1.2 Status legend](#12-status-legend)
  - [1.3 Development phases](#13-development-phases)
  - [1.4 MVP target](#14-mvp-target)
  - [1.5 Release acceptance criteria](#15-release-acceptance-criteria)
  - [1.6 Dependencies and change control](#16-dependencies-and-change-control)
- [2. Português](#2-português)
  - [2.1 Objetivo](#21-objetivo)
  - [2.2 Legenda de status](#22-legenda-de-status)
  - [2.3 Fases de desenvolvimento](#23-fases-de-desenvolvimento)
  - [2.4 Objetivo do MVP](#24-objetivo-do-mvp)
  - [2.5 Critérios de aceitação da versão](#25-critérios-de-aceitação-da-versão)
  - [2.6 Dependências e controle de mudanças](#26-dependências-e-controle-de-mudanças)

---

# 1. English

## 1.1 Purpose

This roadmap defines the proposed development sequence for OpenHybridAI, from the current repository and workstation foundation to the first public alpha release, `v0.1.0-alpha`.

It is intended to:

- Keep implementation aligned with the approved project principles and architecture.
- Make phase dependencies and expected deliverables visible.
- Distinguish completed work from partially completed and planned work.
- Provide verifiable completion criteria instead of relying on informal progress claims.
- Prevent unreviewed scope expansion.

The roadmap is a planning document. Priorities and phase contents may be revised through the project's review process.

## 1.2 Status legend

| Status | Meaning |
|---|---|
| Completed | The defined work for the stated scope has been completed and checked. |
| In progress | Work has started but the phase exit criteria have not all been met. |
| Partially completed | Some initial deliverables are complete; other defined work remains. |
| Planned | Work has not started. |
| Blocked | Work cannot proceed until a dependency or decision is resolved. |

A phase status applies only to the scope described in that phase. Initial hardware validation, for example, does not mean that a reusable diagnostic tool or broad compatibility matrix already exists.

**Implementation checkpoint — 30 November 2026 (through PR #25):** The local-first foundation is operational on the Bazzite reference workstation. See [MVP scope](docs/MVP_SCOPE.md) for configuration and safety boundaries.

| Delivered capability | Evidence / maturity |
|---|---|
| Read-only discovery, capability registry, persistent config/state and Storage Guard | Implemented; reference workstation checked |
| Local-only Ollama adapter, independent AMD/NVIDIA runtimes, explicit model authorization | Local inference validated on both GPUs |
| GPU/CPU/RAM/VRAM telemetry, opt-in routing and priority queues | Implemented; reference runtime and telemetry checks completed |
| Desktop Guard and adaptive recovery | Experimental, opt-in; guard and recovery regression checks and reference tests |
| Resource-aware concurrent admission and final dispatch safety | Experimental, opt-in; [PR #13 hardware report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/13#issuecomment-7264887234), [PR #15](https://github.com/MarceloG0m3s/OpenHybridAI/pull/15) |
| Resident Model Manager (read-only inventory) | [PR #16 hardware report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/16#issuecomment-7265260727): empty, loaded and naturally expired states verified on both runtimes |
| Explicit bounded model retention | [PR #17](https://github.com/MarceloG0m3s/OpenHybridAI/pull/17#issuecomment-7265578247): intervals validated on both Ollama runtimes |
| Resident-aware routing and shared runtime interface | [PR #18](https://github.com/MarceloG0m3s/OpenHybridAI/pull/18#issuecomment-7266605770), [PR #19](https://github.com/MarceloG0m3s/OpenHybridAI/pull/19#issuecomment-7267125733); opt-in routing, no budget discount |
| Experimental llama.cpp adapter and native Unix transport | [PR #20](https://github.com/MarceloG0m3s/OpenHybridAI/pull/20#issuecomment-7267995015), [PR #21](https://github.com/MarceloG0m3s/OpenHybridAI/pull/21#issuecomment-7268235786): CUDA and Vulkan generation, refusal and cleanup validated sequentially; not exposed by public API |
| Supervised llama-server lifecycle | [PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384): sequential CUDA/Vulkan startup refusal, authorized start and generation, network isolation, stop, cleanup and post-stop refusal verified; no crash recovery |
| Managed catalog | [PR #23](https://github.com/MarceloG0m3s/OpenHybridAI/pull/23#issuecomment-7294263315): 178 tests and temporary configuration of four definitions, API refusal with feature disabled, original config and containers unchanged |
| Explicit managed API | [PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579): 194 tests, sequential CUDA 97.676 s and Vulkan 11.335 s end-to-end with real guard, scheduler and cleanup |
| CUDA cache investigation | [Experiment](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7297345734): standalone lifecycle baseline 100.031 s, cold cache 97.659 s, reused cache 9.481 s; integrated implementation validated in [PR #25](https://github.com/MarceloG0m3s/OpenHybridAI/pull/25#issuecomment-7298859210): cold 96.278 s, warm 11.497 s |

Reference dual-GPU trial: two independent HTTP 200 inferences, peak two reservations, sampled utilization 96% NVIDIA and 97% AMD with both reservations active, total 13.70 s, minimum available RAM 7419 MiB, peak core temperatures 61.03 °C / 58 °C. This establishes experimental concurrent execution on this workstation, not a speedup benchmark, sustained stability, shared VRAM, desktop frametime protection or universal compatibility. Parallel mode remains off by default. The post-trial configuration returned to sequential mode. CI through PR #28 passed 245 tests on Python 3.11–3.13; local tests reported OK.

Reference benchmark completed ([PR #26](https://github.com/MarceloG0m3s/OpenHybridAI/pull/26#issuecomment-7300725987)): 12 warmups and 12 measured requests, verified identical GGUF weights, three matched prompts per runtime, unloaded models and warmed caches. Median API latency / generated tokens/s: Ollama CUDA 5.584 s / 91.49, Ollama ROCm 2.915 s / 116.31, llama.cpp CUDA 8.607 s / 91.51, llama.cpp Vulkan 6.619 s / 136.64. Both inventories empty and configuration preserved after cleanup. These are workstation-specific short-request results, not a universal ranking; no desktop frametime or energy measurement.

PR #27 reference validation ([report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): two successful Ollama requests with overlapping reservations on distinct PCI identities, 91.516 s total, 89.43 NVIDIA / 114.28 AMD generated tokens/s. Matching reservation releases, empty Ollama inventories and unchanged original configuration/container inventory were confirmed. Preflight refused insufficient RAM before dispatch; closing unused desktop applications restored headroom. No simultaneous compute telemetry or desktop frametime measurement.

Experimental mixed-engine concurrency (PR #28) is off by default. Explicitly set `managed_execution.mixed_concurrency` to true along with `managed_execution.enabled` and `concurrency.enabled`. Require adaptive Desktop Guard, two distinct mapped Ollama GPUs, managed alternatives on those GPUs, and complete positive budgets for both catalogs. The API combines the Ollama runtime budgets and managed startup budgets for per-process physical PCI admission; at most two distinct GPUs and one managed container lane, with legacy auto routing still exclusive and Ollama-only. Managed startup reserves the full budget before construction and rechecks aggregate RAM, target VRAM, PCI identity and freshness at actual startup. Generation requires another fresh guard/dispatch commitment. Managed checks require complete Ollama inventories, with the same mapped GPU empty; a complete nonempty inventory on the other mapped GPU is permitted. New Ollama dispatch is refused during managed startup/cleanup transitions; an already authorized opposite-GPU request can continue. A ready managed container is the only allowed labeled container during opposite-GPU Ollama dispatch. With residency disabled, cleanup remains mandatory before managed success and before slot release. Cleanup uncertainty and post-commit Ollama failure latch shared admission, while owned managed cleanup still proceeds. No automatic retry, active cancellation, simultaneous managed containers, cross-process lease or proof of actual Ollama GPU placement; optional managed residency is described below. Verify the backend device mappings independently and exclude external workloads. The operator must explicitly configure experimental budgets; these are not hard allocations. Reference physical mixed-engine validation completed ([PR #28 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): both Ollama/llama.cpp cross-GPU combinations returned successful local responses with matching reservation releases, unchanged permanent configuration and verified cleanup. The foreground-priority retest observed 39 dual-reservation samples, seven with both GPUs above 20% utilization. The earlier managed HTTP 503 was investigated; shorter prompts ended naturally on both engines, but the original failure's root cause remains unconfirmed. Different prompt lengths and sampled telemetry do not establish a comparative speedup, sustained stability or desktop frametime protection.

Experimental managed residency (PR #29): set `managed_execution.resident_idle_seconds` to an integer from 1 to 30 only in explicit mixed-concurrency mode. Zero (default) preserves per-request destruction and existing API behavior. One owned llama.cpp manager may be retained after a successful response; the same explicit runtime and authorized alias may reuse it with fresh device, inventory and guard/dispatch checks. The idle timer uses monotonic time and is renewed after successful generation. Idle reservations continue to count the full declared RAM budget and exclude the same physical PCI and any second managed runtime; legacy automatic routing remains Ollama-only and exclusive. Opposite-GPU Ollama may still run, subject to guard, admission and lifecycle checks. The scheduler exposes `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` and `resident_reservations`; `reservations` includes both active and idle reservations, while active counts exclude idle reservations. A cleanup claim temporarily occupies the slot. The process-local monitor polls every second and attempts eviction on expiry, queued competing work, background guard pressure/unavailable telemetry or shared uncertainty. Eviction is not an exact deadline or continuous cutoff and never preempts active inference. If a request claims an already expired manager, it is refused and cleaned without retry. Graceful API shutdown joins handlers, stops the monitor and cleans owned idle containers; a crash can leave labeled orphans and there is no automatic adoption. Failed cleanup latches shared uncertainty; no automatic retry. During monitor/cleanup transitions new Ollama dispatch may be refused. The request-level `keep_alive_seconds` remains unsupported for managed runtimes; this separate configuration option is required. With opt-in metrics, `managed_reused` indicates reuse, startup time is zero on reuse and `managed_cleanup_ms` is null when cleanup is deferred beyond the response; actual retention may be shorter or absent. Only lifecycle metadata is journaled. No prompt cache feature, OS memory allocation guarantee or second managed lane. Reference physical residency validated ([PR #29 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/29#issuecomment-7427459529)): same owned container and reservation reused, CUDA 97.087 to 1.057 s and Vulkan 6.541 to 0.902 s, both natural expiry and verified graceful shutdown on Vulkan. Single pairs, different output lengths and cold CUDA startup/prefill; not universal speedups or controlled benchmarks.

Experimental intelligent routing (PR #30): send `auto_route: true` and `intelligent_route: true` on `POST /v1/inference`, with parallel admission and adaptive Desktop Guard enabled. Do not combine with `prefer_resident` or an explicit runtime. The default and legacy routes are unchanged. In explicit mixed mode, the configured managed alternatives participate only after a successful managed inference for their exact alias in the same API process, current device verification and compatible complete Ollama inventory. Ollama requires a currently available authorized model and historical backend validation. Request-level keep-alive excludes managed candidates. Ranking checks current PCI identity, guard and memory headroom first (full new budgets; an already owned idle managed reservation remains fully accounted). Among eligible candidates, background/opportunistic prefer non-desktop GPUs; then lower 10-percentage-point utilization bands, confirmed residence, recent measured decode throughput when every finalist has evidence, exact utilization, free VRAM, default runtime and name. History is process-local, at most 128 runtime/model/identity entries with five successful samples each, at least two valid samples of 16 or more generated tokens within 900 seconds; Ollama identity includes its validation key. This is a heuristic, not a latency prediction or controlled benchmark. Diagnostic ranking precedes bounded priority admission; selected-runtime acquisition remains exclusive, including when reclaiming its own idle managed reservation. Other idle managers can be evicted by the existing competing-queue monitor. If conditions change, the ordinary runtime-specific validation, full startup reservation (when new), fresh adaptive guard and final dispatch authorization still apply; no automatic retry or rerouting. A selected event and successful response `routing` expose candidate metadata, exclusions and whether throughput was used, never prompt/response text. No automatic learning persisted across restarts, cloud fallback, active preemption or changes to GUI/security boundaries. Physical routing validation pending.

**Owner-approved near-term PR sequence (2026-12-03):**

| PR | Scope | Status |
|---|---|---|
| #27 | Physical GPU admission | Merged; reference validation completed |
| #28 | Mixed engine concurrency | Merged; reference foreground validation completed |
| #29 | Managed runtime residency | Merged; reference reuse, expiry and shutdown validated |
| #30 | Intelligent runtime routing | Experimental implementation; physical validation pending |
| #31 | Desktop responsiveness | Reference run reviewed in #46 |
| #32 | GUI foundation | Installed UI accepted in #42 |
| #33 | Hardware dashboard | Implemented; installed UI accepted in #42 |
| #34 | AI chat interface: local Nemotron Bolt + NVIDIA Nemotron Ultra API | Local inference and live NVIDIA endpoint validated; installed UI accepted in #42 |
| #35 | Scheduler and runtime manager | Merged |
| #36 | Curated free local model catalog and confirmed downloads | Merged; physical download acceptance tracked separately |
| #37 | Memory messages and platform requirements | Merged |
| #38 | Read-only settings and diagnostics | Merged; owner browser acceptance confirmed |
| #39 | Reproducible Linux installation and alpha acceptance | Merged |
| #40 | Consented GPU and CPU/RAM catalog estimates | Merged; owner accepted browser presentation; physical validation pending |
| #41 | Open in Conversation with an explicit local/online choice | Merged |
| #42 | Linux/Bazzite alpha candidate preparation and evidence | Merged; installed UI accepted by owner |
| #43 | Online and real download recovery acceptance | Merged; online/manual recovery passed; startup correction merged in #44 |
| #44 | Offline Ollama startup recovery | Merged; isolated recovery and reference startup passed |
| #45 | Final alpha package | Merged |
| #46 | [Browser timing and manual restart](docs/ALPHA_REBOOT.md) | Verified on Bazzite, alpha published |
| #47 | Linux installer and menu shortcut | Isolated checks passed, desktop validation pending |
| #48 | First-run setup | Optional welcome and send-time picker implemented, browser acceptance pending |

The GUI foundation is advanced from the original Phase 08 sequence; it exposes only implemented capabilities, preserving the API security boundary. On the Bazzite reference workstation, Nemotron 3.5 Bolt E4B Q4 was installed in the AMD Ollama store, allow-listed, and returned a successful response through `POST /v1/inference`; Ollama reported 100% GPU placement with an 8,192-token context. PR #34 also validated the NVIDIA API integration. PR #36 adds a curated no-cost local catalog with explicit downloads and conservative GPU-memory estimates; physical GPU compatibility remains a later validation phase. React + TypeScript remains a later migration. Agents, multimodal and remote access remain future work.

## 1.3 Development phases

### Phase 00 — Workstation foundation and initial validation

**Status:** Initial hardware validation completed; read-only diagnostics implemented; broader reproducibility remains pending.

**Objective:** Establish and record the reference development workstation and confirm the initial hardware environment is usable for project development.

**Scope and deliverables:**
- Prepare the Linux reference development environment.
- Identify the workstation's CPU, memory, GPUs, drivers, and relevant compute runtimes.
- Perform initial AMD and NVIDIA workload checks on the reference workstation.
- Record the tested environment and the limits of the results.
- Keep hardware devices and vendor-specific execution paths independent unless shared execution is separately implemented and validated.

**Exit criteria:**
- The reference development environment is available.
- Initial hardware tests have recorded results.
- The documentation distinguishes tested facts from assumptions and unverified compatibility.

**Notes:** This phase records the initial workstation baseline. It does not claim universal hardware compatibility or replace future automated and repeatable diagnostics.

### Phase 01 — Project and repository foundation

**Status:** Core foundation delivered; ongoing documentation and review.

**Objective:** Establish the development workflow, project documentation, and repository conventions needed for controlled implementation.

**Scope and deliverables:**
- Maintain the GitHub repository and its contribution workflow.
- Maintain `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, and this `ROADMAP.md`.
- Keep development instructions and core documentation consistent with approved project decisions.
- Establish branch-based work, focused commits, pull requests, review, and owner-controlled merges.
- Organize the local development workflow, including Codex where applicable.
- Define the MVP scope and its acceptance criteria before implementation expands.

**Exit criteria:**
- Core project documents are present, internally consistent, and reviewed.
- Contributors can follow the documented branch and pull-request workflow.
- The MVP scope and acceptance criteria have been reviewed and approved by the project owner.

### Phase 02 — Storage and container foundation

**Status:** Partially completed; configurable storage, guards, persistence and reference container deployment implemented; broader recovery/retention procedures pending.

**Objective:** Establish reliable storage boundaries and an isolated environment for application services and supporting workloads.

**Scope and deliverables:**
- Preserve the separation between large AI assets and persistent application data.
- Use configurable storage locations rather than fixed disk device names.
- Validate mount availability and write permissions before application use.
- Establish a container workflow for services that benefit from isolation.
- Define persistent volumes, configuration locations, logs, and state locations.
- Document backup, restore, and data-retention expectations before automated cleanup is introduced.

**Reference development layout:**

| Location | Intended contents |
|---|---|
| `/var/mnt/openhybridai/` | Models, containers, datasets, workflows, outputs, cache, and temporary workload data |
| `/var/mnt/openhybridai-data/` | Configurations, databases, logs, application state, and persistent volumes |

These paths describe the current reference environment. They are not mandatory paths for every installation. The application must not depend on fixed identifiers such as `/dev/sdb` or `/dev/sdc`.

**Exit criteria:**
- Storage locations are configurable and their availability can be checked.
- Application state is separated from replaceable AI assets and cache.
- Required services can be run in the selected isolated environment.
- Persistence behavior and basic recovery procedures are documented and tested.

### Phase 03 — Local AI execution

**Status:** Ollama public execution validated; internal llama.cpp CUDA/Vulkan validated via native Unix sockets; supervised lifecycle validated; managed catalog validated, explicit sequential API integration validated on both reference GPUs; persistent CUDA cache validated on reference RTX 2060; matched benchmark runner reference-validated; physical PCI admission hardened; mixed-engine explicit concurrency reference-validated (foreground); managed residency reference-validated; intelligent routing experimental, physical validation pending; automatic mixed routing and broader CPU/runtime compatibility pending.

**Objective:** Establish the first supported local inference path and a consistent way to identify usable execution backends.

**Scope and deliverables:**
- Implement read-only system and hardware discovery suitable for the application.
- Introduce a Capability Registry that distinguishes detected, available, and validated capabilities.
- Evaluate local inference runtimes, including Ollama and llama.cpp.
- Select and integrate the first local runtime through an adapter.
- Validate CPU, AMD, and NVIDIA execution paths independently where supported.
- Record model, runtime, driver, and hardware requirements for each validated path.

**Exit criteria:**
- At least one local inference runtime is integrated and reproducibly tested.
- Backend capability reporting does not confuse device detection with successful execution.
- A workload can be run locally through the documented interface.
- Unsupported hardware and runtime combinations fail clearly without being represented as supported.

### Phase 04 — Intelligent resource management and desktop protection

**Status:** In progress — priority scheduling, resource telemetry, adaptive protection and experimental concurrent admission delivered; resident lifecycle, mixed-engine dispatch and desktop validation remain.

**Objective:** Protect interactive workstation use while managing AI workloads according to available resources and workload priority.

**Scope and deliverables:**
- Define workload priority and resource metadata.
- Observe relevant CPU, system-memory, GPU, and device-memory pressure where reliable telemetry is available.
- Prioritize interactive desktop responsiveness and user-requested foreground work.
- Reduce background concurrency or defer new work under resource pressure.
- Reduce workload intensity only where the selected runtime exposes a validated safe control.
- Pause eligible background workloads when supported and necessary.
- Re-evaluate resource availability and resume eligible work gradually.
- Explain scheduling decisions and unavailable controls.

**Exit criteria:**
- Background workloads can be queued or deferred when resources are constrained.
- The system does not assume that every runtime supports throttling, pause, or resume.
- Any implemented pause/resume behavior is validated for the specific runtime.
- Resource-management behavior does not silently terminate or discard user work.
- Desktop protection behavior is tested and documented.

### Phase 05 — Hybrid execution and cloud policy

**Status:** Local-first policy remains the default; one NVIDIA Nemotron text endpoint with per-request confirmation is in implementation; general cloud providers and paid-use budget controls remain planned.

**Objective:** Add optional cloud execution without weakening local-first behavior, user authorization, privacy, or spending controls.

**Scope and deliverables:**
- Define workload categories and their remote-processing permissions.
- Implement policy checks before any cloud request.
- Require explicit authorization for paid cloud execution.
- Treat a cloud budget of `R$ 0` as a prohibition on paid cloud execution.
- Prevent automatic dispatch when the expected cost cannot be reliably determined.
- Keep provider integrations behind a Cloud Adapter.
- Evaluate LiteLLM and direct provider integrations without assuming either is already selected.
- Report authorization, budget, provider, and routing decisions.
- Ensure local execution failures do not silently authorize cloud execution.

**Exit criteria:**
- Cloud requests are denied unless all applicable category, provider, authorization, data, and budget checks pass.
- Zero-budget behavior is tested.
- Unknown workload categories are not automatically sent to cloud.
- Cost uncertainty fails closed rather than triggering dispatch.
- At least one provider integration is validated before being described as supported; otherwise cloud remains unavailable or explicitly experimental.

### Phase 06 — Agents and workflow automation

**Status:** Planned.

**Objective:** Support controlled multi-step AI workflows and automation while preserving user oversight.

**Scope and deliverables:**
- Define the boundary between an AI workload, an agent, and an external action.
- Evaluate LangGraph for agent/workflow orchestration.
- Evaluate n8n for external workflow automation and integrations.
- Require explicit permission for actions that affect external services, user data, or the host system.
- Record workflow status, tool calls, failures, and relevant execution decisions.
- Provide cancellation and failure-handling behavior appropriate to each workflow.

**Exit criteria:**
- At least one approved workflow can be executed and inspected end to end.
- External actions respect authorization boundaries.
- Failures and partial completion are visible to the user.
- No agent receives unrestricted permission merely because it is part of an automated workflow.

### Phase 07 — Multimodal capabilities

**Status:** Planned.

**Objective:** Evaluate and integrate selected image, audio, and other multimodal workloads through the same policy and scheduling model.

**Scope and deliverables:**
- Evaluate ComfyUI for image-generation workflows.
- Evaluate Whisper for speech recognition and transcription.
- Evaluate text-to-speech (TTS) options.
- Route multimodal workloads through the same workload classification, backend capability, resource, and privacy controls.
- Document model and runtime requirements for each validated integration.

**Exit criteria:**
- Each included modality has at least one reproducibly validated workflow.
- Resource and storage requirements are documented.
- Multimodal tasks respect local/cloud policy and desktop protection.
- Unvalidated integrations remain clearly marked as experimental or planned.

### Phase 08 — Centralized user interface

**Status:** Planned.

**Objective:** Provide a coherent interface for observing and managing the capabilities that have actually been implemented.

**Scope and deliverables:**
- Evaluate Open WebUI as a possible interface integration.
- Present available runtimes and validated backends accurately.
- Expose workload status, queue state, and relevant resource information.
- Make cloud permissions and spending controls understandable and inspectable.
- Surface errors and explain why a workload was selected, deferred, paused, or rejected.
- Avoid presenting planned integrations as available controls.

**Exit criteria:**
- Users can inspect the implemented system state from the selected interface.
- Workload and policy decisions are understandable.
- Interface actions enforce the same authorization rules as the underlying services.
- Unavailable features are not presented as operational.

### Phase 09 — Security and controlled remote access

**Status:** Planned.

**Objective:** Strengthen protection of local services, credentials, user data, and any explicitly enabled remote access.

**Scope and deliverables:**
- Define authentication and authorization boundaries.
- Protect credentials and secrets using an appropriate mechanism.
- Apply least privilege to services and integrations.
- Keep local services private by default.
- Evaluate VPN-based remote access where required.
- Document network exposure, access control, and data-flow implications.
- Provide safe setup, update, backup, and removal procedures.

**Exit criteria:**
- Services expose only the interfaces required for their intended use.
- Authentication and authorization are tested for enabled access paths.
- Secrets are not stored in source control or ordinary logs.
- Remote access is disabled unless explicitly configured by the user.
- Security limitations and operational requirements are documented.

### Phase 10 — Integration, validation, and first alpha release

**Status:** Planned.

**Objective:** Integrate the approved MVP components, validate end-to-end behavior, and prepare the first public alpha release, `v0.1.0-alpha`.

**Scope and deliverables:**
- Verify that implemented components follow `ARCHITECTURE.md`.
- Run end-to-end tests for the approved MVP workflows.
- Validate local-first routing and desktop protection.
- Validate cloud authorization and spending safeguards if cloud execution is included in the release.
- Verify configuration persistence, logging, and recovery behavior.
- Document supported and unsupported hardware/runtime combinations.
- Provide installation, upgrade, backup, and removal instructions appropriate to the alpha.
- Publish known limitations and release notes.

**Exit criteria:**
- The release scope is explicitly defined and all included features have reproducible validation.
- No known critical issue violates the project's authorization, privacy, data-protection, or desktop-protection requirements.
- Unsupported features are disabled or clearly identified as experimental.
- Installation and removal instructions have been tested on the declared reference environment.
- The release notes accurately describe limitations and compatibility.
- The project owner approves the release.

## 1.4 MVP target

The MVP is the smallest coherent system that demonstrates the project's core value without requiring every planned extension.

The proposed MVP baseline is:

- Read-only discovery of the reference Linux workstation.
- A Capability Registry that distinguishes detected, available, and validated backends.
- At least one validated local inference runtime.
- Workload metadata and basic local-first backend selection.
- Basic desktop protection through queueing, deferral, and conservative scheduling.
- Persistent configuration and state with inspectable logs.
- Clear user-visible status and diagnostics.
- Explicitly defined cloud policy boundaries. Paid cloud execution must remain disabled unless the full authorization and budget controls are implemented and validated.

Agent automation, multimodal integrations, expanded remote access, additional runtimes, and broader hardware compatibility may be delivered incrementally. They are not automatically required for the first MVP unless the project owner approves them as release requirements.

The exact MVP scope and acceptance tests must be reviewed and approved before implementation of the MVP proceeds.

## 1.5 Release acceptance criteria

The `v0.1.0-alpha` release should not be declared ready based only on successful component installation. The release candidate must demonstrate the approved end-to-end workflows.

Minimum acceptance areas:

- **Installation and operation:** the documented alpha setup works on the declared reference environment.
- **Hardware discovery:** detected, available, and validated states are reported accurately.
- **Local inference:** the selected local runtime completes documented test workloads.
- **Scheduling:** local-first selection and basic queue/defer behavior work as documented.
- **Desktop protection:** the system follows its priority rules and does not claim unsupported runtime controls.
- **Cloud safeguards:** if cloud execution is exposed, category authorization, explicit consent, zero-budget denial, and cost uncertainty behavior pass tests.
- **Persistence:** configuration and state survive the documented restart scenarios.
- **Diagnostics:** failures and routing decisions can be inspected without exposing secrets or private payloads.
- **Documentation:** supported configurations, known limitations, and recovery procedures are available.
- **Owner approval:** the project owner approves the release candidate.

## 1.6 Dependencies and change control

### Phase dependencies

The expected dependency sequence is:

- Phase 00 provides the reference workstation baseline.
- Phase 01 establishes repository conventions and approved scope.
- Phase 02 provides storage and service isolation foundations.
- Phase 03 depends on the development foundation and provides local execution backends.
- Phase 04 depends on workload and backend information from Phase 03.
- Phase 05 depends on workload classification and policy boundaries; it must not bypass Phase 03 or the user's authorization.
- Phase 06 depends on stable workload, policy, and execution interfaces.
- Phase 07 depends on validated runtime and scheduling interfaces.
- Phase 08 depends on the capabilities it presents; it must not imply functionality that is not implemented.
- Phase 09 must be completed to the level required by any service or remote-access feature exposed in a release.
- Phase 10 integrates only the approved and validated release scope.

Some documentation, research, and isolated proofs of concept may proceed in parallel. A dependent feature must not be represented as complete before its required foundations are validated.

### Change control

- Changes to phase scope, priorities, or release criteria must be reviewed with the project owner.
- New technologies are candidates until evaluated and approved.
- A successful proof of concept does not automatically make an integration supported.
- Phase completion requires evidence appropriate to its exit criteria.
- The roadmap must be updated when an approved architectural decision materially changes the development sequence.
- Work should follow the repository's branch, commit, and pull-request workflow.
- The project owner retains control of pull-request merges and release approval.

---

# 2. Português

## 2.1 Objetivo

Este roadmap define a sequência proposta de desenvolvimento do OpenHybridAI, desde a estrutura atual do repositório e da estação de trabalho até a primeira versão alpha pública, `v0.1.0-alpha`.

Seus objetivos são:

- Manter a implementação alinhada aos princípios e à arquitetura aprovados.
- Tornar visíveis as dependências entre fases e as entregas esperadas.
- Diferenciar trabalho concluído, parcialmente concluído e planejado.
- Estabelecer critérios verificáveis de conclusão, evitando depender de afirmações informais de progresso.
- Evitar a ampliação de escopo sem revisão.

O roadmap é um documento de planejamento. Prioridades e conteúdo das fases poderão ser revisados por meio do fluxo de aprovação do projeto.

## 2.2 Legenda de status

| Status | Significado |
|---|---|
| Concluída | O trabalho definido para o escopo indicado foi concluído e conferido. |
| Em andamento | O trabalho começou, mas nem todos os critérios de conclusão da fase foram atendidos. |
| Parcialmente concluída | Algumas entregas iniciais foram concluídas; ainda há trabalho previsto pendente. |
| Planejada | O trabalho ainda não começou. |
| Bloqueada | O trabalho não pode prosseguir até que uma dependência ou decisão seja resolvida. |

O status de uma fase se aplica somente ao escopo descrito nela. A validação inicial de hardware, por exemplo, não significa que já exista uma ferramenta de diagnóstico reutilizável ou uma matriz ampla de compatibilidade.

**Marco de implementação — 30 de novembro de 2026 (até o PR #25):** A base local-first está operacional na estação de referência Bazzite. Consulte o [escopo do MVP](docs/MVP_SCOPE.md) para configuração e limites de segurança.

| Capacidade entregue | Evidência / maturidade |
|---|---|
| Descoberta somente de leitura, registro de capacidades, configuração/estado persistentes e Storage Guard | Implementado; estação de referência verificada |
| Adaptador Ollama local-only, runtimes AMD/NVIDIA independentes, autorização explícita de modelos | Inferência local validada nas duas GPUs |
| Telemetria de GPU/CPU/RAM/VRAM, roteamento opcional e filas por prioridade | Implementado; verificações de runtimes e telemetria concluídas na referência |
| Desktop Guard e recuperação adaptativa | Experimental, opcional; regressões de proteção/recuperação e testes de referência |
| Admissão concorrente ciente de recursos e segurança final de despacho | Experimental, opcional; [relatório de hardware do PR #13](https://github.com/MarceloG0m3s/OpenHybridAI/pull/13#issuecomment-7264887234), [PR #15](https://github.com/MarceloG0m3s/OpenHybridAI/pull/15) |
| Resident Model Manager (inventário somente de leitura) | [Relatório de hardware do PR #16](https://github.com/MarceloG0m3s/OpenHybridAI/pull/16#issuecomment-7265260727): estados vazio, carregado e expirado naturalmente verificados nos dois runtimes |
| Permanência explícita e limitada de modelos | [PR #17](https://github.com/MarceloG0m3s/OpenHybridAI/pull/17#issuecomment-7265578247): intervalos validados nos dois runtimes Ollama |
| Roteamento ciente de residência e interface compartilhada | [PR #18](https://github.com/MarceloG0m3s/OpenHybridAI/pull/18#issuecomment-7266605770), [PR #19](https://github.com/MarceloG0m3s/OpenHybridAI/pull/19#issuecomment-7267125733); roteamento opcional, sem desconto de orçamento |
| Adaptador experimental llama.cpp e Unix nativo | [PR #20](https://github.com/MarceloG0m3s/OpenHybridAI/pull/20#issuecomment-7267995015), [PR #21](https://github.com/MarceloG0m3s/OpenHybridAI/pull/21#issuecomment-7268235786): geração CUDA e Vulkan, recusa e limpeza validadas sequencialmente; sem exposição pela API pública |
| Ciclo de vida supervisionado do llama-server | [PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384): recusa de início, início e geração autorizados, isolamento de rede, encerramento, limpeza e recusa pós-encerramento validados sequencialmente em CUDA/Vulkan; sem recuperação após crash |
| Catálogo gerenciado | [PR #23](https://github.com/MarceloG0m3s/OpenHybridAI/pull/23#issuecomment-7294263315): 178 testes e configuração temporária de quatro definições, recusa pela API com recurso desativado, configuração e contêineres originais intactos |
| API gerenciada explícita | [PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579): 194 testes, CUDA sequencial 97,676 s e Vulkan 11,335 s de ponta a ponta com guard, escalonador e limpeza reais |
| Investigação do cache CUDA | [Experimento](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7297345734): ciclo de vida isolado referência 100,031 s, cache frio 97,659 s, reutilizado 9,481 s; implementação integrada validada no [PR #25](https://github.com/MarceloG0m3s/OpenHybridAI/pull/25#issuecomment-7298859210): frio 96,278 s, aquecido 11,497 s |

Teste de referência com duas GPUs: duas inferências independentes HTTP 200, pico de duas reservas, utilização amostral de 96% NVIDIA e 97% AMD com ambas as reservas ativas, total de 13,70 s, RAM disponível mínima de 7419 MiB, temperaturas máximas dos núcleos de 61,03 °C / 58 °C. Isso demonstra execução concorrente experimental nesta estação, não ganho comparável de desempenho, estabilidade prolongada, VRAM compartilhada, proteção de frametime do desktop ou compatibilidade universal. O modo paralelo permanece desativado por padrão. Após o teste, a configuração retornou ao modo sequencial. O CI até o PR #28 aprovou 245 testes em Python 3.11–3.13; testes locais reportados como OK.

Benchmark de referência concluído ([PR #26](https://github.com/MarceloG0m3s/OpenHybridAI/pull/26#issuecomment-7300725987)): 12 aquecimentos e 12 solicitações medidas, pesos GGUF idênticos verificados, três prompts comparáveis por runtime, modelos descarregados e caches aquecidos. Mediana de latência da API / tokens gerados por segundo: Ollama CUDA 5,584 s / 91,49, Ollama ROCm 2,915 s / 116,31, llama.cpp CUDA 8,607 s / 91,51, llama.cpp Vulkan 6,619 s / 136,64. Inventários vazios e configuração preservada após limpeza. Resultados de solicitações curtas nesta estação, não ranking universal; sem medição de frametime ou energia.

Validação de referência do PR #27 ([relatório](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): duas solicitações Ollama bem-sucedidas com reservas sobrepostas em PCIs distintos, 91,516 s no total, geração de 89,43 tokens/s NVIDIA e 114,28 AMD. Liberações correspondentes, inventários Ollama vazios e configuração/inventário original de contêineres preservados. A verificação prévia recusou RAM insuficiente antes do despacho; fechar aplicativos não utilizados recuperou a folga. Sem telemetria de computação simultânea ou medição de frametime.

A concorrência multimotor experimental (PR #28) fica desativada por padrão. Defina explicitamente `managed_execution.mixed_concurrency` como true juntamente com `managed_execution.enabled` e `concurrency.enabled`. Exige Desktop Guard adaptativo, duas GPUs Ollama distintas mapeadas, alternativas gerenciadas nessas GPUs e orçamentos positivos completos para os dois catálogos. A API combina orçamentos Ollama e de início gerenciado para admissão por PCI físico no processo; no máximo duas GPUs distintas e uma vaga de contêiner gerenciado, com roteamento automático legado ainda exclusivo e somente Ollama. O início gerenciado reserva o orçamento integral antes da construção e revalida RAM agregada, VRAM alvo, identidade PCI e atualidade no início efetivo. A geração exige novo guard atual e confirmação de despacho. As verificações gerenciadas exigem inventários Ollama completos, com a GPU mapeada correspondente vazia; inventário completo não vazio na outra GPU mapeada é permitido. Novos despachos Ollama são recusados durante transições de início/limpeza gerenciada; uma solicitação já autorizada na outra GPU pode continuar. Um contêiner gerenciado pronto é o único contêiner rotulado permitido durante despacho Ollama na outra GPU. Com residência desativada, a limpeza é obrigatória antes do sucesso gerenciado e da liberação da vaga. Incerteza de limpeza e falha Ollama após confirmação bloqueiam admissão compartilhada, mantendo a limpeza gerenciada própria. Sem retry automático, cancelamento ativo, contêineres gerenciados simultâneos, lease entre processos ou prova da GPU efetivamente utilizada pelo Ollama; residência gerenciada opcional descrita abaixo. Verifique os mapeamentos dos backends de forma independente e exclua cargas externas. O operador deve configurar explicitamente os orçamentos experimentais; não são alocações rígidas. Validação física multimotor de referência concluída ([relatório do PR #28](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): ambas as combinações Ollama/llama.cpp entre GPUs retornaram respostas locais bem-sucedidas, com liberações correspondentes, configuração permanente intacta e limpeza verificada. O reteste em prioridade foreground observou 39 amostras com duas reservas, sete com ambas as GPUs acima de 20% de utilização. O HTTP 503 gerenciado anterior foi investigado; prompts mais curtos terminaram naturalmente nos dois motores, mas a causa original permanece não confirmada. Comprimentos de prompts diferentes e telemetria amostral não estabelecem ganho comparativo, estabilidade prolongada ou proteção do frametime.

Residência gerenciada experimental (PR #29): defina `managed_execution.resident_idle_seconds` como inteiro de 1 a 30 apenas no modo multimotor explicitamente habilitado. Zero (padrão) preserva a destruição por solicitação e o comportamento existente da API. Um gerenciador llama.cpp próprio pode permanecer após resposta bem-sucedida; o mesmo runtime explícito e alias autorizado podem reutilizá-lo com novas verificações de dispositivo, inventário, guard e despacho. O prazo ocioso usa relógio monotônico e é renovado após geração bem-sucedida. Reservas ociosas continuam contabilizando todo o orçamento declarado de RAM e excluem o mesmo PCI físico e qualquer segundo runtime gerenciado; roteamento automático legado continua exclusivo e somente Ollama. Ollama na outra GPU pode executar, sujeito ao guard, à admissão e às verificações de ciclo de vida. O escalonador expõe `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` e `resident_reservations`; `reservations` inclui reservas ativas e ociosas, enquanto as contagens ativas excluem as ociosas. A obtenção exclusiva para limpeza ocupa temporariamente a vaga. O monitor no processo verifica a cada segundo e tenta remover por expiração, tarefa concorrente na fila, pressão do guard em background/telemetria indisponível ou incerteza compartilhada. A remoção não é prazo exato nem corte contínuo e nunca interrompe inferência ativa. Se uma solicitação obtiver gerenciador já expirado, é recusada e limpa sem retry. Encerramento normal da API aguarda handlers, para o monitor e limpa contêineres ociosos próprios; crash pode deixar órfãos rotulados sem adoção automática. Falha de limpeza ativa bloqueio compartilhado por incerteza; sem retry automático. Durante transições de monitor/limpeza novos despachos Ollama podem ser recusados. `keep_alive_seconds` por solicitação continua não suportado para runtimes gerenciados; exige-se esta opção separada de configuração. Com métricas opcionais, `managed_reused` indica reutilização, tempo de início é zero na reutilização e `managed_cleanup_ms` é null quando a limpeza é adiada para depois da resposta; permanência real pode ser menor ou inexistente. Somente metadados do ciclo de vida são registrados. Sem recurso de cache de prompt, garantia de alocação de memória pelo SO ou segunda vaga gerenciada. Residência física validada na referência ([relatório PR #29](https://github.com/MarceloG0m3s/OpenHybridAI/pull/29#issuecomment-7427459529)): mesmo contêiner próprio e reserva reutilizados, CUDA 97,087 para 1,057 s e Vulkan 6,541 para 0,902 s, expiração natural em ambos e encerramento normal verificado no Vulkan. Pares únicos, tamanhos de saída diferentes e início/prefill CUDA frio; não são ganhos universais nem benchmarks controlados.

Roteamento inteligente experimental (PR #30): envie `auto_route: true` e `intelligent_route: true` em `POST /v1/inference`, com admissão paralela e Desktop Guard adaptativo habilitados. Não combine com `prefer_resident` ou runtime explícito. Padrão e roteamento legado permanecem inalterados. No modo multimotor explícito, alternativas gerenciadas configuradas só participam após uma inferência gerenciada bem-sucedida para seu alias exato no mesmo processo da API, verificação atual do dispositivo e inventário Ollama completo compatível. Ollama exige modelo autorizado disponível e validação histórica do backend. Keep-alive por solicitação exclui candidatos gerenciados. A ordenação verifica primeiro PCI, guard e margem de memória (orçamentos integrais para novos inícios; reserva gerenciada ociosa própria permanece integralmente contabilizada). Entre elegíveis, background/opportunistic preferem GPU não usada pelo desktop; depois faixas de utilização de 10 pontos percentuais, residência confirmada, taxa recente de geração quando todos os finalistas têm evidência, utilização exata, VRAM livre, runtime padrão e nome. Histórico no processo, até 128 entradas runtime/modelo/identidade com cinco amostras bem-sucedidas cada, mínimo de duas amostras válidas de 16 ou mais tokens gerados em 900 segundos; identidade Ollama inclui chave de validação. É heurística, não previsão de latência nem benchmark controlado. Ordenação diagnóstica precede admissão limitada por prioridade; obtenção da vaga selecionada permanece exclusiva, inclusive reutilizando sua reserva gerenciada ociosa. Outros gerenciadores ociosos podem ser removidos pelo monitor de fila existente. Se condições mudarem, validação normal do runtime, reserva integral no novo início, guard adaptativo atual e autorização final continuam obrigatórios; sem retry ou redirecionamento automático. Evento de seleção e campo `routing` da resposta bem-sucedida expõem metadados dos candidatos, exclusões e uso do desempenho, nunca texto de prompt/resposta. Sem aprendizado persistente após reinício, fallback nuvem, interrupção ativa ou mudanças de GUI/segurança. Validação física do roteamento pendente.

**Sequência de PRs aprovada pelo responsável (2026-12-03):**

| PR | Escopo | Status |
|---|---|---|
| #27 | Admissão por GPU física | Merge e validação de referência concluídos |
| #28 | Concorrência multimotor | Merge e validação de referência foreground concluídos |
| #29 | Residência de runtimes gerenciados | Merge e validação de reutilização, expiração e encerramento na referência |
| #30 | Roteamento inteligente | Implementação experimental; validação física pendente |
| #31 | Fluidez do desktop | Ensaio de referência revisado na #46 |
| #32 | Fundação da interface | Interface instalada aprovada na #42 |
| #33 | Dashboard de hardware | Implementado; interface instalada aprovada na #42 |
| #34 | Interface de chat: Nemotron Bolt local + API NVIDIA Nemotron Ultra | Inferência local e endpoint NVIDIA ao vivo validados; interface instalada aprovada na #42 |
| #35 | Gerenciador de escalonamento e runtimes | Merged |
| #36 | Catálogo gratuito de modelos locais e downloads confirmados | Merged; aceitação de download real acompanhada separadamente |
| #37 | Mensagens de memória e requisitos de plataforma | Merged |
| #38 | Configurações e diagnósticos somente leitura | Merged; aceitação visual confirmada pelo responsável |
| #39 | Instalação Linux reproduzível e aceitação da alfa | Merged |
| #40 | Estimativas GPU e CPU/RAM mediante consentimento | Merged; apresentação aprovada no navegador; validação física pendente |
| #41 | Abrir em Conversa com escolha explícita entre local e online | Merged |
| #42 | Preparação e evidências da candidata alfa Linux/Bazzite | Merged; interface instalada aprovada pelo responsável |
| #43 | Aceitação online e recuperação de download real | Merged; online/recuperação manual passaram; correção de início integrada na #44 |
| #44 | Recuperação offline na inicialização do Ollama | Merged; recuperação isolada e início de referência passaram |
| #45 | Pacote final da alfa | Integrada |
| #46 | [Fluidez e abertura manual após reinício](docs/ALPHA_REBOOT.md) | Verificadas no Bazzite, alfa publicada |
| #47 | Instalador Linux e atalho no menu | Testes isolados passaram, validação no desktop pendente |
| #48 | Assistente de primeira configuração | Boas-vindas opcionais e escolha ao enviar implementadas, teste visual pendente |

A fundação da GUI é antecipada em relação à sequência original da Fase 08; apresenta capacidades implementadas, preservando a segurança da API. Na estação Bazzite de referência, o Nemotron 3.5 Bolt E4B Q4 foi instalado no armazenamento Ollama AMD, autorizado e respondeu com sucesso via `POST /v1/inference`; o Ollama reportou uso de 100% da GPU com contexto de 8.192 tokens. A PR #34 também validou a integração da API NVIDIA. A PR #36 adiciona um catálogo gratuito curado, downloads explícitos e estimativas conservadoras de VRAM; a compatibilidade física das GPUs fica para uma fase posterior. React + TypeScript continua como migração posterior. Agentes, multimodal e acesso remoto permanecem futuros.

## 2.3 Fases de desenvolvimento

### Fase 00 — Base da estação de trabalho e validação inicial

**Status:** Validação inicial do hardware concluída; diagnóstico somente de leitura implementado; reprodutibilidade ampliada pendente.

**Objetivo:** Preparar e registrar a estação de trabalho de referência e confirmar que o ambiente inicial de hardware pode ser utilizado no desenvolvimento do projeto.

**Escopo e entregas:**
- Preparar o ambiente Linux de referência para desenvolvimento.
- Identificar CPU, memória, GPUs, drivers e runtimes de computação relevantes.
- Realizar verificações iniciais de cargas de trabalho AMD e NVIDIA na estação de referência.
- Registrar o ambiente testado e os limites dos resultados.
- Manter dispositivos e caminhos de execução específicos de fabricantes independentes, salvo quando uma execução compartilhada for implementada e validada separadamente.

**Critérios de conclusão:**
- O ambiente de desenvolvimento de referência está disponível.
- Os testes iniciais de hardware possuem resultados registrados.
- A documentação diferencia fatos testados de suposições e compatibilidades ainda não verificadas.

**Observações:** Esta fase registra a base inicial da estação de trabalho. Não declara compatibilidade universal nem substitui futuros diagnósticos automatizados e reproduzíveis.

### Fase 01 — Fundação do projeto e do repositório

**Status:** Fundação principal entregue; documentação e revisão contínuas.

**Objetivo:** Estabelecer o fluxo de desenvolvimento, a documentação do projeto e as convenções do repositório necessárias para uma implementação controlada.

**Escopo e entregas:**
- Manter o repositório GitHub e seu fluxo de contribuição.
- Manter `README.md`, `ARCHITECTURE.md`, `AGENTS.md` e este `ROADMAP.md`.
- Manter as instruções de desenvolvimento e a documentação central consistentes com as decisões aprovadas.
- Estabelecer trabalho por branches, commits objetivos, pull requests, revisão e merge controlado pelo responsável pelo projeto.
- Organizar o fluxo local de desenvolvimento, incluindo o Codex quando aplicável.
- Definir o escopo e os critérios de aceitação do MVP antes de ampliar a implementação.

**Critérios de conclusão:**
- Os documentos centrais do projeto estão presentes, coerentes entre si e revisados.
- Os colaboradores conseguem seguir o fluxo documentado de branches e pull requests.
- O escopo e os critérios de aceitação do MVP foram revisados e aprovados pelo responsável pelo projeto.

### Fase 02 — Fundação de armazenamento e containers

**Status:** Parcialmente concluída; armazenamento configurável, proteções, persistência e implantação de referência em containers implementados; recuperação/retenção ampliadas pendentes.

**Objetivo:** Estabelecer limites confiáveis de armazenamento e um ambiente isolado para serviços da aplicação e cargas de trabalho auxiliares.

**Escopo e entregas:**
- Preservar a separação entre ativos grandes de IA e dados persistentes da aplicação.
- Utilizar locais de armazenamento configuráveis, em vez de nomes fixos de dispositivos.
- Validar disponibilidade das montagens e permissões de escrita antes do uso pela aplicação.
- Estabelecer um fluxo de containers para serviços que se beneficiem de isolamento.
- Definir volumes persistentes e locais para configurações, logs e estado.
- Documentar expectativas de backup, restauração e retenção de dados antes de introduzir limpeza automatizada.

**Organização de referência do ambiente de desenvolvimento:**

| Local | Conteúdo pretendido |
|---|---|
| `/var/mnt/openhybridai/` | Modelos, containers, datasets, workflows, resultados, cache e dados temporários das tarefas |
| `/var/mnt/openhybridai-data/` | Configurações, bancos de dados, logs, estado da aplicação e volumes persistentes |

Esses caminhos descrevem o ambiente de referência atual. Não são obrigatórios para toda instalação. A aplicação não poderá depender de identificadores fixos como `/dev/sdb` ou `/dev/sdc`.

**Critérios de conclusão:**
- Os locais de armazenamento são configuráveis e sua disponibilidade pode ser verificada.
- O estado da aplicação está separado dos ativos de IA substituíveis e do cache.
- Os serviços necessários podem ser executados no ambiente isolado selecionado.
- O comportamento de persistência e os procedimentos básicos de recuperação estão documentados e testados.

### Fase 03 — Execução local de IA

**Status:** Execução pública Ollama validada; llama.cpp interno CUDA/Vulkan validado via socket Unix nativo; ciclo de vida supervisionado validado; catálogo gerenciado validado, integração sequencial explícita pela API validada nas duas GPUs de referência; cache CUDA persistente validado na RTX 2060 de referência; executor de benchmark validado na referência; admissão por PCI físico reforçada; concorrência multimotor explícita validada na referência (foreground); residência gerenciada validada na referência; roteamento inteligente experimental com validação física pendente; roteamento automático multimotor e compatibilidade ampliada com CPU/runtimes pendentes.

**Objetivo:** Estabelecer o primeiro caminho suportado de inferência local e uma forma consistente de identificar backends de execução utilizáveis.

**Escopo e entregas:**
- Implementar descoberta somente de leitura do sistema e do hardware adequada à aplicação.
- Introduzir um Capability Registry que diferencie capacidades identificadas, disponíveis e validadas.
- Avaliar runtimes de inferência local, incluindo Ollama e llama.cpp.
- Selecionar e integrar o primeiro runtime local por meio de um adaptador.
- Validar caminhos de execução por CPU, AMD e NVIDIA de forma independente, quando suportados.
- Registrar requisitos de modelos, runtimes, drivers e hardware para cada caminho validado.

**Critérios de conclusão:**
- Pelo menos um runtime de inferência local está integrado e foi testado de forma reproduzível.
- O relatório de capacidades não confunde identificação de dispositivo com execução bem-sucedida.
- Uma tarefa pode ser executada localmente por meio da interface documentada.
- Combinações de hardware e runtime não suportadas falham de forma clara, sem serem apresentadas como compatíveis.

### Fase 04 — Gerenciamento inteligente de recursos e proteção do desktop

**Status:** Em andamento — prioridades, telemetria, proteção adaptativa e admissão concorrente experimental entregues; ciclo de vida de modelos, despacho multimotor e validação do desktop pendentes.

**Objetivo:** Proteger o uso interativo da estação de trabalho enquanto as tarefas de IA são gerenciadas conforme os recursos disponíveis e suas prioridades.

**Escopo e entregas:**
- Definir prioridades e metadados de recursos das tarefas.
- Observar pressão sobre CPU, memória do sistema, GPU e memória dos dispositivos quando houver telemetria confiável.
- Priorizar a fluidez do desktop interativo e as tarefas solicitadas pelo usuário em primeiro plano.
- Reduzir a concorrência em segundo plano ou adiar novas tarefas quando houver pressão de recursos.
- Reduzir a intensidade das tarefas somente quando o runtime selecionado oferecer um controle seguro e validado.
- Pausar tarefas elegíveis em segundo plano quando houver suporte e necessidade.
- Reavaliar a disponibilidade de recursos e retomar tarefas elegíveis gradualmente.
- Explicar decisões de escalonamento e controles indisponíveis.

**Critérios de conclusão:**
- Tarefas em segundo plano podem ser enfileiradas ou adiadas quando os recursos estiverem limitados.
- O sistema não presume que todos os runtimes suportam limitação de intensidade, pausa ou retomada.
- Qualquer comportamento de pausa e retomada implementado foi validado para o runtime específico.
- O gerenciamento de recursos não encerra nem descarta silenciosamente o trabalho do usuário.
- O comportamento de proteção do desktop está testado e documentado.

### Fase 05 — Execução híbrida e políticas de nuvem

**Status:** A política local-first continua padrão; um endpoint de texto NVIDIA Nemotron com confirmação por envio está em implementação; provedores gerais e controles de orçamento para uso pago continuam planejados.

**Objetivo:** Adicionar execução opcional em nuvem sem enfraquecer a prioridade local, a autorização do usuário, a privacidade ou os controles de gastos.

**Escopo e entregas:**
- Definir categorias de tarefas e suas permissões de processamento remoto.
- Implementar verificações de políticas antes de qualquer solicitação à nuvem.
- Exigir autorização explícita para execução paga em nuvem.
- Tratar um orçamento de nuvem igual a `R$ 0` como proibição de execução paga.
- Impedir envio automático quando o custo esperado não puder ser determinado com confiabilidade.
- Manter integrações de provedores atrás de um Cloud Adapter.
- Avaliar LiteLLM e integrações diretas com provedores sem presumir que qualquer uma já esteja selecionada.
- Informar decisões de autorização, orçamento, provedor e roteamento.
- Garantir que falhas de execução local não autorizem silenciosamente o uso da nuvem.

**Critérios de conclusão:**
- Solicitações à nuvem são negadas, exceto quando todas as verificações aplicáveis de categoria, provedor, autorização, dados e orçamento forem aprovadas.
- O comportamento de orçamento zero foi testado.
- Categorias de tarefas desconhecidas não são enviadas automaticamente à nuvem.
- Incerteza sobre custos resulta em bloqueio, não em envio.
- Pelo menos uma integração com provedor foi validada antes de ser descrita como suportada; caso contrário, a nuvem permanece indisponível ou explicitamente experimental.

### Fase 06 — Agentes e automação de workflows

**Status:** Planejada.

**Objetivo:** Oferecer suporte a workflows de IA com várias etapas e automações controladas, preservando a supervisão do usuário.

**Escopo e entregas:**
- Definir os limites entre uma tarefa de IA, um agente e uma ação externa.
- Avaliar LangGraph para orquestração de agentes e workflows.
- Avaliar n8n para automação de workflows externos e integrações.
- Exigir permissão explícita para ações que afetem serviços externos, dados do usuário ou o sistema hospedeiro.
- Registrar status dos workflows, chamadas de ferramentas, falhas e decisões relevantes de execução.
- Oferecer comportamento de cancelamento e tratamento de falhas adequado a cada workflow.

**Critérios de conclusão:**
- Pelo menos um workflow aprovado pode ser executado e inspecionado de ponta a ponta.
- Ações externas respeitam os limites de autorização.
- Falhas e conclusões parciais são visíveis ao usuário.
- Nenhum agente recebe permissão irrestrita apenas por fazer parte de um workflow automatizado.

### Fase 07 — Capacidades multimodais

**Status:** Planejada.

**Objetivo:** Avaliar e integrar tarefas selecionadas de imagem, áudio e outras modalidades por meio do mesmo modelo de políticas e escalonamento.

**Escopo e entregas:**
- Avaliar ComfyUI para workflows de geração de imagens.
- Avaliar Whisper para reconhecimento de fala e transcrição.
- Avaliar opções de text-to-speech (TTS).
- Encaminhar tarefas multimodais pelo mesmo modelo de classificação, capacidades de backend, recursos e privacidade.
- Documentar requisitos de modelos e runtimes para cada integração validada.

**Critérios de conclusão:**
- Cada modalidade incluída possui pelo menos um workflow validado de forma reproduzível.
- Requisitos de recursos e armazenamento estão documentados.
- Tarefas multimodais respeitam políticas de execução local/nuvem e proteção do desktop.
- Integrações não validadas permanecem claramente identificadas como experimentais ou planejadas.

### Fase 08 — Interface centralizada para o usuário

**Status:** Planejada.

**Objetivo:** Oferecer uma interface coerente para observar e gerenciar as capacidades que realmente foram implementadas.

**Escopo e entregas:**
- Avaliar Open WebUI como possível integração de interface.
- Apresentar corretamente runtimes disponíveis e backends validados.
- Expor status das tarefas, estado das filas e informações relevantes de recursos.
- Tornar permissões de nuvem e controles de gastos compreensíveis e verificáveis.
- Apresentar erros e explicar por que uma tarefa foi selecionada, adiada, pausada ou rejeitada.
- Evitar apresentar integrações planejadas como controles disponíveis.

**Critérios de conclusão:**
- O usuário consegue inspecionar o estado implementado do sistema pela interface selecionada.
- As decisões sobre tarefas e políticas são compreensíveis.
- Ações da interface respeitam as mesmas regras de autorização dos serviços subjacentes.
- Funcionalidades indisponíveis não são apresentadas como operacionais.

### Fase 09 — Segurança e acesso remoto controlado

**Status:** Planejada.

**Objetivo:** Reforçar a proteção dos serviços locais, credenciais, dados do usuário e de qualquer acesso remoto explicitamente habilitado.

**Escopo e entregas:**
- Definir limites de autenticação e autorização.
- Proteger credenciais e segredos por meio de mecanismo apropriado.
- Aplicar privilégio mínimo aos serviços e integrações.
- Manter serviços locais privados por padrão.
- Avaliar acesso remoto baseado em VPN quando necessário.
- Documentar exposição de rede, controle de acesso e implicações dos fluxos de dados.
- Fornecer procedimentos seguros de configuração, atualização, backup e remoção.

**Critérios de conclusão:**
- Os serviços expõem somente as interfaces necessárias para seu uso pretendido.
- Autenticação e autorização foram testadas nos caminhos de acesso habilitados.
- Segredos não são armazenados no controle de versão ou em logs comuns.
- O acesso remoto permanece desabilitado, salvo quando configurado explicitamente pelo usuário.
- Limitações de segurança e requisitos operacionais estão documentados.

### Fase 10 — Integração, validação e primeira versão alpha

**Status:** Planejada.

**Objetivo:** Integrar os componentes aprovados do MVP, validar o comportamento de ponta a ponta e preparar a primeira versão alpha pública, `v0.1.0-alpha`.

**Escopo e entregas:**
- Verificar se os componentes implementados seguem o `ARCHITECTURE.md`.
- Executar testes de ponta a ponta para os workflows aprovados do MVP.
- Validar roteamento local-first e proteção do desktop.
- Validar autorização de nuvem e proteções de gastos caso a execução em nuvem faça parte da versão.
- Verificar persistência de configurações, logs e comportamento de recuperação.
- Documentar combinações suportadas e não suportadas de hardware e runtimes.
- Fornecer instruções de instalação, atualização, backup e remoção adequadas à versão alpha.
- Publicar limitações conhecidas e notas da versão.

**Critérios de conclusão:**
- O escopo da versão está explicitamente definido e todos os recursos incluídos possuem validação reproduzível.
- Nenhum problema crítico conhecido viola os requisitos de autorização, privacidade, proteção de dados ou proteção do desktop.
- Funcionalidades não suportadas estão desabilitadas ou claramente identificadas como experimentais.
- As instruções de instalação e remoção foram testadas no ambiente de referência declarado.
- As notas da versão descrevem corretamente limitações e compatibilidade.
- O responsável pelo projeto aprova a versão.

## 2.4 Objetivo do MVP

O MVP é o menor sistema coerente capaz de demonstrar o valor central do projeto sem exigir todas as extensões planejadas.

A proposta inicial do MVP é:

- Descoberta somente de leitura da estação Linux de referência.
- Um Capability Registry que diferencie backends identificados, disponíveis e validados.
- Pelo menos um runtime de inferência local validado.
- Metadados de tarefas e seleção básica de backend local-first.
- Proteção básica do desktop por meio de filas, adiamento e escalonamento conservador.
- Configuração e estado persistentes, com logs verificáveis.
- Status e diagnósticos claros para o usuário.
- Limites de política de nuvem explicitamente definidos. A execução paga em nuvem deve permanecer desabilitada, a menos que todos os controles de autorização e orçamento estejam implementados e validados.

Automação de agentes, integrações multimodais, acesso remoto ampliado, runtimes adicionais e compatibilidade de hardware mais ampla poderão ser entregues incrementalmente. Eles não são automaticamente obrigatórios para o primeiro MVP, a menos que o responsável pelo projeto os aprove como requisitos da versão.

O escopo exato do MVP e seus testes de aceitação deverão ser revisados e aprovados antes de avançar com sua implementação.

## 2.5 Critérios de aceitação da versão

A versão `v0.1.0-alpha` não deverá ser considerada pronta apenas porque os componentes foram instalados com sucesso. A versão candidata deverá demonstrar os workflows aprovados de ponta a ponta.

Áreas mínimas de aceitação:

- **Instalação e operação:** a configuração alpha documentada funciona no ambiente de referência declarado.
- **Descoberta de hardware:** os estados identificado, disponível e validado são informados corretamente.
- **Inferência local:** o runtime local selecionado conclui as tarefas de teste documentadas.
- **Escalonamento:** a seleção local-first e o comportamento básico de fila/adiamento funcionam conforme documentado.
- **Proteção do desktop:** o sistema respeita suas regras de prioridade e não declara controles de runtime sem suporte.
- **Proteções de nuvem:** se a execução em nuvem estiver exposta, autorização por categoria, consentimento explícito, bloqueio com orçamento zero e comportamento diante de incerteza de custos passam nos testes.
- **Persistência:** configurações e estado sobrevivem aos cenários documentados de reinicialização.
- **Diagnósticos:** falhas e decisões de roteamento podem ser inspecionadas sem expor segredos ou conteúdos privados.
- **Documentação:** configurações suportadas, limitações conhecidas e procedimentos de recuperação estão disponíveis.
- **Aprovação do responsável:** o responsável pelo projeto aprova a versão candidata.

## 2.6 Dependências e controle de mudanças

### Dependências entre fases

A sequência de dependências esperada é:

- A Fase 00 fornece a base da estação de trabalho de referência.
- A Fase 01 estabelece convenções do repositório e o escopo aprovado.
- A Fase 02 fornece a base de armazenamento e isolamento dos serviços.
- A Fase 03 depende da fundação de desenvolvimento e fornece backends de execução local.
- A Fase 04 depende das informações de tarefas e backends da Fase 03.
- A Fase 05 depende da classificação de tarefas e dos limites das políticas; não pode ignorar a Fase 03 nem a autorização do usuário.
- A Fase 06 depende de interfaces estáveis de tarefas, políticas e execução.
- A Fase 07 depende de interfaces validadas de runtimes e escalonamento.
- A Fase 08 depende das capacidades que apresenta; não pode sugerir funcionalidades que ainda não foram implementadas.
- A Fase 09 deve ser concluída no nível exigido por qualquer recurso de serviço ou acesso remoto exposto em uma versão.
- A Fase 10 integra somente o escopo de versão aprovado e validado.

Algumas atividades de documentação, pesquisa e provas de conceito isoladas poderão ocorrer em paralelo. Uma funcionalidade dependente não poderá ser apresentada como concluída antes que suas fundações necessárias sejam validadas.

### Controle de mudanças

- Alterações no escopo das fases, prioridades ou critérios de versão devem ser revisadas com o responsável pelo projeto.
- Novas tecnologias são candidatas até serem avaliadas e aprovadas.
- Uma prova de conceito bem-sucedida não transforma automaticamente uma integração em funcionalidade suportada.
- A conclusão de uma fase exige evidências adequadas aos seus critérios de saída.
- O roadmap deverá ser atualizado quando uma decisão arquitetural aprovada alterar materialmente a sequência de desenvolvimento.
- O trabalho deverá seguir o fluxo de branches, commits e pull requests do repositório.
- O responsável pelo projeto mantém o controle dos merges dos pull requests e da aprovação das versões.

## Alpha platform decision / Decisão de plataforma da alfa — 2026-12-11

The owner selected Linux/Bazzite for the first alpha and Windows for the following version. See [alpha acceptance](docs/ALPHA_ACCEPTANCE.md). The requested permission-based catalog must cover GPU and CPU/RAM in one list with clearly labeled performance estimates; PR #40 implements memory estimates and per-action consent; browser presentation was accepted; physical validation remains pending.

O responsável definiu Linux/Bazzite para a primeira alfa e Windows para a versão seguinte. Consulte a [aceitação da alfa](docs/ALPHA_ACCEPTANCE.md). A análise autorizada do catálogo deverá reunir GPU e CPU/RAM na mesma lista, com estimativas de desempenho explícitas; a PR #40 implementa estimativas de memória e consentimento por ação; a apresentação foi aprovada no navegador; validação física permanece pendente.

## Conversation-first onboarding / Entrada pela conversa — 2026-12-12

Before alpha, the next planned PR should open directly in Conversation, greet the user with “Como posso ajudar?” and offer a clear choice between using a local model and an online model. No prompt may be sent before the destination is selected. Online sending retains explicit per-message confirmation; unavailable local models or an unconfigured online connection must guide users to setup, never silently switch destinations. Implemented in PR #41; installed candidate UI accepted by the owner in PR #42.

Antes da alfa, a próxima PR deverá abrir diretamente em Conversa, receber a pessoa com “Como posso ajudar?” e oferecer uma escolha clara entre modelo local e online. Nenhuma mensagem será enviada antes da escolha do destino. O envio online mantém confirmação explícita por mensagem; ausência de modelo local ou conexão online não configurada deve orientar para a configuração, sem trocar o destino silenciosamente. Implementado na PR #41; interface da candidata instalada aprovada pelo responsável na PR #42.
