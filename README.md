# OpenHybridAI

Open-source platform for local and hybrid AI workstations.

**A local-first, hardware-agnostic platform for local and hybrid AI workstations.**  
**Uma plataforma hardware-agnostic e local-first para estações de trabalho de IA local e híbrida.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Project status](https://img.shields.io/badge/status-early%20development-orange.svg)](#project-status--status-do-projeto)

OpenHybridAI is an open-source project focused on making AI workloads easier to run, manage, and monitor across local hardware and optional cloud services — while keeping users in control of their data, costs, hardware, and desktop experience.

O OpenHybridAI é um projeto de código aberto dedicado a facilitar a execução, o gerenciamento e o monitoramento de cargas de trabalho de IA em hardware local e serviços de nuvem opcionais — mantendo o usuário no controle dos dados, dos custos, do hardware e da experiência de uso do computador.

> **Project stage / Estágio do projeto:** early development. The repository is being established and the architecture is evolving. The principles and roadmap below describe the project direction; they must not be interpreted as a claim that every planned component is already implemented.
>
> **Estágio do projeto:** desenvolvimento inicial. O repositório está sendo estruturado e a arquitetura está em evolução. Os princípios e o roadmap abaixo descrevem a direção do projeto; não significam que todos os componentes planejados já estejam implementados.

---

## Contents / Sumário

- [English](#english)
  - [Overview](#overview)
  - [Core principles](#core-principles)
  - [Architecture direction](#architecture-direction)
  - [Storage direction](#storage-direction)
  - [Project status](#project-status--status-do-projeto)
  - [Initial hardware validation](#initial-hardware-validation)
  - [Roadmap](#roadmap)
  - [Getting started](#getting-started)
  - [Contributing](#contributing)
  - [License](#license)
- [Português](#português)
  - [Visão geral](#visão-geral)
  - [Princípios fundamentais](#princípios-fundamentais)
  - [Direção da arquitetura](#direção-da-arquitetura)
  - [Direção do armazenamento](#direção-do-armazenamento)
  - [Status do projeto](#project-status--status-do-projeto)
  - [Validação inicial de hardware](#validação-inicial-de-hardware)
  - [Roadmap](#roadmap-1)
  - [Como começar](#como-começar)
  - [Como contribuir](#como-contribuir)
  - [Licença](#licença)

---

# English

## Overview

AI workstations often combine different GPUs, drivers, runtimes, and applications. Managing these components can become complex — especially when local processing, optional cloud services, resource consumption, and desktop responsiveness all matter.

OpenHybridAI aims to provide a unified, transparent approach to this environment. The project is being designed around local execution first, with cloud services available only as an optional and user-controlled extension.

The long-term goal is to help users make better use of the hardware they already own, choose where workloads should run, and understand what is happening on their systems.

## Core principles

### 1. Local-first execution

Local hardware is the preferred execution path whenever it can handle the workload.

### 2. Cloud by explicit authorization

Cloud services are optional, not a requirement or automatic fallback. Paid cloud execution requires the user's explicit authorization.

### 3. Permission by workload category

The intended policy model allows users to authorize or deny cloud processing by workload category. Unknown or unclassified workloads must not be sent to cloud automatically.

### 4. User-controlled spending

Cloud spending must be governed by an explicit user-defined budget. A zero budget (`R$ 0`) prohibits paid cloud execution. If a request cannot be priced reliably, it must not be dispatched automatically.

### 5. Desktop-first resource protection

Interactive desktop use has priority over background AI workloads. The planned scheduler should be able to defer work, limit concurrency, reduce workload intensity when supported, and pause or gradually resume eligible background tasks.

### 6. Hardware independence

The project is intended to avoid vendor lock-in and support heterogeneous workstations. Compatibility must be validated for each hardware, driver, runtime, and operating-system combination. Different GPUs are treated as independent execution resources unless shared execution is separately implemented and validated.

## Architecture direction

The architecture separates system discovery, capability reporting, workload classification, policy decisions, scheduling, runtime adapters, storage, and observability.

| Area | Intended responsibility | Status |
|---|---|---|
| System discovery | Identify hardware, drivers, memory, and runtime availability | Implemented |
| Capability registry | Describe detected, available, and validated backends | Implemented |
| Hardware adapters | Isolate vendor-specific device and runtime interfaces | AMD/NVIDIA telemetry implemented |
| Local inference | Connect to local runtimes such as Ollama and llama.cpp | Ollama public path; experimental llama.cpp CUDA/Vulkan native Unix validated on reference workstation |
| Workload classification | Identify task category, requirements, and priority | Initial priority/category contract |
| Workload scheduling | Select, defer, queue, pause, and resume eligible tasks | Implemented; concurrency experimental |
| Hybrid/cloud policy | Apply category permissions and explicit spending limits | NVIDIA Nemotron text path implemented and live endpoint checked with per-request confirmation; other cloud execution disabled |
| Desktop protection | Prioritize interactive use and manage background workloads | Experimental, opt-in |
| Storage and persistence | Separate application state from large AI assets | Implemented |
| Observability | Report decisions, workload activity, and resource information | Implemented |

Ollama remains the default public runtime. The internal llama.cpp adapter and native Unix socket transport were validated on the reference RTX 2060 (CUDA) and RX 6800 (Vulkan); the managed catalog was validated in PR #23. Opt-in explicit sequential managed API inference was validated on both reference GPUs in [PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579); optional persistent CUDA compilation cache is experimental, with reference standalone results and integrated CUDA cold/warm validation completed on reference RTX 2060; legacy automatic routing stays Ollama-only and direct CLI generation is blocked while managed execution is enabled. LiteLLM remains a candidate. An experimental four-runtime benchmark and opt-in inference metrics are available; reference physical benchmark completed (see [MVP scope](docs/MVP_SCOPE.md)).

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full technical proposal.

The Nemotron chat integration is implemented in code: Bolt runs only through the explicitly configured local AMD Ollama runtime, while Nemotron 3 Ultra uses NVIDIA's hosted API after per-request confirmation. Local Bolt/Qwen routes were checked on the reference runtimes, and a live request to NVIDIA's fixed hosted endpoint succeeded using the locally stored key. See [Nemotron chat setup](docs/NEMOTRON_CHAT.md) for prerequisites and limits; manual acceptance in the regular browser on the Bazzite reference workstation remains pending.

## Storage direction

The reference Linux development environment separates large AI assets from persistent application data:

| Location | Intended contents |
|---|---|
| `/var/mnt/openhybridai/` | Models, containers, datasets, workflows, outputs, cache, and temporary workload data |
| `/var/mnt/openhybridai-data/` | Configurations, databases, logs, application state, and persistent volumes |

These are reference paths, not mandatory paths for every installation. The application is expected to support configurable storage locations and must not rely on fixed disk device names.

## Project status / Status do projeto

OpenHybridAI is in **early development**.

The opt-in [desktop responsiveness collector](docs/DESKTOP_VALIDATION.md) records browser-side frame and input-event scheduling proxies alongside local resource telemetry during a guarded background inference. It does not establish physical display latency; the reference Bazzite workstation run remains pending.

The repository contains a working local-first command-line and loopback HTTP foundation, persistent state, independent Ollama runtimes, resource telemetry, priority scheduling, opt-in adaptive Desktop Guard and experimental two-runtime admission. The read-only Resident Model Manager has been validated through natural expiration on both reference GPUs. Bounded retention and resident-aware routing have been validated experimentally. The supervised internal llama-server lifecycle manager was validated on both reference GPUs ([PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384)); the managed catalog alone never starts containers; explicit managed API execution requires a separate opt-in; see the [roadmap](ROADMAP.md) and [MVP scope](docs/MVP_SCOPE.md). It does not yet provide a stable application release, installer, or complete end-user setup procedure.

The project will distinguish clearly between implemented, experimentally validated, planned, and unsupported capabilities.

## Initial hardware validation

Initial development checks have been performed on a Linux workstation with a mixed AMD and NVIDIA GPU configuration.

| Component | Observed configuration | Recorded result |
|---|---|---|
| Operating system | Bazzite Linux | Reference test environment |
| AMD GPU | Radeon RX 6800, `amdgpu` / ROCm | Initial ROCm workload test reported as passed |
| NVIDIA GPU | GeForce RTX 2060, NVIDIA Open Kernel Module / CUDA | CUDA VectorAdd and N-Body tests reported as passed |
| Mixed-GPU operation | AMD and NVIDIA workloads active during the same test session | No noticeable desktop slowdown was reported by the user |

These results provide initial evidence that both vendor stacks can execute workloads in the same workstation environment. They apply only to the tested machine and software configuration.

They do not establish universal compatibility, shared VRAM, automatic model sharding, or production readiness. Further validation is required as supported hardware and runtimes are defined.

## Roadmap

The roadmap is incremental and subject to change.

- [x] Create the public GitHub repository and establish the MIT license.
- [x] Perform initial AMD and NVIDIA workload validation on one Linux workstation.
- [x] Establish initial agent development guidelines.
- [x] Complete the initial bilingual architecture proposal.
- [x] Define MVP scope and acceptance criteria.
- [x] Build reproducible, read-only system and hardware diagnostic tools.
- [ ] Create repeatable CUDA and ROCm validation procedures.
- [x] Evaluate and integrate the first local inference runtime.
- [ ] Define workload metadata and category classification.
- [ ] Implement local-first policy and cloud authorization controls.
- [x] Implement initial local workload scheduling.
- [x] Implement initial opt-in Desktop Guard and adaptive recovery.
- [x] Validate experimental dual-GPU admission and read-only model residency on the reference workstation.
- [ ] Validate bounded retention, resident-aware admission and desktop responsiveness under sustained workloads.
- [x] Implement persistent configuration, state, and observability.
- [ ] Evaluate optional cloud integrations after authorization and budget controls are validated.
- [ ] Expand the compatibility matrix across hardware and Linux environments.

A roadmap item is not an implemented feature until it has code, documentation, and reproducible validation.

## Getting started

A reproducible Linux installation preview is documented in [Installation](docs/INSTALLATION.md). It builds a wheel and runs the installed application without a source checkout on the import path. The alpha is not yet released; see [alpha acceptance](docs/ALPHA_ACCEPTANCE.md). Windows is planned for the following version.

To obtain the repository:

```bash
git clone https://github.com/MarceloG0m3s/OpenHybridAI.git
cd OpenHybridAI
```

For an already configured development environment, follow [MVP scope](docs/MVP_SCOPE.md) for storage paths, authorized model settings and local API startup. Run the unit suite with `PYTHONPATH=src python3 -m unittest discover -s tests -v`. The Nemotron cloud path requires an NVIDIA key and per-request confirmation; other cloud execution remains disabled. Parallel admission is opt-in. Review the project documentation and open issues before use.

For the loopback GUI and hardware dashboard, see the [GUI operator guide](docs/GUI.md). Dashboard data remains read-only; chat and NVIDIA key settings use separate explicit actions. The owner confirmed the diagnostics view on the Bazzite reference workstation; the installed alpha candidate still requires end-to-end acceptance.

## Contributing

Contributions, technical feedback, hardware reports, and documentation improvements are welcome.

When reporting a compatibility issue, include as much of the following information as possible:

- Operating system and version.
- Kernel version.
- CPU and GPU models.
- GPU driver versions.
- Runtime versions (for example, CUDA or ROCm).
- The exact command or workload tested.
- Relevant logs, with personal information, tokens, and credentials removed.

For code contributions, open a pull request with a clear description of the change, its scope, and the tests performed. Please do not submit secrets, access tokens, or unredacted private logs.

## License

OpenHybridAI is distributed under the [MIT License](LICENSE).

---

Reference benchmark completed ([PR #26](https://github.com/MarceloG0m3s/OpenHybridAI/pull/26#issuecomment-7300725987)): 12 warmups and 12 measured requests, verified identical GGUF weights, three matched prompts per runtime, unloaded models and warmed caches. Median API latency / generated tokens/s: Ollama CUDA 5.584 s / 91.49, Ollama ROCm 2.915 s / 116.31, llama.cpp CUDA 8.607 s / 91.51, llama.cpp Vulkan 6.619 s / 136.64. Both inventories empty and configuration preserved after cleanup. These are workstation-specific short-request results, not a universal ranking; no desktop frametime or energy measurement.

Physical GPU admission now checks canonical PCI identities rather than runtime names alone. Alternate runtime names on one PCI address cannot occupy two internal admission slots, even before memory reservation. Reservations require fresh target telemetry carrying the matching PCI identity; duplicate readings for the same canonical PCI address are treated as unknown, not overwritten. The scheduler exposes `active_gpu_pci_addresses` and each reservation's `gpu_pci_address`. Public Ollama mappings remain distinct; mixed-engine admission requires a separate opt-in. This is not a cross-process GPU lease or proof of actual backend placement.

PR #27 reference validation ([report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): two successful Ollama requests with overlapping reservations on distinct PCI identities, 91.516 s total, 89.43 NVIDIA / 114.28 AMD generated tokens/s. Matching reservation releases, empty Ollama inventories and unchanged original configuration/container inventory were confirmed. Preflight refused insufficient RAM before dispatch; closing unused desktop applications restored headroom. No simultaneous compute telemetry or desktop frametime measurement.

Experimental mixed-engine concurrency (PR #28) is off by default. Explicitly set `managed_execution.mixed_concurrency` to true along with `managed_execution.enabled` and `concurrency.enabled`. Require adaptive Desktop Guard, two distinct mapped Ollama GPUs, managed alternatives on those GPUs, and complete positive budgets for both catalogs. The API combines the Ollama runtime budgets and managed startup budgets for per-process physical PCI admission; at most two distinct GPUs and one managed container lane, with legacy auto routing still exclusive and Ollama-only. Managed startup reserves the full budget before construction and rechecks aggregate RAM, target VRAM, PCI identity and freshness at actual startup. Generation requires another fresh guard/dispatch commitment. Managed checks require complete Ollama inventories, with the same mapped GPU empty; a complete nonempty inventory on the other mapped GPU is permitted. New Ollama dispatch is refused during managed startup/cleanup transitions; an already authorized opposite-GPU request can continue. A ready managed container is the only allowed labeled container during opposite-GPU Ollama dispatch. With residency disabled, cleanup remains mandatory before managed success and before slot release. Cleanup uncertainty and post-commit Ollama failure latch shared admission, while owned managed cleanup still proceeds. No automatic retry, active cancellation, simultaneous managed containers, cross-process lease or proof of actual Ollama GPU placement; optional managed residency is described below. Verify the backend device mappings independently and exclude external workloads. The operator must explicitly configure experimental budgets; these are not hard allocations. Reference physical mixed-engine validation completed ([PR #28 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): both Ollama/llama.cpp cross-GPU combinations returned successful local responses with matching reservation releases, unchanged permanent configuration and verified cleanup. The foreground-priority retest observed 39 dual-reservation samples, seven with both GPUs above 20% utilization. The earlier managed HTTP 503 was investigated; shorter prompts ended naturally on both engines, but the original failure's root cause remains unconfirmed. Different prompt lengths and sampled telemetry do not establish a comparative speedup, sustained stability or desktop frametime protection.

Experimental managed residency (PR #29): set `managed_execution.resident_idle_seconds` to an integer from 1 to 30 only in explicit mixed-concurrency mode. Zero (default) preserves per-request destruction and existing API behavior. One owned llama.cpp manager may be retained after a successful response; the same explicit runtime and authorized alias may reuse it with fresh device, inventory and guard/dispatch checks. The idle timer uses monotonic time and is renewed after successful generation. Idle reservations continue to count the full declared RAM budget and exclude the same physical PCI and any second managed runtime; legacy automatic routing remains Ollama-only and exclusive. Opposite-GPU Ollama may still run, subject to guard, admission and lifecycle checks. The scheduler exposes `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` and `resident_reservations`; `reservations` includes both active and idle reservations, while active counts exclude idle reservations. A cleanup claim temporarily occupies the slot. The process-local monitor polls every second and attempts eviction on expiry, queued competing work, background guard pressure/unavailable telemetry or shared uncertainty. Eviction is not an exact deadline or continuous cutoff and never preempts active inference. If a request claims an already expired manager, it is refused and cleaned without retry. Graceful API shutdown joins handlers, stops the monitor and cleans owned idle containers; a crash can leave labeled orphans and there is no automatic adoption. Failed cleanup latches shared uncertainty; no automatic retry. During monitor/cleanup transitions new Ollama dispatch may be refused. The request-level `keep_alive_seconds` remains unsupported for managed runtimes; this separate configuration option is required. With opt-in metrics, `managed_reused` indicates reuse, startup time is zero on reuse and `managed_cleanup_ms` is null when cleanup is deferred beyond the response; actual retention may be shorter or absent. Only lifecycle metadata is journaled. No prompt cache feature, OS memory allocation guarantee or second managed lane. Reference physical residency validated ([PR #29 report](https://github.com/MarceloG0m3s/OpenHybridAI/pull/29#issuecomment-7427459529)): same owned container and reservation reused, CUDA 97.087 to 1.057 s and Vulkan 6.541 to 0.902 s, both natural expiry and verified graceful shutdown on Vulkan. Single pairs, different output lengths and cold CUDA startup/prefill; not universal speedups or controlled benchmarks.

Experimental intelligent routing (PR #30): send `auto_route: true` and `intelligent_route: true` on `POST /v1/inference`, with parallel admission and adaptive Desktop Guard enabled. Do not combine with `prefer_resident` or an explicit runtime. The default and legacy routes are unchanged. In explicit mixed mode, the configured managed alternatives participate only after a successful managed inference for their exact alias in the same API process, current device verification and compatible complete Ollama inventory. Ollama requires a currently available authorized model and historical backend validation. Request-level keep-alive excludes managed candidates. Ranking checks current PCI identity, guard and memory headroom first (full new budgets; an already owned idle managed reservation remains fully accounted). Among eligible candidates, background/opportunistic prefer non-desktop GPUs; then lower 10-percentage-point utilization bands, confirmed residence, recent measured decode throughput when every finalist has evidence, exact utilization, free VRAM, default runtime and name. History is process-local, at most 128 runtime/model/identity entries with five successful samples each, at least two valid samples of 16 or more generated tokens within 900 seconds; Ollama identity includes its validation key. This is a heuristic, not a latency prediction or controlled benchmark. Diagnostic ranking precedes bounded priority admission; selected-runtime acquisition remains exclusive, including when reclaiming its own idle managed reservation. Other idle managers can be evicted by the existing competing-queue monitor. If conditions change, the ordinary runtime-specific validation, full startup reservation (when new), fresh adaptive guard and final dispatch authorization still apply; no automatic retry or rerouting. A selected event and successful response `routing` expose candidate metadata, exclusions and whether throughput was used, never prompt/response text. No automatic learning persisted across restarts, cloud fallback, active preemption or changes to GUI/security boundaries. Physical routing validation pending.


# Português

## Visão geral

Estações de trabalho voltadas à inteligência artificial frequentemente combinam diferentes GPUs, drivers, runtimes e aplicativos. Gerenciar esses componentes pode se tornar complexo — especialmente quando processamento local, serviços opcionais em nuvem, consumo de recursos e fluidez do desktop são importantes.

O OpenHybridAI pretende oferecer uma abordagem unificada e transparente para esse ambiente. O projeto está sendo concebido com prioridade para execução local, permitindo serviços em nuvem apenas como uma extensão opcional e controlada pelo usuário.

O objetivo de longo prazo é ajudar as pessoas a aproveitar melhor o hardware que já possuem, escolher onde cada tarefa será executada e entender o que está acontecendo em seus sistemas.

## Princípios fundamentais

### 1. Execução local em primeiro lugar

O hardware local é o caminho preferencial sempre que tiver capacidade para executar a tarefa.

### 2. Nuvem mediante autorização explícita

Serviços em nuvem são opcionais, não uma exigência ou fallback automático. A execução paga em nuvem exige autorização explícita do usuário.

### 3. Permissões por categoria de tarefa

O modelo de políticas pretendido permitirá autorizar ou bloquear o processamento em nuvem por categoria de tarefa. Tarefas desconhecidas ou não classificadas não podem ser enviadas automaticamente à nuvem.

### 4. Gastos sob controle do usuário

Os gastos com serviços em nuvem deverão obedecer a um orçamento definido explicitamente pelo usuário. Um orçamento zerado (`R$ 0`) proíbe a execução paga em nuvem. Se uma solicitação não puder ser precificada com confiabilidade, ela não deverá ser enviada automaticamente.

### 5. Proteção dos recursos do desktop

A utilização interativa do computador tem prioridade sobre tarefas de IA em segundo plano. O escalonador planejado deverá conseguir adiar tarefas, limitar concorrência, reduzir a intensidade quando houver suporte e pausar ou retomar gradualmente tarefas elegíveis em segundo plano.

### 6. Independência de hardware

O projeto pretende evitar dependência de um único fabricante e atender estações de trabalho heterogêneas. A compatibilidade deverá ser validada para cada combinação de hardware, driver, runtime e sistema operacional. GPUs diferentes serão tratadas como recursos de execução independentes, salvo quando uma capacidade de execução compartilhada for implementada e validada separadamente.

## Direção da arquitetura

A arquitetura separa descoberta do sistema, registro de capacidades, classificação de tarefas, decisões de políticas, escalonamento, adaptadores de runtimes, armazenamento e observabilidade.

| Área | Responsabilidade pretendida | Status |
|---|---|---|
| Descoberta do sistema | Identificar hardware, drivers, memória e disponibilidade de runtimes | Implementado |
| Registro de capacidades | Descrever backends identificados, disponíveis e validados | Implementado |
| Adaptadores de hardware | Isolar interfaces específicas de dispositivos e runtimes | Telemetria AMD/NVIDIA implementada |
| Inferência local | Conectar a runtimes locais como Ollama e llama.cpp | Ollama público; llama.cpp CUDA/Vulkan experimental via Unix nativo validado na estação de referência |
| Classificação de tarefas | Identificar categoria, requisitos e prioridade | Contrato inicial de prioridade/categoria |
| Escalonamento de tarefas | Selecionar, adiar, enfileirar, pausar e retomar tarefas elegíveis | Implementado; concorrência experimental |
| Políticas híbridas/nuvem | Aplicar permissões por categoria e limites explícitos de gastos | Caminho NVIDIA Nemotron implementado e endpoint ao vivo conferido com confirmação por envio; demais execuções em nuvem desativadas |
| Proteção do desktop | Priorizar o uso interativo e gerenciar tarefas em segundo plano | Experimental, opcional |
| Armazenamento e persistência | Separar o estado da aplicação dos ativos grandes de IA | Implementado |
| Observabilidade | Apresentar decisões, atividade das tarefas e informações de recursos | Implementado |

Ollama continua sendo o runtime público padrão. O adaptador interno llama.cpp e o transporte nativo por socket Unix foram validados na RTX 2060 (CUDA) e RX 6800 (Vulkan) de referência; o catálogo gerenciado foi validado no PR #23. Inferência gerenciada explícita e sequencial pela API foi validada nas duas GPUs de referência no [PR #24](https://github.com/MarceloG0m3s/OpenHybridAI/pull/24#issuecomment-7296224579); cache persistente de compilação CUDA opcional é experimental, com resultados isolados de referência e validação integrada CUDA frio/aquecido concluída na RTX 2060 de referência; roteamento automático legado permanece somente Ollama e geração direta pela CLI é bloqueada enquanto execução gerenciada estiver habilitada. LiteLLM permanece candidato. Benchmark experimental de quatro runtimes e métricas opcionais de inferência disponíveis; benchmark físico de referência concluído (consulte [escopo do MVP](docs/MVP_SCOPE.md)).

Consulte [ARCHITECTURE.md](ARCHITECTURE.md) para conhecer a proposta técnica completa.

A integração da conversa Nemotron está implementada no código: o Bolt executa somente pelo runtime Ollama AMD configurado explicitamente, enquanto o Nemotron 3 Ultra usa a API hospedada da NVIDIA após confirmação por envio. As rotas locais Bolt/Qwen foram conferidas nos runtimes de referência, e uma solicitação ao endpoint hospedado fixo da NVIDIA foi concluída com a chave salva localmente. Consulte [configuração da conversa Nemotron](docs/NEMOTRON_CHAT.md) para pré-requisitos e limites; a aceitação manual no navegador habitual da estação Bazzite continua pendente.

## Direção do armazenamento

O ambiente de desenvolvimento Linux de referência separa os ativos grandes de IA dos dados persistentes da aplicação:

| Local | Conteúdo pretendido |
|---|---|
| `/var/mnt/openhybridai/` | Modelos, containers, datasets, workflows, resultados, cache e dados temporários das tarefas |
| `/var/mnt/openhybridai-data/` | Configurações, bancos de dados, logs, estado da aplicação e volumes persistentes |

Esses são caminhos de referência, não caminhos obrigatórios para toda instalação. A aplicação deverá permitir locais configuráveis e não poderá depender de nomes fixos de dispositivos de armazenamento.

## Status do projeto

O [coletor de responsividade do desktop](docs/DESKTOP_VALIDATION.md) é opcional e registra aproximações de agendamento de quadros/eventos no navegador junto à telemetria local durante uma inferência protegida em segundo plano. Ele não comprova latência física da tela; a execução na estação de referência com Bazzite permanece pendente.

O OpenHybridAI está em **estágio inicial de desenvolvimento**.

O repositório contém uma base local-first funcional por CLI e HTTP loopback, estado persistente, runtimes Ollama independentes, telemetria de recursos, filas por prioridade, Desktop Guard adaptativo opcional e admissão experimental de dois runtimes. O Resident Model Manager somente de leitura foi validado até a expiração natural nas duas GPUs de referência. A permanência limitada e o roteamento ciente de residência foram validados experimentalmente. O gerenciador interno supervisionado do llama-server foi validado nas duas GPUs de referência ([PR #22](https://github.com/MarceloG0m3s/OpenHybridAI/pull/22#issuecomment-7269031384)); o catálogo gerenciado sozinho não inicia contêineres; execução gerenciada explícita pela API exige opção separada; consulte o [roadmap](ROADMAP.md) e o [escopo do MVP](docs/MVP_SCOPE.md). Ainda não existe uma versão estável do aplicativo; o [guia de instalação](docs/INSTALLATION.md) oferece uma prévia para a candidata alfa.

O projeto distinguirá claramente funcionalidades implementadas, validadas experimentalmente, planejadas e não suportadas.

## Validação inicial de hardware

Foram realizados testes iniciais de desenvolvimento em uma estação Linux com uma configuração mista de GPUs AMD e NVIDIA.

| Componente | Configuração observada | Resultado registrado |
|---|---|---|
| Sistema operacional | Bazzite Linux | Ambiente de testes de referência |
| GPU AMD | Radeon RX 6800, `amdgpu` / ROCm | Teste inicial de carga ROCm reportado como aprovado |
| GPU NVIDIA | GeForce RTX 2060, NVIDIA Open Kernel Module / CUDA | Testes CUDA VectorAdd e N-Body reportados como aprovados |
| Operação com GPUs mistas | Cargas AMD e NVIDIA ativas durante a mesma sessão de testes | Usuário não percebeu lentidão no desktop |

Esses resultados fornecem evidência inicial de que as duas pilhas de fabricantes conseguem executar tarefas no mesmo ambiente de estação de trabalho. Eles se aplicam somente à máquina e à configuração de software testadas.

Não comprovam compatibilidade universal, VRAM compartilhada, divisão automática de modelos ou prontidão para produção. Novas validações serão necessárias conforme o hardware e os runtimes suportados forem definidos.

## Roadmap

O roadmap será desenvolvido de forma incremental e poderá ser alterado.

- [x] Criar o repositório público no GitHub e estabelecer a licença MIT.
- [x] Realizar validação inicial de cargas AMD e NVIDIA em uma estação Linux.
- [x] Estabelecer diretrizes iniciais para agentes de desenvolvimento.
- [x] Completar a proposta inicial de arquitetura bilíngue.
- [x] Definir o escopo e os critérios de aceitação do MVP.
- [x] Desenvolver ferramentas reproduzíveis de diagnóstico somente de leitura do sistema e hardware.
- [ ] Criar procedimentos repetíveis de validação CUDA e ROCm.
- [x] Avaliar e integrar o primeiro runtime de inferência local.
- [ ] Definir metadados e classificação de categorias de tarefas.
- [ ] Implementar políticas local-first e controles de autorização de nuvem.
- [x] Implementar o escalonamento local inicial de tarefas.
- [x] Implementar Desktop Guard inicial opcional e recuperação adaptativa.
- [x] Validar admissão experimental de duas GPUs e inventário residente somente de leitura na estação de referência.
- [ ] Validar permanência limitada, admissão ciente de residência e responsividade do desktop sob cargas prolongadas.
- [x] Implementar configuração persistente, estado e observabilidade.
- [ ] Avaliar integrações opcionais de nuvem após validar controles de autorização e orçamento.
- [ ] Ampliar a matriz de compatibilidade entre hardwares e ambientes Linux.

Um item do roadmap só deverá ser considerado uma funcionalidade implementada quando possuir código, documentação e validação reproduzível.

## Como começar

A prévia reproduzível de instalação Linux/Bazzite está no [guia de instalação](docs/INSTALLATION.md). Ela instala um wheel em ambiente isolado, sem depender do checkout no caminho de importação. A alfa ainda não foi publicada; consulte o [checklist de aceitação](docs/ALPHA_ACCEPTANCE.md). Windows fica para a versão seguinte.

Para obter o repositório:

```bash
git clone https://github.com/MarceloG0m3s/OpenHybridAI.git
cd OpenHybridAI
```

Para um ambiente de desenvolvimento já configurado, siga o [escopo do MVP](docs/MVP_SCOPE.md) para caminhos de armazenamento, modelos autorizados e inicialização da API local. Execute a suíte com `PYTHONPATH=src python3 -m unittest discover -s tests -v`. O caminho Nemotron em nuvem exige uma chave NVIDIA e confirmação por envio; as demais execuções em nuvem continuam desativadas. Admissão paralela opcional. Consulte a documentação e as issues abertas antes do uso.

Para usar a GUI loopback e o dashboard de hardware, consulte o [guia da interface](docs/GUI.md). Os dados do dashboard continuam somente para leitura; conversa e configurações da chave NVIDIA usam ações explícitas separadas. O responsável confirmou a tela de diagnósticos na estação Bazzite; a candidata alfa instalada ainda exige aceitação ponta a ponta.

## Como contribuir

Contribuições, sugestões técnicas, relatos de compatibilidade de hardware e melhorias na documentação são bem-vindos.

Ao relatar um problema de compatibilidade, inclua, sempre que possível:

- Sistema operacional e versão.
- Versão do kernel.
- Modelos de CPU e GPU.
- Versões dos drivers de GPU.
- Versões dos runtimes (por exemplo, CUDA ou ROCm).
- Comando ou carga de trabalho exata utilizada no teste.
- Logs relevantes, removendo informações pessoais, tokens e credenciais.

Para contribuições de código, abra um pull request com uma descrição clara da alteração, seu escopo e os testes realizados. Não envie segredos, tokens de acesso ou logs privados sem sanitização.

## Licença

O OpenHybridAI é distribuído sob a [Licença MIT](LICENSE).

---

**OpenHybridAI**  
Local-first. Hybrid by choice. User-controlled.  
Local-first. Híbrido por escolha. Controle do usuário.


Benchmark de referência concluído ([PR #26](https://github.com/MarceloG0m3s/OpenHybridAI/pull/26#issuecomment-7300725987)): 12 aquecimentos e 12 solicitações medidas, pesos GGUF idênticos verificados, três prompts comparáveis por runtime, modelos descarregados e caches aquecidos. Mediana de latência da API / tokens gerados por segundo: Ollama CUDA 5,584 s / 91,49, Ollama ROCm 2,915 s / 116,31, llama.cpp CUDA 8,607 s / 91,51, llama.cpp Vulkan 6,619 s / 136,64. Inventários vazios e configuração preservada após limpeza. Resultados de solicitações curtas nesta estação, não ranking universal; sem medição de frametime ou energia.

A admissão por GPU física verifica agora identidades PCI canônicas, não apenas nomes de runtimes. Nomes alternativos no mesmo PCI não podem ocupar dois slots internos, mesmo antes da reserva de memória. Reservas exigem telemetria atual do alvo com identidade PCI correspondente; leituras duplicadas do mesmo PCI canônico são consideradas desconhecidas, sem sobrescrita. O escalonador expõe `active_gpu_pci_addresses` e `gpu_pci_address` em cada reserva. Mapeamentos Ollama públicos continuam distintos; admissão multimotor exige opção separada. Não é lease de GPU entre processos ou prova de execução efetiva no dispositivo.

Validação de referência do PR #27 ([relatório](https://github.com/MarceloG0m3s/OpenHybridAI/pull/27#issuecomment-7394975890)): duas solicitações Ollama bem-sucedidas com reservas sobrepostas em PCIs distintos, 91,516 s no total, geração de 89,43 tokens/s NVIDIA e 114,28 AMD. Liberações correspondentes, inventários Ollama vazios e configuração/inventário original de contêineres preservados. A verificação prévia recusou RAM insuficiente antes do despacho; fechar aplicativos não utilizados recuperou a folga. Sem telemetria de computação simultânea ou medição de frametime.

A concorrência multimotor experimental (PR #28) fica desativada por padrão. Defina explicitamente `managed_execution.mixed_concurrency` como true juntamente com `managed_execution.enabled` e `concurrency.enabled`. Exige Desktop Guard adaptativo, duas GPUs Ollama distintas mapeadas, alternativas gerenciadas nessas GPUs e orçamentos positivos completos para os dois catálogos. A API combina orçamentos Ollama e de início gerenciado para admissão por PCI físico no processo; no máximo duas GPUs distintas e uma vaga de contêiner gerenciado, com roteamento automático legado ainda exclusivo e somente Ollama. O início gerenciado reserva o orçamento integral antes da construção e revalida RAM agregada, VRAM alvo, identidade PCI e atualidade no início efetivo. A geração exige novo guard atual e confirmação de despacho. As verificações gerenciadas exigem inventários Ollama completos, com a GPU mapeada correspondente vazia; inventário completo não vazio na outra GPU mapeada é permitido. Novos despachos Ollama são recusados durante transições de início/limpeza gerenciada; uma solicitação já autorizada na outra GPU pode continuar. Um contêiner gerenciado pronto é o único contêiner rotulado permitido durante despacho Ollama na outra GPU. Com residência desativada, a limpeza é obrigatória antes do sucesso gerenciado e da liberação da vaga. Incerteza de limpeza e falha Ollama após confirmação bloqueiam admissão compartilhada, mantendo a limpeza gerenciada própria. Sem retry automático, cancelamento ativo, contêineres gerenciados simultâneos, lease entre processos ou prova da GPU efetivamente utilizada pelo Ollama; residência gerenciada opcional descrita abaixo. Verifique os mapeamentos dos backends de forma independente e exclua cargas externas. O operador deve configurar explicitamente os orçamentos experimentais; não são alocações rígidas. Validação física multimotor de referência concluída ([relatório do PR #28](https://github.com/MarceloG0m3s/OpenHybridAI/pull/28#issuecomment-7399391258)): ambas as combinações Ollama/llama.cpp entre GPUs retornaram respostas locais bem-sucedidas, com liberações correspondentes, configuração permanente intacta e limpeza verificada. O reteste em prioridade foreground observou 39 amostras com duas reservas, sete com ambas as GPUs acima de 20% de utilização. O HTTP 503 gerenciado anterior foi investigado; prompts mais curtos terminaram naturalmente nos dois motores, mas a causa original permanece não confirmada. Comprimentos de prompts diferentes e telemetria amostral não estabelecem ganho comparativo, estabilidade prolongada ou proteção do frametime.

Residência gerenciada experimental (PR #29): defina `managed_execution.resident_idle_seconds` como inteiro de 1 a 30 apenas no modo multimotor explicitamente habilitado. Zero (padrão) preserva a destruição por solicitação e o comportamento existente da API. Um gerenciador llama.cpp próprio pode permanecer após resposta bem-sucedida; o mesmo runtime explícito e alias autorizado podem reutilizá-lo com novas verificações de dispositivo, inventário, guard e despacho. O prazo ocioso usa relógio monotônico e é renovado após geração bem-sucedida. Reservas ociosas continuam contabilizando todo o orçamento declarado de RAM e excluem o mesmo PCI físico e qualquer segundo runtime gerenciado; roteamento automático legado continua exclusivo e somente Ollama. Ollama na outra GPU pode executar, sujeito ao guard, à admissão e às verificações de ciclo de vida. O escalonador expõe `managed_resident_idle_seconds`, `resident_runtimes`, `resident_gpu_pci_addresses` e `resident_reservations`; `reservations` inclui reservas ativas e ociosas, enquanto as contagens ativas excluem as ociosas. A obtenção exclusiva para limpeza ocupa temporariamente a vaga. O monitor no processo verifica a cada segundo e tenta remover por expiração, tarefa concorrente na fila, pressão do guard em background/telemetria indisponível ou incerteza compartilhada. A remoção não é prazo exato nem corte contínuo e nunca interrompe inferência ativa. Se uma solicitação obtiver gerenciador já expirado, é recusada e limpa sem retry. Encerramento normal da API aguarda handlers, para o monitor e limpa contêineres ociosos próprios; crash pode deixar órfãos rotulados sem adoção automática. Falha de limpeza ativa bloqueio compartilhado por incerteza; sem retry automático. Durante transições de monitor/limpeza novos despachos Ollama podem ser recusados. `keep_alive_seconds` por solicitação continua não suportado para runtimes gerenciados; exige-se esta opção separada de configuração. Com métricas opcionais, `managed_reused` indica reutilização, tempo de início é zero na reutilização e `managed_cleanup_ms` é null quando a limpeza é adiada para depois da resposta; permanência real pode ser menor ou inexistente. Somente metadados do ciclo de vida são registrados. Sem recurso de cache de prompt, garantia de alocação de memória pelo SO ou segunda vaga gerenciada. Residência física validada na referência ([relatório PR #29](https://github.com/MarceloG0m3s/OpenHybridAI/pull/29#issuecomment-7427459529)): mesmo contêiner próprio e reserva reutilizados, CUDA 97,087 para 1,057 s e Vulkan 6,541 para 0,902 s, expiração natural em ambos e encerramento normal verificado no Vulkan. Pares únicos, tamanhos de saída diferentes e início/prefill CUDA frio; não são ganhos universais nem benchmarks controlados.

Roteamento inteligente experimental (PR #30): envie `auto_route: true` e `intelligent_route: true` em `POST /v1/inference`, com admissão paralela e Desktop Guard adaptativo habilitados. Não combine com `prefer_resident` ou runtime explícito. Padrão e roteamento legado permanecem inalterados. No modo multimotor explícito, alternativas gerenciadas configuradas só participam após uma inferência gerenciada bem-sucedida para seu alias exato no mesmo processo da API, verificação atual do dispositivo e inventário Ollama completo compatível. Ollama exige modelo autorizado disponível e validação histórica do backend. Keep-alive por solicitação exclui candidatos gerenciados. A ordenação verifica primeiro PCI, guard e margem de memória (orçamentos integrais para novos inícios; reserva gerenciada ociosa própria permanece integralmente contabilizada). Entre elegíveis, background/opportunistic preferem GPU não usada pelo desktop; depois faixas de utilização de 10 pontos percentuais, residência confirmada, taxa recente de geração quando todos os finalistas têm evidência, utilização exata, VRAM livre, runtime padrão e nome. Histórico no processo, até 128 entradas runtime/modelo/identidade com cinco amostras bem-sucedidas cada, mínimo de duas amostras válidas de 16 ou mais tokens gerados em 900 segundos; identidade Ollama inclui chave de validação. É heurística, não previsão de latência nem benchmark controlado. Ordenação diagnóstica precede admissão limitada por prioridade; obtenção da vaga selecionada permanece exclusiva, inclusive reutilizando sua reserva gerenciada ociosa. Outros gerenciadores ociosos podem ser removidos pelo monitor de fila existente. Se condições mudarem, validação normal do runtime, reserva integral no novo início, guard adaptativo atual e autorização final continuam obrigatórios; sem retry ou redirecionamento automático. Evento de seleção e campo `routing` da resposta bem-sucedida expõem metadados dos candidatos, exclusões e uso do desempenho, nunca texto de prompt/resposta. Sem aprendizado persistente após reinício, fallback nuvem, interrupção ativa ou mudanças de GUI/segurança. Validação física do roteamento pendente.

## Instalação e aceitação da alfa

Consulte o [guia de instalação Linux/Bazzite](docs/INSTALLATION.md) para construir e instalar o pacote em ambiente isolado. A alfa ainda não foi publicada; as pendências estão no [checklist de aceitação](docs/ALPHA_ACCEPTANCE.md). Windows fica para a versão seguinte. O guia não instala automaticamente drivers, runtimes ou modelos.
