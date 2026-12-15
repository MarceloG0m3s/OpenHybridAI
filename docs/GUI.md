# Local GUI / Interface gráfica local

## English

### Start and navigate

In a configured development environment, start the local API as described in [MVP scope](MVP_SCOPE.md), then open <http://127.0.0.1:8765/> in a browser on the same machine. **Overview** reads local API health, **Local models** lists the runtime catalog, **Conversation** offers local inference and the explicitly confirmed NVIDIA hosted route, **Execution** shows queue and runtime status, **API integration** stores the NVIDIA key on the local server, and **Hardware** shows discovered devices and current resource readings. Use **Refresh status** to fetch the latest snapshot. The `#overview`, `#models`, `#chat`, `#execution`, `#integrations`, and `#hardware` links can be opened directly.

The GUI is served by the loopback-only API and uses same-origin requests. Overview, execution, and hardware use read-only GET routes. Chat submits each prompt independently to the selected local runtime or, after a separate confirmation for every message, to NVIDIA's hosted Nemotron 3 Ultra endpoint. The API integration page sends the NVIDIA key only to the local server; the browser receives only configured/not-configured status. No conversation history is persisted, and no local fallback occurs after a hosted request fails.

### Read the status correctly

- **Available** for Ollama means its authorized model inventory was accessible. It does not confirm inference, GPU execution, or model quality.
- **Configured** for a managed runtime means its catalog entry and allowed aliases are configured. It does not mean the runtime is running or inference-ready.
- **Unknown** means required status or alias data was absent or malformed. **Unavailable** means the Ollama runtime reported unavailable.
- **Execution** reads active and queued work, configured limits, wait time, execution uncertainty, and runtime availability from `/v1/scheduler` and `/v1/runtimes`. These are independent read-only requests; if one fails, its values stay unknown while the other section can still update. Runtime availability/configuration is not proof of a running process or validated inference. Active/resident process labels appear only when the scheduler names them.
- Aliases come from the API response; they are not hardcoded in the GUI.

### Read the hardware dashboard

The Hardware view separates discovered device identity from current telemetry. CPU and GPU usage, memory, temperatures, and power are shown only when the API returns valid readings. Missing readings stay **Unknown**; a partial or unavailable GPU telemetry source is labeled accordingly. A detected GPU is not proof of working or validated inference. Local executable paths and raw backend errors are not displayed.

The chat supports explicit local runtime selection and automatic selection from a browser-stored local priority list. The priority list never includes hosted inference. See [Nemotron chat setup](NEMOTRON_CHAT.md) for model behavior, key handling, and validation limits. The page is still a small HTML, CSS, and JavaScript interface; the planned React migration is a separate future task.

## Português (Brasil)

### Iniciar e navegar

Em um ambiente de desenvolvimento configurado, inicie a API local conforme o [escopo do MVP](MVP_SCOPE.md) e abra <http://127.0.0.1:8765/> em um navegador na mesma máquina. **Visão geral** consulta a saúde da API local, **Modelos locais** lista o catálogo de runtimes, **Conversa** oferece inferência local e a rota hospedada NVIDIA com confirmação explícita, **Execução** mostra a fila e o estado dos runtimes, **Integração API** salva a chave NVIDIA no servidor local, e **Hardware** mostra dispositivos detectados e leituras atuais de recursos. Use **Atualizar status** para buscar uma nova leitura. Os endereços `#overview`, `#models`, `#chat`, `#execution`, `#integrations` e `#hardware` podem ser abertos diretamente.

A GUI é servida pela API restrita a loopback e usa solicitações da mesma origem. Visão geral, execução e hardware consultam rotas GET somente de leitura. A conversa envia cada prompt de forma independente ao runtime local selecionado ou, após confirmação separada para cada mensagem, ao endpoint hospedado Nemotron 3 Ultra da NVIDIA. A página de integração envia a chave NVIDIA apenas ao servidor local; o navegador recebe somente o status configurada/não configurada. O histórico da conversa não é persistido e não há fallback local quando uma solicitação hospedada falha.

### Interpretar o status

- **Disponível** para Ollama significa que o inventário de modelos autorizados pôde ser consultado. Não confirma inferência, execução na GPU nem qualidade do modelo.
- **Configurado** para um runtime gerenciado significa que a entrada de catálogo e os aliases permitidos estão configurados. Não significa que o runtime esteja ativo ou pronto para inferência.
- **Estado desconhecido** indica dados obrigatórios de status ou aliases ausentes ou malformados. **Indisponível** significa que o runtime Ollama informou estar indisponível.
- **Execução** consulta trabalho ativo e em fila, limites configurados, tempo de espera, incerteza do estado e disponibilidade dos runtimes por `/v1/scheduler` e `/v1/runtimes`. São duas consultas independentes, somente de leitura; se uma falhar, os valores correspondentes permanecem desconhecidos e a outra seção ainda pode ser atualizada. Disponibilidade/configuração do runtime não comprova processo ativo nem inferência validada. Rótulos de processo ativo/residente só aparecem quando o scheduler os informa.
- Os aliases vêm da resposta da API; não estão fixados na GUI.

### Interpretar o dashboard de hardware

A tela Hardware separa a identidade dos dispositivos detectados da telemetria atual. Uso de CPU/GPU, memória, temperaturas e potência só aparecem quando a API retorna leituras válidas. Leituras ausentes permanecem **Desconhecidas**; telemetria parcial ou indisponível da GPU é identificada como tal. Detectar uma GPU não comprova inferência funcional ou validada. Caminhos de executáveis locais e erros brutos do backend não são exibidos.

A conversa oferece seleção explícita de runtime local e seleção automática por uma lista de prioridade local salva neste navegador. A lista de prioridade nunca inclui inferência hospedada. Consulte [configuração da conversa Nemotron](NEMOTRON_CHAT.md) para entender o comportamento dos modelos, o armazenamento da chave e os limites de validação. A interface ainda usa HTML, CSS e JavaScript; a migração planejada para React é uma tarefa futura separada.

## Settings and diagnostics / Configurações e diagnósticos

### English

Open `#diagnostics` for a read-only view of API health, configured storage readiness/writability, default runtime and runtime availability, and adaptive Desktop Guard monitoring. Each section refreshes independently with a 10-second request timeout and its own consultation time. Refresh clears previous readings; failures are shown as unavailable. Storage readiness errors returned with HTTP 503 are still displayed. Paths, raw server errors, keys and event contents are not rendered. The NVIDIA configuration link opens the existing integration page.

Adaptive monitoring being disabled does not mean per-request protection is disabled. Old or missing samples are labeled explicitly. Pressure reasons describe the last observation, not a guarantee about the next inference. Queries start no models, downloads or external API calls. Windows and installable skills remain planned requirements.

### Português

Abra `#diagnostics` para consultar saúde da API, disponibilidade/permissão de gravação do armazenamento, runtime padrão e disponibilidade dos runtimes, e monitoramento adaptativo do Desktop Guard. Cada seção atualiza independentemente, com limite de 10 segundos por consulta e horário próprio. Atualizar limpa as leituras anteriores; falhas aparecem como indisponíveis. Erros de armazenamento retornados com HTTP 503 também são apresentados. Caminhos, erros brutos, chaves e conteúdo de eventos não são exibidos. O link de configuração NVIDIA abre a integração existente.

Monitoramento adaptativo desabilitado não significa proteção por solicitação desabilitada. Amostras antigas ou ausentes são identificadas. Os motivos de pressão descrevem a última observação, sem garantir a próxima inferência. Consultas não iniciam modelos, downloads ou chamadas externas. Windows e instalação de skills continuam requisitos planejados.

### Catalog analysis / Análise do catálogo

In **Local models**, choose **Analyze my setup** and confirm the local snapshot. Each model shows GPU and CPU/RAM estimates together, with current memory pressure distinct from hardware capacity. Refresh discards the snapshot; analyzing again requires confirmation. Download and inference remain separate. See [catalog analysis limits](LOCAL_MODEL_CATALOG.md). No measured speed is claimed.

Em **Modelos locais**, clique em **Analisar meu setup** e confirme a consulta local. Cada modelo mostra GPU e CPU/RAM juntos, separando pressão de memória atual da capacidade do hardware. Atualizar descarta a leitura; analisar novamente exige confirmação. Download e inferência continuam separados. Consulte os [limites da análise](LOCAL_MODEL_CATALOG.md). Não há velocidade medida presumida.

### Simplified navigation / Navegação simplificada

The main menu uses **Visão geral**, **Modelos locais**, **Conversa**, **Atividade**, **Meu computador**, and **Configurações**. NVIDIA online setup is accessible from Settings and the **Usar IA online** shortcuts in Models and Conversation. These links only open setup; they do not start inference or send messages. The compact header and grouped navigation wrap into two columns on small screens.

O menu principal usa **Visão geral**, **Modelos locais**, **Conversa**, **Atividade**, **Meu computador** e **Configurações**. A conexão NVIDIA fica em Configurações e nos atalhos **Usar IA online** em Modelos e Conversa. Esses links apenas abrem a configuração; não iniciam inferência nem enviam mensagens. O cabeçalho compacto e a navegação agrupada se adaptam a duas colunas em telas pequenas.

### Conversation-first entry / Entrada pela conversa

Opening the root URL (or an unknown hash) shows **Como posso ajudar?** in Conversation. Explicit links such as `#overview` and `#models` still work. If no local model or online connection is ready, the optional welcome panel offers setup links. **Pular configuração** dismisses it in this browser when storage is available. Write first and press **Enviar** to reveal the picker without transmitting text. **Voltar à mensagem** cancels the selection and keeps the draft. Choose **Neste computador** or **Online** before sending; the selector lists only models for that destination. Choice remains in page memory and resets on reload. Switching mode keeps the draft. Missing local models link to the catalog; unavailable online setup links to NVIDIA configuration. Refresh preserves the destination and valid selected model; if that model disappears, sending stays disabled until another is selected. Online requests still require confirmation for every message. Pending requests lock destination/model controls and duplicate submission. No automatic cloud fallback, model download or inference occurs on opening the page.

Ao abrir o endereço inicial (ou um fragmento desconhecido), a Conversa recebe a pessoa com **Como posso ajudar?**. Links diretos como `#overview` e `#models` continuam funcionando. Sem modelo local disponível nem conexão online configurada, o painel de boas-vindas oferece atalhos de configuração. **Pular configuração** dispensa o painel neste navegador se houver armazenamento disponível. Escreva e clique em **Enviar** para abrir as opções sem transmitir o texto. **Voltar à mensagem** cancela a seleção e preserva o rascunho. Escolha **Neste computador** ou **Online** antes de enviar; a lista mostra apenas modelos desse destino. A escolha fica na memória da página e é reiniciada ao recarregar. Trocar de modo preserva o rascunho. Sem modelos locais, há um link para o catálogo; sem conexão online disponível, há um link para configurar a NVIDIA. Atualizar preserva o destino e o modelo válido; se o modelo sumir, o envio fica desabilitado até outra seleção. Clique em **Confirmar envio** para usar a escolha. Cada envio online exige confirmação adicional. Durante uma resposta, o destino e o modelo ficam bloqueados, assim como envios duplicados. Abrir a página não inicia download, inferência nem fallback para a nuvem.
