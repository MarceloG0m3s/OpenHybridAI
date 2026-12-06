# Local GUI / Interface gráfica local

## English

### Start and navigate

In a configured development environment, start the local API as described in [MVP scope](MVP_SCOPE.md), then open <http://127.0.0.1:8765/> in a browser on the same machine. The **Overview** page reads the local API health; **Local models** lists the runtime catalog. Use **Refresh status** to fetch the latest snapshot. The `#overview` and `#models` links can be opened directly.

The GUI is served by the loopback-only API and uses same-origin GET requests to `/health` and `/v1/runtimes`. It does not send prompts, run inference, change runtime settings, contact cloud services, or load external assets.

### Read the status correctly

- **Available** for Ollama means its authorized model inventory was accessible. It does not confirm inference, GPU execution, or model quality.
- **Configured** for a managed runtime means its catalog entry and allowed aliases are configured. It does not mean the runtime is running or inference-ready.
- **Unknown** means required status or alias data was absent or malformed. **Unavailable** means the Ollama runtime reported unavailable.
- Aliases come from the API response; they are not hardcoded in the GUI.

This first GUI step is for identifying the existing local models and runtimes. The next validation step is to test local inference. After identification and local inference are confirmed, the next planned step is to design and integrate the NVIDIA Nemotron external API. React + TypeScript migration follows that integration. Those steps are not part of this GUI and are not available yet.

## Português (Brasil)

### Iniciar e navegar

Em um ambiente de desenvolvimento configurado, inicie a API local conforme o [escopo do MVP](MVP_SCOPE.md) e abra <http://127.0.0.1:8765/> em um navegador na mesma máquina. A página **Visão geral** consulta a saúde da API local; **Modelos locais** lista o catálogo de runtimes. Use **Atualizar status** para buscar uma nova leitura. Os endereços `#overview` e `#models` podem ser abertos diretamente.

A GUI é servida pela API restrita a loopback e usa somente solicitações GET da mesma origem para `/health` e `/v1/runtimes`. Ela não envia prompts, executa inferências, altera configurações de runtimes, acessa serviços de nuvem nem carrega recursos externos.

### Interpretar o status

- **Disponível** para Ollama significa que o inventário de modelos autorizados pôde ser consultado. Não confirma inferência, execução na GPU nem qualidade do modelo.
- **Configurado** para um runtime gerenciado significa que a entrada de catálogo e os aliases permitidos estão configurados. Não significa que o runtime esteja ativo ou pronto para inferência.
- **Estado desconhecido** indica dados obrigatórios de status ou aliases ausentes ou malformados. **Indisponível** significa que o runtime Ollama informou estar indisponível.
- Os aliases vêm da resposta da API; não estão fixados na GUI.

Esta primeira etapa da GUI serve para identificar os modelos e runtimes locais existentes. A próxima validação é testar a inferência local. Depois de confirmar a identificação e a inferência local, o próximo passo planejado é projetar e integrar a API externa NVIDIA Nemotron. A migração para React + TypeScript vem depois dessa integração. Essas etapas ainda não fazem parte desta GUI nem estão disponíveis.
