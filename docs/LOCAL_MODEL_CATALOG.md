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
