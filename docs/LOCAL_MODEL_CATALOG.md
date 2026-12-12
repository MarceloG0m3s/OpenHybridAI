# Local model catalog / Catálogo de modelos locais

## English

The GUI offers these no-cost Ollama Library entries:

| Model tag | Approx. download | Estimated minimum VRAM |
| --- | ---: | ---: |
| `qwen3:1.7b-q4_K_M` | 1.4 GB | 3 GiB |
| `qwen3:4b-instruct-2507-q4_K_M` | 2.5 GB | 5 GiB |
| `qwen3:8b-q4_K_M` | 5.2 GB | 8 GiB |
| `qwen3:14b-q4_K_M` | 9.3 GB | 12 GiB |
| `nemotron-3.5-bolt:e4b-q4_K_M` | about 7.9 GB | 10 GiB |

Download sizes are registry estimates. Minimum VRAM values are conservative OpenHybridAI heuristics, not vendor guarantees. They do not account for every context length, operating system load, or other GPU users. The UI still permits an explicit download when memory is below the estimate, but warns that CPU/RAM offload may be needed or inference may fail. Unknown VRAM is labeled unknown.

The user selects a configured Ollama runtime and confirms each download. Only exact curated aliases can be pulled; the application serializes downloads to one job at a time and shows progress. A completed pull is added to that runtime's existing `allowed_models` list using an atomic configuration update. A failed pull does not authorize the model. No model is downloaded automatically.

Catalog sources: [Qwen3 on Ollama Library](https://ollama.com/library/qwen3), [Nemotron 3.5 Bolt on Ollama Library](https://ollama.com/library/nemotron-3.5-bolt).

## Português (Brasil)

A interface oferece estas opções sem custo no catálogo Ollama:

| Tag do modelo | Download aprox. | VRAM mínima estimada |
| --- | ---: | ---: |
| `qwen3:1.7b-q4_K_M` | 1,4 GB | 3 GiB |
| `qwen3:4b-instruct-2507-q4_K_M` | 2,5 GB | 5 GiB |
| `qwen3:8b-q4_K_M` | 5,2 GB | 8 GiB |
| `qwen3:14b-q4_K_M` | 9,3 GB | 12 GiB |
| `nemotron-3.5-bolt:e4b-q4_K_M` | cerca de 7,9 GB | 10 GiB |

Os tamanhos são estimativas do catálogo. Os valores mínimos de VRAM são heurísticas conservadoras do OpenHybridAI, não garantias dos fabricantes. Eles não cobrem todos os tamanhos de contexto, carga do sistema operacional ou outros processos usando a GPU. A interface permite confirmar um download mesmo abaixo da estimativa, mas avisa que pode ser necessário usar CPU/RAM ou que a inferência pode falhar. Se não for possível ler a VRAM, a compatibilidade aparece como desconhecida.

O usuário escolhe um runtime Ollama configurado e confirma cada download. Só aliases exatos do catálogo curado podem ser baixados; a aplicação permite apenas um download por vez e mostra o progresso. Depois de concluído, o alias é acrescentado à lista `allowed_models` do runtime por uma atualização atômica da configuração. Um download com falha não autoriza o modelo. Nenhum modelo é baixado automaticamente.

Fontes do catálogo: [Qwen3 no Ollama Library](https://ollama.com/library/qwen3), [Nemotron 3.5 Bolt no Ollama Library](https://ollama.com/library/nemotron-3.5-bolt).

## Permission-based analysis / Análise autorizada

### English

`GET /v1/models/catalog` now returns curated metadata and runtime inventory without sampling CPU/GPU hardware. `POST /v1/models/analyze` accepts exactly `{"confirmed": true}` and performs one local discovery/resource snapshot. Host/Origin and JSON restrictions apply; missing, false or numeric confirmation is rejected. No hardware inventory is sent to third parties, and this route neither downloads nor runs a model. This is per-action consent, not OS access control or authentication for other local software.

The GUI asks each time **Analyze my setup** is selected, retains results only in page memory and timestamps them. **Clear analysis**, refresh or page reload discards estimates; an old in-flight response cannot restore cleared results. Clearing does not undo a read already started on the server. Download confirmation and chat submission remain separate actions. The existing Hardware view reads hardware when explicitly opened; configured Desktop Guard monitoring remains independent. Merely opening the model catalog no longer triggers the Hardware view's sampling.

Every configured Ollama runtime, including `default` or a CPU-oriented runtime name, appears under each curated model. Names do not attest GPU identity or execution mode. Each card shows both GPU and CPU/RAM memory estimates, total-capacity fit separately from current free-memory pressure, and qualitative performance expectations. Analysis does not force CPU/GPU execution, configure offload, validate a backend, or unlock inference. Existing model authorization and backend restrictions (including Bolt chat restrictions) still apply. No automatic benchmark or invented tokens/s is shown.

Sizing policy (uncalibrated heuristics, reference context 4096 tokens): CPU model RAM budget is the larger of the curated VRAM estimate and twice the download size; GPU staging RAM is the larger of 2 GiB and download size. Add at least 2 GiB of desktop RAM reserve and 512 MiB of GPU reserve, or the larger configured guard minima. CPU estimates require a known CPU and logical-core count. GPU estimates require one discovered device with a driver and one telemetry reading matching the runtime's explicit PCI mapping. Missing/stale mappings, duplicate identities and unavailable telemetry remain unknown; vendor-name fallback and summing VRAM across GPUs are forbidden. The estimated budget is not a guarantee for that context or workload. Already resident models may reduce free-memory readings; this analysis conservatively assumes a fresh allocation.

Runtime availability, memory fit and actual inference validation are different. GPU speed depends on supported drivers/backend, offload, memory bandwidth and workload; CPU generally has higher latency, but no comparative benchmark is implied. Disk space, full model/backend architecture compatibility and throughput still require separate validation. A model outside the estimate is shown with its limitation rather than silently hidden.

### Português

`GET /v1/models/catalog` retorna metadados curados e inventário dos runtimes sem consultar hardware CPU/GPU. `POST /v1/models/analyze` aceita somente `{"confirmed": true}` e realiza uma leitura local de inventário/recursos. Mantém restrições de Host/Origin e JSON; confirmação ausente, falsa ou numérica é recusada. Não envia inventário a terceiros, baixa ou executa modelos. É consentimento por ação, não controle de permissões do sistema operacional nem autenticação de outros programas locais.

A interface confirma cada clique em **Analisar meu setup**, mantém os resultados apenas na página e mostra o horário. **Limpar análise**, atualizar ou recarregar descarta as estimativas; uma resposta antiga em trânsito não restaura resultados limpos. Limpar não desfaz uma leitura já iniciada no servidor. Download e envio de mensagem continuam ações separadas. A tela Hardware consulta dados quando aberta explicitamente; o monitoramento Desktop Guard configurado permanece independente. Abrir apenas o catálogo não dispara mais a consulta da tela Hardware.

Todos os runtimes Ollama configurados, inclusive `default` ou nomes voltados a CPU, aparecem para cada modelo. Nome de runtime não comprova placa nem modo de execução. Cada cartão reúne estimativas GPU e CPU/RAM, distinguindo capacidade total de pressão momentânea e mostrando desempenho qualitativo. A análise não força execução CPU/GPU, configura offload, valida backend nem libera inferência. Autorizações de modelo e restrições existentes (incluindo as do chat Bolt) permanecem. Não há benchmark automático nem tokens/s inventados.

Dimensionamento: heurísticas não calibradas, com referência de contexto de 4096 tokens. RAM do modelo em CPU: maior valor entre estimativa de VRAM do catálogo e duas vezes o download. RAM de preparação para GPU: maior entre 2 GiB e tamanho do download. Acrescenta reserva de pelo menos 2 GiB de RAM e 512 MiB de VRAM, ou mínimos maiores configurados no guard. CPU exige identificação e núcleos conhecidos. GPU exige dispositivo único com driver e leitura de telemetria única compatíveis com o PCI explicitamente configurado. Mapeamentos ausentes/antigos, identidades duplicadas e telemetria indisponível ficam desconhecidos; não se presume placa pelo nome nem se soma VRAM. O orçamento não garante execução nesse contexto. Modelos já residentes podem reduzir memória livre; a estimativa assume nova alocação.

Disponibilidade, memória estimada e validação de inferência são estados distintos. Desempenho depende de driver/backend, offload, largura de banda e carga; CPU tende a maior latência, sem implicar comparação medida. Espaço em disco, suporte completo de arquitetura modelo/backend e velocidade exigem validação separada. Modelos fora da estimativa continuam visíveis com suas limitações.
