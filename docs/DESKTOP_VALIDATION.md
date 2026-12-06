# Desktop responsiveness validation / Validação da responsividade do desktop

## English

The opt-in collector compares a visible browser probe across baseline, guarded background inference, and recovery phases. It samples the existing local OpenHybridAI resource, scheduler, and Desktop Guard APIs. It binds its temporary page server and API client to IPv4 loopback only and writes one new JSON report locally. Existing report paths are never overwritten.

### Before a run

- Use the reference Bazzite workstation locally with a graphical browser session.
- Start OpenHybridAI's API on its loopback address (default port `8765`). Configure the selected local runtime and model alias, enable Desktop Guard and adaptive recovery, and wait until its background recovery samples are healthy.
- Stop other API/backend clients, games, and GPU-heavy workloads. The command requires an explicit confirmation because it sends repeated inference requests; select a short prompt model appropriate for your workstation.
- Keep the display and browser visible for the full run. Connect AC power and avoid changing display, driver, or runtime settings during collection.

### Run

From the repository root, choose one configured runtime and its authorized local model alias, and a new report path in an existing directory:

```sh
PYTHONPATH=src python3 -m openhybridai.desktop_validation \
  --runtime nvidia --model qwen2.5:7b \
  --output ./desktop-validation.json \
  --confirm-exclusive --confirm-inference
```

The defaults are 60 seconds baseline, 180 seconds of background inference, 60 seconds recovery, and resource sampling every 2 seconds. Durations can be set from 10 to 300 seconds and the sample interval from 2 to 10 seconds. The selected runtime is explicit; there is no automatic routing or cloud fallback. The prompt is fixed and held only in memory. The report discards response text.

The command opens a temporary local page in the browser. Keep it visible and press Space or click occasionally. Key values are not recorded. If the page is hidden or loses its collector connection, or if telemetry becomes stale/pressured or the scheduler becomes uncertain, collection stops before sending further inference. Cancelling with Ctrl+C stops future requests. An inference already accepted by the API is allowed to finish; the command waits and reports its actual duration.

### Read the report

The JSON contains per-phase frame interval and event-to-next-frame sample counts and p50/p95/p99 values, long-gap counts relative to that run's baseline median, sampled CPU/RAM/GPU summaries, Desktop Guard reason counts, rejected browser batch count, and inference request timing/allowlisted backend metrics. At least 10 valid frame interval samples are required in every phase for the status to be `complete`; any rejected browser sample batch makes the run incomplete. These are data quality checks, not performance thresholds. Unknown measurements remain null. Extrema are sampled observations, not guaranteed hardware peaks. A run can be `incomplete` with a sanitized `stop_reason`; inspect the reason and available samples rather than treating that as a performance score.

Browser timings reflect page-side animation scheduling and the browser's own response to trusted input events. They do not measure physical key-to-photon latency, display scanout, application-wide responsiveness, or prove that the desktop was unaffected. A successful result applies only to the recorded machine, software, display, runtime, model, and conditions. There is no universal pass/fail threshold. Review the report alongside subjective desktop behavior and manually note the Bazzite/kernel/desktop/display/driver versions and workload conditions with the report before documenting a physical result. PR 31 physical validation remains pending until that owner-run review is complete.

The collector does not modify host configuration, drivers, display settings, or runtime settings. It does not write prompts, generated text, credentials, or uploaded data into the report. The operator's exclusivity confirmation is an attestation; the collector cannot detect unrelated processes.

## Português

O coletor opcional compara uma página de navegador visível nas fases de linha de base, inferência protegida em segundo plano e recuperação. Ele consulta as APIs locais existentes de recursos, agendador e Desktop Guard. O servidor temporário da página e o cliente da API usam somente loopback IPv4, e o programa grava um novo relatório JSON local. Um arquivo existente nunca é sobrescrito.

### Antes da execução

- Use a estação de referência com Bazzite, localmente, em uma sessão gráfica com navegador.
- Inicie a API do OpenHybridAI no endereço loopback (porta padrão `8765`). Configure o runtime local e o alias de modelo autorizados, habilite Desktop Guard e recuperação adaptativa, e aguarde amostras saudáveis de recuperação para background.
- Encerre outros clientes de API/backend, jogos e cargas intensivas de GPU. O comando exige confirmação explícita porque envia solicitações repetidas de inferência; escolha um modelo de prompt curto adequado à estação.
- Mantenha a tela e o navegador visíveis durante toda a execução. Conecte a alimentação e evite mudar configurações de tela, driver ou runtime durante a coleta.

### Executar

Na raiz do repositório, escolha um runtime configurado, seu alias local autorizado e um caminho novo em uma pasta existente:

```sh
PYTHONPATH=src python3 -m openhybridai.desktop_validation \
  --runtime nvidia --model qwen2.5:7b \
  --output ./desktop-validation.json \
  --confirm-exclusive --confirm-inference
```

Os padrões são 60 segundos de linha de base, 180 segundos de inferência em segundo plano, 60 segundos de recuperação e coleta de recursos a cada 2 segundos. As durações podem variar de 10 a 300 segundos e o intervalo de coleta de 2 a 10 segundos. O runtime é explícito; não há roteamento automático nem fallback para nuvem. O prompt é fixo e permanece apenas em memória. O texto da resposta é descartado.

O comando abre uma página local temporária no navegador. Mantenha-a visível e pressione Espaço ou clique ocasionalmente. Os valores das teclas não são registrados. Se a página ficar oculta ou perder a conexão com o coletor, se a telemetria ficar desatualizada/sob pressão ou se o estado do agendador ficar incerto, a coleta para antes de enviar novas inferências. Ctrl+C impede novas solicitações. Uma inferência já aceita pela API termina; o comando aguarda e informa sua duração real.

### Interpretar o relatório

O JSON contém contagens e valores p50/p95/p99 por fase para intervalos entre quadros e evento até o próximo quadro, contagens de intervalos longos comparadas à mediana da linha de base da própria execução, resumos amostrados de CPU/RAM/GPU, contagens de motivos do Desktop Guard, contagem de lotes rejeitados pelo navegador e tempos/métricas de backend permitidas das solicitações. São necessárias pelo menos 10 amostras válidas de intervalo entre quadros em cada fase para o status ser `complete`; qualquer lote de amostras rejeitado pelo navegador torna a execução incompleta. Essas verificações garantem qualidade/quantidade de dados, não definem um limite de desempenho. Medições desconhecidas permanecem nulas. Extremos são observações amostradas, não picos garantidos do hardware. Uma execução pode ficar `incomplete` com um `stop_reason` sanitizado; examine o motivo e as amostras disponíveis em vez de tratá-la como nota de desempenho.

Os tempos do navegador refletem o agendamento da animação na página e a resposta do próprio navegador a eventos confiáveis de entrada. Eles não medem latência física entre tecla e fóton, varredura da tela, responsividade de todos os aplicativos nem comprovam que o desktop não foi afetado. Um resultado bem-sucedido vale somente para a máquina, software, tela, runtime, modelo e condições registrados. Não existe limite universal de aprovação. Revise o relatório junto à percepção subjetiva do desktop e anote manualmente as versões de Bazzite/kernel/ambiente gráfico/tela/driver e as condições da carga junto ao relatório antes de documentar um resultado físico. A validação física da PR 31 continua pendente até essa revisão feita pelo responsável na estação.

O coletor não altera configuração do host, drivers, tela ou runtimes. Não grava prompts, texto gerado, credenciais ou dados enviados no relatório. A confirmação de exclusividade do operador é uma declaração; o coletor não consegue detectar processos não relacionados.
