# Local GUI / Interface gráfica local

## English

### Start and navigate

In a configured development environment, start the local API as described in [MVP scope](MVP_SCOPE.md), then open <http://127.0.0.1:8765/> in a browser on the same machine. **Overview** reads local API health, **Local models** lists the runtime catalog, and **Hardware** shows discovered devices and current resource readings. Use **Refresh status** to fetch the latest snapshot. The `#overview`, `#models`, and `#hardware` links can be opened directly.

The GUI is served by the loopback-only API and uses same-origin GET requests to `/health`, `/v1/runtimes`, `/v1/system`, and `/v1/resources`. It does not send prompts, run inference, change runtime settings, contact cloud services, or load external assets.

### Read the status correctly

- **Available** for Ollama means its authorized model inventory was accessible. It does not confirm inference, GPU execution, or model quality.
- **Configured** for a managed runtime means its catalog entry and allowed aliases are configured. It does not mean the runtime is running or inference-ready.
- **Unknown** means required status or alias data was absent or malformed. **Unavailable** means the Ollama runtime reported unavailable.
- Aliases come from the API response; they are not hardcoded in the GUI.

### Read the hardware dashboard

The Hardware view separates discovered device identity from current telemetry. CPU and GPU usage, memory, temperatures, and power are shown only when the API returns valid readings. Missing readings stay **Unknown**; a partial or unavailable GPU telemetry source is labeled accordingly. A detected GPU is not proof of working or validated inference. Local executable paths and raw backend errors are not displayed.

This first GUI step is for identifying the existing local models and runtimes. The next validation step is to test local inference. After identification and local inference are confirmed, the next planned step is to design and integrate the NVIDIA Nemotron external API. React + TypeScript migration follows that integration. Those steps are not part of this GUI and are not available yet.

## Português (Brasil)

### Iniciar e navegar

Em um ambiente de desenvolvimento configurado, inicie a API local conforme o [escopo do MVP](MVP_SCOPE.md) e abra <http://127.0.0.1:8765/> em um navegador na mesma máquina. **Visão geral** consulta a saúde da API local, **Modelos locais** lista o catálogo de runtimes e **Hardware** mostra dispositivos detectados e leituras atuais de recursos. Use **Atualizar status** para buscar uma nova leitura. Os endereços `#overview`, `#models` e `#hardware` podem ser abertos diretamente.

A GUI é servida pela API restrita a loopback e usa somente solicitações GET da mesma origem para `/health`, `/v1/runtimes`, `/v1/system` e `/v1/resources`. Ela não envia prompts, executa inferências, altera configurações de runtimes, acessa serviços de nuvem nem carrega recursos externos.

### Interpretar o status

- **Disponível** para Ollama significa que o inventário de modelos autorizados pôde ser consultado. Não confirma inferência, execução na GPU nem qualidade do modelo.
- **Configurado** para um runtime gerenciado significa que a entrada de catálogo e os aliases permitidos estão configurados. Não significa que o runtime esteja ativo ou pronto para inferência.
- **Estado desconhecido** indica dados obrigatórios de status ou aliases ausentes ou malformados. **Indisponível** significa que o runtime Ollama informou estar indisponível.
- Os aliases vêm da resposta da API; não estão fixados na GUI.

### Interpretar o dashboard de hardware

A tela Hardware separa a identidade dos dispositivos detectados da telemetria atual. Uso de CPU/GPU, memória, temperaturas e potência só aparecem quando a API retorna leituras válidas. Leituras ausentes permanecem **Desconhecidas**; telemetria parcial ou indisponível da GPU é identificada como tal. Detectar uma GPU não comprova inferência funcional ou validada. Caminhos de executáveis locais e erros brutos do backend não são exibidos.

Esta primeira etapa da GUI serve para identificar os modelos e runtimes locais existentes. A próxima validação é testar a inferência local. Depois de confirmar a identificação e a inferência local, o próximo passo planejado é projetar e integrar a API externa NVIDIA Nemotron. A migração para React + TypeScript vem depois dessa integração. Essas etapas ainda não fazem parte desta GUI nem estão disponíveis.
