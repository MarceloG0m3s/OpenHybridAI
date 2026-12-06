# PR 33 — Hardware dashboard design

## Goal

Extend the existing local GUI with a read-only hardware dashboard that makes the workstation inventory and current resource telemetry understandable. Keep the existing HTML/CSS/JavaScript foundation; this PR adds no framework migration.

## Scope

- Add a **Hardware** view and direct hash navigation beside Overview and Local models.
- Read hardware inventory from same-origin `GET /v1/system` and fresh telemetry from `GET /v1/resources`.
- Show operating system, CPU model and logical cores, total RAM, detected GPUs (vendor, description, PCI address, driver), and available CPU/memory/GPU utilization, temperature, and power readings.
- Preserve unknown and partial telemetry as unknown/partial. Never convert missing readings to zero or imply that detected hardware has validated inference capability.
- Show the measurement source and per-GPU availability where returned; omit local executable paths and raw backend error strings.
- Add loading, empty, partial, unavailable, and refreshed-at states. Keep controls limited to navigation and refresh.
- Serve all requests and assets from the existing loopback origin. Preserve the current Host/Origin checks and CSP.

## Non-goals

- No inference, model selection, runtime start/stop, configuration writes, cloud calls, external assets, or Nemotron integration.
- Do not expose `system.tools` filesystem paths in the browser.
- No new API routes or runtime dependencies. Do not display capability validation or model status as part of hardware telemetry.

## Data and UI behavior

Fetch `/v1/system` and `/v1/resources` together on page load and refresh. Render values using text nodes/`textContent`; validate response shapes before rendering. If one endpoint fails, show the available section and a fixed error state for the failed section rather than hiding successful data or displaying a raw error body. When data is absent or malformed, show an explicit unknown state.

The Hardware view uses semantic labels and responsive cards. GPU cards are keyed by PCI address and show device identity separately from live telemetry. A detected GPU with no telemetry remains visible with telemetry marked unavailable; it is never represented as an active or validated inference backend.

## Validation

- Add API tests for existing read-only hardware/resource routes or focused API behavior if coverage is missing.
- Add GUI contract/normalization checks for same-origin GET-only requests, missing/null telemetry, partial readings, text-safe rendering, and fixed errors.
- Run the full Python test suite and package-wheel inspection.
- Review that no write/inference route, external request, local executable path, or raw backend error is added.
- Reference-workstation visual acceptance can be recorded separately; this PR does not claim hardware-specific readings were physically validated.

---

# PR 33 — Design do dashboard de hardware

## Objetivo

Ampliar a GUI local existente com um dashboard somente para leitura, que apresente o inventário da estação e a telemetria atual de forma compreensível. Manter a base atual em HTML/CSS/JavaScript; esta PR não migra a interface de framework.

## Escopo

- Adicionar a tela **Hardware** e navegação direta por hash ao lado de Visão geral e Modelos locais.
- Ler o inventário por `GET /v1/system` e a telemetria atual por `GET /v1/resources`, na mesma origem.
- Mostrar sistema operacional, modelo do processador e núcleos lógicos, RAM total, GPUs detectadas (fabricante, descrição, endereço PCI e driver) e leituras disponíveis de uso de CPU/memória/GPU, temperatura e potência.
- Preservar leituras desconhecidas ou parciais como desconhecidas/parciais. Nunca converter ausência em zero nem sugerir que hardware detectado tenha capacidade de inferência validada.
- Mostrar a fonte da medição e a disponibilidade por GPU quando informadas; omitir caminhos locais de executáveis e textos brutos de erro do backend.
- Incluir estados de carregamento, vazio, parcial, indisponível e horário da última atualização. Limitar os controles a navegação e atualização.
- Manter as solicitações e assets na origem loopback existente. Preservar as verificações atuais de Host/Origin e CSP.

## Fora do escopo

- Sem inferência, seleção de modelo, início/parada de runtime, gravação de configuração, chamadas de nuvem, assets externos ou integração Nemotron.
- Não expor caminhos de arquivos de `system.tools` no navegador.
- Sem novas rotas de API ou dependências de execução. Não apresentar validação de capacidades nem status de modelos como telemetria de hardware.

## Dados e comportamento da interface

Consultar `/v1/system` e `/v1/resources` juntos ao abrir a página e ao atualizar. Renderizar valores com nós de texto/`textContent` e validar o formato das respostas antes de exibir. Se uma rota falhar, manter visível a seção disponível e mostrar um estado fixo de erro na seção que falhou, sem ocultar dados válidos nem exibir o corpo bruto do erro. Dados ausentes ou malformados aparecem como desconhecidos.

A tela Hardware usa rótulos semânticos e cards responsivos. Os cards de GPU são identificados pelo endereço PCI e separam a identidade do dispositivo da telemetria atual. Uma GPU detectada sem telemetria continua visível, com a telemetria marcada como indisponível; ela nunca aparece como backend de inferência ativo ou validado.

## Validação

- Adicionar testes de API para as rotas somente de leitura de hardware/recursos, se a cobertura atual não for suficiente.
- Adicionar verificações de contrato/normalização da GUI para GET somente da mesma origem, telemetria ausente/nula, leituras parciais, renderização segura como texto e erros fixos.
- Executar a suíte Python completa e inspecionar o wheel empacotado.
- Revisar que não foram adicionadas rotas de escrita/inferência, solicitações externas, caminhos locais de executáveis nem erros brutos do backend.
- A aceitação visual na estação de referência pode ser registrada separadamente; esta PR não afirma que leituras específicas de hardware foram validadas fisicamente.
