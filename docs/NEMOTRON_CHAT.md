# Nemotron chat setup / Configuração da conversa Nemotron

## English

The GUI exposes three local choices plus one hosted choice:

- **Nemotron 3.5 Bolt E4B** runs locally through AMD/ROCm.
- **Qwen3 4B** can run locally through AMD/ROCm or NVIDIA/CUDA; each choice targets its own Ollama runtime.
- **Automatic (local only)** checks the current local runtime catalog and selects the first available route in the user's ordered priority list. The order is stored in that browser. The API route is excluded. There is no retry or route switch after inference dispatch begins.
- **Nemotron 3 Ultra** uses NVIDIA's hosted free endpoint. Provide `NVIDIA_API_KEY` to the OpenHybridAI API process. The browser never receives the key. Every Ultra submission asks for confirmation that the message will be sent to NVIDIA. The prompt is not stored by OpenHybridAI, and no local retry occurs if the service is unavailable.

The **API integration** page accepts the NVIDIA key and sends it only to the same-origin OpenHybridAI server. The server stores it in `~/.config/openhybridai/nvidia.env` with user-only permissions; the browser receives only a configured/not-configured status. Saving the key does not send a prompt. Every Ultra request still needs its own confirmation. The development endpoint is subject to NVIDIA's current trial terms, limits, and availability.

The conversation shown in the page is temporary UI state. Each message is sent independently; earlier messages are not included in later requests and the page does not write a conversation history to disk.

The model catalog and this GUI do not prove that a selected local model ran on the intended GPU. Validate each path on the target workstation. NVIDIA API use is subject to the current free endpoint terms and availability. The hosted route is never part of automatic local priority.

### Reference workstation check — 2026-12-07

Bolt E4B Q4 was pulled into the configured AMD Ollama volume and added to the OpenHybridAI AMD allowlist. A short request through `POST /v1/inference` returned a completed response. During the check, Ollama reported `100% GPU` and an 8,192-token context. Qwen3 4B completed local inference checks through both AMD and NVIDIA Ollama runtimes. A short live request through the fixed NVIDIA hosted endpoint also returned a non-empty response using the locally stored key; neither the key nor response was printed in the check output. Headless browser checks covered desktop and 390 px mobile layouts with simulated API responses. Manual acceptance in the regular browser on the Bazzite reference workstation remains pending.

## Português (Brasil)

A interface oferece três opções locais e uma opção hospedada:

- **Nemotron 3.5 Bolt E4B** executa localmente em AMD/ROCm.
- **Qwen3 4B** pode executar localmente em AMD/ROCm ou NVIDIA/CUDA; cada opção usa seu próprio runtime Ollama.
- **Automático (somente local)** consulta o catálogo atual e seleciona a primeira rota local disponível na ordem de prioridade escolhida pelo usuário. A ordem fica salva nesse navegador. A API não participa dessa seleção. Não há nova tentativa nem troca de rota depois que a inferência começa.
- **Nemotron 3 Ultra** usa o endpoint gratuito hospedado da NVIDIA. Disponibilize `NVIDIA_API_KEY` para o processo da API OpenHybridAI. O navegador nunca recebe a chave. Cada envio do Ultra pede confirmação de que a mensagem será enviada à NVIDIA. O OpenHybridAI não armazena o prompt e não tenta novamente localmente se o serviço estiver indisponível.

Na página **Integração API**, informe a chave NVIDIA. Ela é enviada somente à API local de mesma origem e salva pelo servidor em `~/.config/openhybridai/nvidia.env` com permissão somente para sua conta; o navegador recebe apenas o status configurado/não configurado. Salvar a chave não envia prompts. Cada solicitação do Ultra continua exigindo confirmação própria. O endpoint de desenvolvimento está sujeito aos termos de avaliação, limites e disponibilidade atuais da NVIDIA.

A conversa exibida na página é temporária. Cada mensagem é enviada de forma independente; mensagens anteriores não são incluídas nas solicitações seguintes e a interface não grava o histórico em disco.

O catálogo e a interface não comprovam que um modelo local executou na GPU pretendida. Valide cada caminho na estação de destino. O uso da API NVIDIA está sujeito aos termos e à disponibilidade atuais do endpoint gratuito. A rota hospedada nunca faz parte da prioridade automática local.

### Verificação na estação de referência — 2026-12-07

O Bolt E4B Q4 foi baixado para o volume Ollama AMD configurado e adicionado à lista de autorização AMD do OpenHybridAI. Uma solicitação curta via `POST /v1/inference` retornou resposta concluída. Durante a verificação, o Ollama reportou `100% GPU` e contexto de 8.192 tokens. O Qwen3 4B concluiu verificações de inferência local nos runtimes Ollama AMD e NVIDIA. Uma solicitação curta ao endpoint hospedado fixo da NVIDIA também retornou uma resposta não vazia usando a chave salva localmente; nem a chave nem o conteúdo da resposta foram impressos na saída da verificação. A interface foi conferida em navegador headless nos tamanhos desktop e celular de 390 px, com respostas de API simuladas. A aceitação manual no navegador habitual da estação Bazzite de referência continua pendente.
