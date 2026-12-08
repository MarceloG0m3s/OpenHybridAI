# Nemotron Bolt Local and Ultra API — Design

## Intent

After the local-model discovery and inference checks, add two Nemotron choices to OpenHybridAI: Nemotron 3.5 Bolt E4B on a local Ollama runtime and Nemotron 3 Ultra through NVIDIA's hosted API. Make both usable from the existing HTML/CSS/JavaScript interface before any React migration.

## Goals

- Let the user select Nemotron 3.5 Bolt E4B as local inference and Nemotron 3 Ultra as explicitly authorized remote inference.
- Start Bolt on the AMD Ollama runtime (`amd`) by default because its 16 GiB VRAM is the better fit for the available Q4 package; preserve the existing NVIDIA and AMD Qwen entries.
- Add a small text chat view to the current GUI, with the selected model and execution location visible before sending.
- Route local and NVIDIA requests through distinct, explicit provider paths. Never retry or fall back to another provider.
- Keep the NVIDIA key on the API server in `NVIDIA_API_KEY`; never return or render it in browser content.
- Ask for explicit confirmation for every remote submission, identify that the prompt is sent to NVIDIA, and do not persist prompts or responses.

## Non-goals

- Run Nemotron 3 Ultra on this workstation, combine AMD/NVIDIA VRAM, or make automatic GPU routing decisions.
- Add image/audio input, streaming, attachments, tools, agents, conversation persistence, paid partner endpoints, budgets, or account management.
- Pull or install model files automatically, modify the Bazzite system, or migrate the GUI to React/TypeScript.
- Change the existing local Qwen inference behavior.

## Approaches

1. **Backend/CLI only:** quickest way to validate NVIDIA connectivity, but leaves the GUI read-only and does not meet the user's goal of making the interface usable.
2. **Backend providers plus the current HTML interface (recommended):** adds the two model choices to a simple chat view without a framework migration. It touches both the request policy and GUI, so the remote path must have separate authorization, server-side credentials, and no implicit fallback.

## Proposed behavior

- Local model identifier: `nemotron-3.5-bolt:e4b-q4_K_M`, available from Ollama. The current Ollama catalog lists this Q4 artifact at 7.9 GB; `E4B` describes the model variant, not a 4 GB download. Configure it only for the `amd` runtime in this first step. The model must already be present and explicitly allow-listed before it appears as usable.
- Remote model identifier: `nvidia/nemotron-3-ultra-550b-a55b` at `https://integrate.api.nvidia.com/v1/chat/completions`. Send requests only when the user selects Ultra and confirms that this prompt may leave the workstation. If the key is missing or the request fails, show a fixed error and do not retry locally.
- The API server handles the NVIDIA credential and HTTP request. The browser sends requests only to the loopback OpenHybridAI API. Use bounded, non-streaming text responses for this first pass; cap Bolt at an 8,192-token context and 512 generated tokens; do not write prompts or responses to operational events.
- Keep local inference and the existing status/dashboard behavior unchanged. Keep the interface in vanilla HTML/CSS/JavaScript; React migration remains a later step.

## Constraints and open implementation calls

- Use NVIDIA's documented hosted model identifier and endpoint; default to a modest output limit for the initial integration.
- Preserve loopback-only binding, trusted-request checks, CSP, and safe text rendering.
- Keep the cloud path opt-in per request; the local provider remains the default.
- The model catalog does not prove that Bolt is installed or that inference ran on a particular GPU. Verify both separately on the Bazzite machine.
- The AMD-only Bolt placement is a proposed initial default based on the workstation's 16 GiB AMD GPU and the Q4 artifact size; change it if the user wants Bolt exposed on both Ollama runtimes.

## Validation

- Unit tests cover provider selection, missing NVIDIA key, missing remote confirmation, response parsing, fixed errors, no secret/prompt logging, and no fallback.
- GUI checks cover text-only input, model/location labels, per-request remote confirmation, and same-origin API calls.
- Manually validate Bolt through the AMD Ollama service and Ultra through NVIDIA's hosted API using a non-sensitive prompt; confirm that only the selected provider receives each request.

## Português (Brasil)

### Intenção

Após confirmar a identificação e a inferência dos modelos locais, acrescentar duas opções Nemotron ao OpenHybridAI: Nemotron 3.5 Bolt E4B em um runtime Ollama local e Nemotron 3 Ultra pela API hospedada da NVIDIA. Tornar ambos utilizáveis na interface HTML/CSS/JavaScript atual antes de qualquer migração para React.

### Objetivos

- Permitir selecionar Bolt E4B para inferência local e Ultra para inferência remota explicitamente autorizada.
- Iniciar o Bolt no runtime Ollama AMD (`amd`) porque seus 16 GiB de VRAM são mais adequados ao pacote Q4 disponível; preservar as entradas Qwen existentes nos runtimes NVIDIA e AMD.
- Adicionar uma tela simples de conversa à GUI atual, mostrando o modelo selecionado e onde a solicitação será executada antes do envio.
- Encaminhar chamadas locais e NVIDIA por caminhos explícitos e separados. Nunca repetir a solicitação nem trocar automaticamente de provedor.
- Manter a chave NVIDIA no processo da API, em `NVIDIA_API_KEY`; nunca enviá-la nem exibi-la no navegador.
- Exigir confirmação explícita a cada envio remoto, informar que o prompt será enviado à NVIDIA e não persistir prompts nem respostas.

### Fora do escopo

- Executar Nemotron 3 Ultra nesta estação, combinar VRAM AMD/NVIDIA ou escolher GPUs automaticamente.
- Entrada de imagem/áudio, streaming, anexos, ferramentas, agentes, histórico persistente, endpoints pagos de parceiros, orçamento ou gerenciamento de conta.
- Baixar modelos automaticamente, modificar o Bazzite ou migrar a GUI para React/TypeScript.
- Alterar o comportamento de inferência local do Qwen.

### Abordagens

1. **Somente backend/CLI:** valida a conexão NVIDIA com menos trabalho, mas mantém a GUI somente para leitura e não atende à necessidade de usar a interface.
2. **Provedores no backend e interface HTML atual (recomendada):** acrescenta as duas opções de modelo a uma conversa simples, sem migrar o framework. Altera a política de execução e a GUI; o caminho remoto precisa de autorização separada, credencial mantida no servidor e ausência de fallback implícito.

### Comportamento proposto

- Identificador local: `nemotron-3.5-bolt:e4b-q4_K_M`, disponível no catálogo Ollama. O catálogo atual lista o pacote Q4 com 7,9 GB; `E4B` identifica a variante do modelo, não um download de 4 GB. Nesta primeira etapa, configurá-lo somente para o runtime `amd`. O modelo precisa já estar presente e explicitamente autorizado para aparecer como disponível.
- Identificador remoto: `nvidia/nemotron-3-ultra-550b-a55b` em `https://integrate.api.nvidia.com/v1/chat/completions`. Só enviar quando o usuário escolher Ultra e confirmar que aquele prompt pode sair da estação. Se faltar a chave ou a chamada falhar, mostrar um erro fixo sem repetir localmente.
- A API local mantém a credencial e faz a chamada NVIDIA. O navegador chama somente a API loopback do OpenHybridAI. Usar respostas de texto limitadas e sem streaming; limitar o Bolt a contexto de 8.192 tokens e saída de 512 tokens; não registrar prompts nem respostas nos eventos operacionais.
- Preservar a inferência local e os dashboards atuais. Manter a interface em HTML/CSS/JavaScript sem framework; React continua como etapa posterior.

### Restrições e decisões de implementação

- Usar o endpoint e o identificador de modelo documentados pela NVIDIA; limitar a saída inicial a um valor moderado.
- Preservar bind loopback, verificações de requisição confiável, CSP e renderização segura como texto.
- Manter o caminho cloud desativado por padrão e autorizado por solicitação; execução local continua sendo o padrão.
- O catálogo não comprova que Bolt está instalado nem que a inferência ocorreu em uma GPU específica. Validar isso separadamente na Bazzite.
- Usar AMD como destino inicial proposto para Bolt por causa da GPU de 16 GiB e do tamanho Q4; alterar se o usuário quiser Bolt nos dois runtimes Ollama.

### Validação

- Testes unitários cobrem seleção do provedor, ausência da chave NVIDIA, ausência de confirmação remota, leitura da resposta, erros fixos, ausência de logs de segredo/prompt e ausência de fallback.
- Verificações da GUI cobrem entrada somente de texto, rótulos de modelo/localização, confirmação remota por envio e chamadas da mesma origem.
- Validar manualmente Bolt pelo serviço Ollama AMD e Ultra pela API hospedada NVIDIA com prompt não sensível; confirmar que somente o provedor escolhido recebe cada solicitação.
