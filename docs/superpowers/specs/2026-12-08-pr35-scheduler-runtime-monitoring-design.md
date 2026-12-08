# PR #35 — Scheduler and runtime monitoring design

## English

### Intent

Give the operator a clear, read-only view of work waiting in the local API and the current status of configured runtimes. The goal is to make existing scheduling and runtime information visible in the GUI before adding any lifecycle controls.

### Current state

- `GET /v1/scheduler` already reports active and pending counts, limits, and wait time. Depending on configuration, it may also report active or resident runtime names and execution uncertainty.
- `GET /v1/runtimes` reports Ollama availability and authorized model aliases. When managed execution is enabled, its managed entries are configuration-only (`configured`), not proof that a process is active.
- The GUI currently has overview, models, chat, hardware, and API integration views. Its refresh action uses same-origin GET requests.

### Approved scope and goals

- Add a dedicated **Execution** view to the GUI, navigable by a stable `#execution` hash.
- Show active and waiting inference counts, configured queue limits, and wait time from `/v1/scheduler`.
- Show configured runtime availability from `/v1/runtimes`. Label managed entries as configured-only unless the scheduler explicitly reports an active or resident runtime.
- Display uncertainty and unavailable data distinctly; missing or malformed values must never appear as zero or as a healthy state.
- Refresh the view on initial page load and through the existing **Refresh status** action. Do not retain snapshots across page loads.
- Keep all requests read-only and same-origin.

### Non-goals

- No starting, stopping, restarting, loading, unloading, or evicting runtimes.
- No queue cancellation, reprioritization, or editing scheduler limits.
- No changes to scheduler algorithms, admission, routing, configuration, or the runtime lifecycle manager.
- No prompts, responses, reservation identifiers, or raw API payloads in the view or logs.

### Approaches

1. **Dedicated read-only Execution view — recommended.** Keeps the overview concise and groups queue/admission state with runtime status. This matches the selected monitoring-only scope.
2. **Expand Overview.** Less navigation, but mixes API health with changing queue and runtime detail.
3. **Expose runtime controls.** Deferred. It adds process-affecting operations and a larger safety/API design than this monitoring step needs.

The user selected monitoring without controls. The dedicated-view layout is my design choice because it separates operational status from the existing summary while reusing the current API.

### Screen sketch

```text
Execução

Fila local                 Runtimes
Ativa       0              AMD       Disponível
Em espera   0              NVIDIA    Disponível
Limite      1 ativa / 4 aguardando
Espera máx. 30 s

Última consulta: …
```

Values are illustrative. Active/resident runtime names and uncertainty warnings appear only when supplied by the API. If scheduler status is unavailable, the view reports that state rather than showing zero counts.

### Constraints and validation

- Preserve loopback-only API and existing Host/Origin checks; add no write route.
- Keep the view usable at narrow mobile widths and with keyboard/screen-reader navigation.
- Add coverage for valid, missing, malformed, and unavailable scheduler/runtime data, and for the absence of write requests.
- Verify the complete unit suite, JavaScript syntax, package contents, and desktop/mobile browser rendering with mocked API data.

## Português (Brasil)

### Intenção

Dar ao operador uma visão clara e somente de leitura do trabalho aguardando na API local e do estado atual dos runtimes configurados. O objetivo é mostrar na interface as informações de escalonamento e runtimes que já existem antes de adicionar controles de ciclo de vida.

### Estado atual

- `GET /v1/scheduler` já informa contagens ativas e em espera, limites e tempo de espera. Conforme a configuração, também pode informar nomes de runtimes ativos ou residentes e incerteza no estado de execução.
- `GET /v1/runtimes` informa disponibilidade do Ollama e aliases de modelos autorizados. Quando a execução gerenciada está habilitada, suas entradas indicam somente configuração (`configured`), não que um processo esteja ativo.
- A GUI atual tem telas de visão geral, modelos, conversa, hardware e integração de API. O botão de atualização usa solicitações GET da mesma origem.

### Escopo aprovado e objetivos

- Adicionar à GUI uma tela dedicada **Execução**, acessível pelo endereço estável `#execution`.
- Mostrar contagens de inferências ativas e em espera, limites da fila e tempo de espera de `/v1/scheduler`.
- Mostrar a disponibilidade dos runtimes configurados por `/v1/runtimes`. Identificar entradas gerenciadas como somente configuradas, exceto quando o scheduler informar explicitamente um runtime ativo ou residente.
- Diferenciar incerteza e dados indisponíveis; valores ausentes ou malformados nunca devem aparecer como zero ou estado saudável.
- Atualizar a tela ao carregar a página e pelo botão existente **Atualizar status**. Não persistir snapshots entre carregamentos.
- Manter todas as solicitações somente de leitura e na mesma origem.

### Fora do escopo

- Não iniciar, parar, reiniciar, carregar, descarregar ou remover runtimes.
- Não cancelar solicitações da fila, alterar prioridades ou editar limites do scheduler.
- Não mudar algoritmos do scheduler, admissão, roteamento, configuração nem o gerenciador de ciclo de vida dos runtimes.
- Não exibir prompts, respostas, identificadores de reservas ou payloads brutos da API na tela ou em logs.

### Abordagens

1. **Tela Execução somente de leitura — recomendada.** Mantém a visão geral concisa e agrupa fila/admissão com o estado dos runtimes. Corresponde ao escopo escolhido de acompanhamento sem controles.
2. **Expandir a Visão geral.** Reduz a navegação, mas mistura saúde da API com detalhes mutáveis da fila e dos runtimes.
3. **Expor controles de runtime.** Adiado. Isso acrescentaria operações sobre processos e um desenho de segurança/API maior do que esta etapa de acompanhamento exige.

O usuário escolheu acompanhamento sem controles. A tela dedicada é minha decisão de design porque separa o estado operacional do resumo atual e reutiliza a API existente.

### Esboço da tela

```text
Execução

Fila local                 Runtimes
Ativa       0              AMD       Disponível
Em espera   0              NVIDIA    Disponível
Limite      1 ativa / 4 aguardando
Espera máx. 30 s

Última consulta: …
```

Os valores são ilustrativos. Nomes de runtimes ativos/residentes e avisos de incerteza só aparecem quando forem fornecidos pela API. Se o estado do scheduler estiver indisponível, a tela informa isso em vez de mostrar contagens zero.

### Restrições e validação

- Preservar a API restrita a loopback e as verificações Host/Origin existentes; não adicionar rota de escrita.
- Manter a tela utilizável em celulares estreitos e com navegação por teclado/leitor de tela.
- Cobrir dados válidos, ausentes, malformados e indisponíveis do scheduler/runtimes, e confirmar ausência de solicitações de escrita.
- Conferir a suíte completa, sintaxe JavaScript, conteúdo do pacote e renderização no navegador em desktop/celular com dados de API simulados.
