# OpenHybridAI PR 32 — GUI foundation design

## Intent

Create the first usable local GUI for OpenHybridAI so the owner can confirm that it identifies and presents the two existing local models and their runtimes clearly on the Bazzite workstation. This first step establishes a thin UI boundary without starting inference or changing runtime configuration.

## Goals

- Provide a small, readable, navigable local interface with a status overview and a local models/runtimes view.
- Show API availability, configured runtime names, runtime availability, and the local model aliases the API reports as authorized and available.
- Make unavailable, unknown, and empty states explicit; never imply that a detected device or configured runtime has been validated when the API does not say so.
- Let the operator refresh read-only status and see when it was last checked.
- Verify on the Bazzite reference workstation that the two existing local model aliases are identified and displayed accurately.
- Keep API calls, response normalization, and view rendering in separate JavaScript modules so a later React + TypeScript migration can replace the view layer without changing the API contract or server policy.
- Serve all UI files from the existing API origin on `127.0.0.1`; preserve the API's current Host/Origin checks and do not add CORS.
- Add no runtime dependency, external asset request, or network exposure.

## Non-goals and future sequence

- No prompt field, inference submission, chat history, or inference test in this PR. After the two local models are identified correctly, a separate step will test local inference for each one.
- No runtime start/stop, settings, policy changes, storage management, or other mutating controls.
- No hardware telemetry dashboard, because that belongs to the later dashboard work.
- No cloud provider, NVIDIA Nemotron request path, API key entry/storage, or external network call in this PR. After local model identification and inference checks, Nemotron integration is the next planned step and needs its own authorization, secret-handling, and spending-policy design; React + TypeScript migration follows Nemotron.
- No React or TypeScript build chain in this first HTML/CSS/JavaScript implementation. After the local identification and inference checks, the planned Nemotron integration comes before migrating these views to React + TypeScript.
- No authentication or remote access. The current API is loopback-only; access from another device is outside this PR.

## Approaches considered

1. **Small HTML/CSS/JavaScript interface served by the existing API — selected.** It adds no frontend dependency or separate origin and keeps the first read-only GUI easy to package with the Python project. It is appropriate for two simple views and lets the owner validate model identification before committing to a larger UI stack.
2. **React + TypeScript now, bundled and served by the existing API.** This gives component structure and typing immediately, but adds a Node build toolchain, generated bundle packaging, and dependency maintenance before the first two-view workflow is validated. Defer this until the vanilla interface has been checked on the reference machine.
3. **Integrate Open WebUI.** This provides an existing chat product, but does not directly establish the OpenHybridAI runtime/status view and adds a separate service and operational boundary. Chat is not part of this PR.

The owner selected the first approach and requested React as a later migration target. This is a staged implementation choice, not a commitment to preserve the vanilla UI indefinitely.

## Proposed interface

```text
┌──────────────────────────────────────────────────────────┐
│ OpenHybridAI                         API local: disponível│
├───────────────┬──────────────────────────────────────────┤
│ Visão geral   │ Estado local                              │
│ Modelos locais│  API            disponível · verificado às│
│               │  Runtimes       estado por runtime         │
│               │                                            │
│               │ Modelos locais                             │
│               │  runtime real · estado informado pela API  │
│               │    alias local informado pela API          │
│               │  runtime real · estado informado pela API  │
│               │    alias local informado pela API          │
│               │                             [Atualizar]    │
└───────────────┴──────────────────────────────────────────┘
```

The runtime names, states, and aliases in the sketch are placeholders, not workstation facts. The UI must render actual API data and must not assume there are exactly two runtimes or one model per runtime. Navigation exposes only views implemented in this step. The model view shows aliases from the authorized/available API fields; it does not show prompts, responses, credentials, local filesystem paths, or raw backend errors.

## Data flow and security

- `GET /health` provides the API's local health/version status.
- `GET /v1/runtimes` provides configured runtime state and authorized/available local aliases (`authorized_models` for Ollama runtimes; `allowed_models` for managed definitions).
- The page refresh action repeats these GET requests and updates the visible checked-at time.
- For Ollama, `state: available` means the version and local model inventory were read successfully; only aliases in `authorized_models` are displayed as installed and authorized. This state does not prove inference or GPU execution.
- For managed definitions, `state: configured` plus `allowed_models` means the catalog entry and alias are configured; it must be labeled `configured`, not shown as an available/working inference endpoint.
- If required fields are missing, null, or malformed, show `unknown` and no model as available. If the API returns `state: unavailable`, show a generic unavailable state and do not render raw error text.
- The HTML, CSS, and JavaScript are fixed packaged assets served only at exact UI paths by the existing loopback API server. Arbitrary file paths are never served.
- The canonical entry point is `http://127.0.0.1:8765/`. The two client-side views use `/#overview` and `/#models`; direct navigation to either hash selects its view without changing the HTTP route.
- UI responses use `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, and a restrictive Content-Security-Policy that permits only same-origin scripts, styles, and API connections; no inline script or external resource is needed.
- Browser requests remain same-origin. The implementation does not add permissive CORS, a second web server, a remote CDN, telemetry upload, cookies, or authentication tokens.
- The page uses text insertion for API-provided strings rather than treating values as HTML. API errors are reduced to fixed user-facing states; raw error bodies are not rendered or saved.
- The UI remains a presentation client. Existing API validation and authorization remain authoritative; no policy is duplicated in frontend code.

## Acceptance criteria

1. With the API available, `http://127.0.0.1:8765/` opens the GUI, and direct navigation to `/#overview` or `/#models` selects the correct view.
2. The UI displays runtime and model data from the current API response, including the two local model aliases present on the reference workstation, under the runtime(s) that report them.
3. For physical acceptance, capture the actual alias/runtime mapping from `GET /v1/runtimes` on the reference workstation and compare it with the GUI display. The design does not hardcode model names or assume one alias per runtime.
4. An operator can confirm identification against the API's read-only response before any inference is sent.
5. API-unavailable, empty-catalog, malformed-state, configured-only, and runtime-unavailable states are understandable and do not appear as successful model detection.
6. No prompt, inference request, runtime mutation, cloud request, or external asset request is made by this UI.
7. Existing API Host/Origin restrictions remain in effect, the UI is served only on loopback, and the packaged Python distribution contains all required static files.
8. The project documents the initial implementation and the future sequence: local inference verification, Nemotron integration, then React + TypeScript migration.

## Open implementation choices for the builder

The builder may choose the exact HTML semantics, CSS layout, JavaScript module organization, refresh indicator, and focused test technique. These choices must preserve the two-view read-only scope and the existing local API security boundary.

---

# OpenHybridAI PR 32 — Desenho da fundação da GUI

## Objetivo

Criar a primeira interface gráfica local utilizável do OpenHybridAI para que o responsável possa confirmar, na estação Bazzite, que ela identifica e apresenta corretamente os dois modelos locais existentes e seus runtimes. Esta primeira etapa estabelece uma separação clara para a interface, sem iniciar inferências nem alterar a configuração dos runtimes.

## Metas

- Oferecer uma interface local simples, legível e navegável, com uma visão geral de status e uma tela de modelos/runtimes locais.
- Mostrar disponibilidade da API, nomes dos runtimes configurados, disponibilidade de cada runtime e aliases locais que a API informa como autorizados e disponíveis.
- Deixar estados indisponíveis, desconhecidos e vazios explícitos; nunca sugerir que um dispositivo detectado ou runtime configurado foi validado quando a API não afirma isso.
- Permitir atualizar o status somente para leitura e exibir quando a última consulta foi feita.
- Verificar na estação Bazzite de referência que os dois aliases de modelos locais são identificados e exibidos corretamente.
- Separar chamadas à API, normalização das respostas e renderização da interface em módulos JavaScript distintos, para que uma futura migração para React + TypeScript possa trocar a camada visual sem mudar o contrato da API ou as políticas do servidor.
- Servir todos os arquivos da interface pela origem existente da API em `127.0.0.1`, preservando as verificações atuais de Host/Origin e sem adicionar CORS.
- Não adicionar dependência de execução, requisição de recursos externos ou exposição de rede.

## Fora do escopo e sequência futura

- Esta PR não terá campo de prompt, envio de inferência, histórico de chat nem teste de inferência. Depois de confirmar a identificação dos dois modelos locais, uma etapa separada testará uma inferência local para cada um.
- Sem iniciar/parar runtimes, alterar configurações ou políticas, gerenciar armazenamento ou adicionar outros controles que modifiquem o sistema.
- Sem dashboard de telemetria de hardware, que pertence a uma etapa posterior.
- Sem provedor de nuvem, caminho de chamada ao NVIDIA Nemotron, entrada/armazenamento de chave de API ou conexão externa nesta PR. Depois das verificações de identificação e inferência local, a integração Nemotron será o próximo passo e exigirá desenho próprio de autorização, proteção de segredos e política de gastos; a migração para React + TypeScript virá depois.
- Sem cadeia de build de React ou TypeScript nesta primeira implementação em HTML/CSS/JavaScript. Depois de validar a identificação e a inferência local, a integração Nemotron virá antes da migração destas telas para React + TypeScript.
- Sem autenticação ou acesso remoto. A API atual aceita conexões somente por loopback; acessar de outro dispositivo está fora desta PR.

## Abordagens consideradas

1. **Interface pequena em HTML/CSS/JavaScript servida pela API existente — escolhida.** Não adiciona dependências de frontend nem outra origem, e mantém a primeira GUI somente para leitura fácil de empacotar com o projeto Python. É adequada para duas telas simples e permite validar a identificação dos modelos na máquina de referência antes de adotar uma pilha maior.
2. **React + TypeScript desde já, com bundle servido pela API existente.** Oferece componentes e tipagem desde o início, mas adiciona ferramentas Node, geração e empacotamento de bundle e manutenção de dependências antes de validar o primeiro fluxo de duas telas. Adiada até a interface sem framework ser verificada na máquina de referência.
3. **Integrar Open WebUI.** Entrega um produto de chat existente, mas não estabelece diretamente a visualização de runtimes/status do OpenHybridAI e acrescenta outro serviço e limite operacional. Chat não faz parte desta PR.

O responsável escolheu a primeira abordagem e pediu React como destino de uma migração posterior. Essa é uma escolha por etapas, não um compromisso de manter a interface sem framework indefinidamente.

## Interface proposta

```text
┌──────────────────────────────────────────────────────────┐
│ OpenHybridAI                      API local: disponível  │
├───────────────┬──────────────────────────────────────────┤
│ Visão geral   │ Estado local                             │
│ Modelos locais│  API            disponível · consultada às│
│               │  Runtimes       status por runtime        │
│               │                                            │
│               │ Modelos locais                             │
│               │  runtime real · status informado pela API │
│               │    alias local informado pela API         │
│               │  runtime real · status informado pela API │
│               │    alias local informado pela API         │
│               │                             [Atualizar]    │
└───────────────┴──────────────────────────────────────────┘
```

Os nomes, estados e aliases no esboço são marcadores ilustrativos, não dados da estação. A interface deve exibir os dados reais da API e não pode presumir que existem exatamente dois runtimes ou um modelo por runtime. A navegação expõe somente telas implementadas nesta etapa. A tela de modelos mostra aliases dos campos de autorização/disponibilidade da API; não mostra prompts, respostas, credenciais, caminhos locais de arquivos nem erros brutos do backend.

## Fluxo de dados e segurança

- `GET /health` fornece o status local de saúde/versão da API.
- `GET /v1/runtimes` fornece o estado dos runtimes configurados e aliases locais autorizados/disponíveis (`authorized_models` para runtimes Ollama; `allowed_models` para definições gerenciadas).
- A ação de atualizar repete essas consultas GET e atualiza o horário exibido.
- Para Ollama, `state: available` significa que a versão e o inventário local de modelos foram lidos com sucesso; somente aliases em `authorized_models` aparecem como instalados e autorizados. Esse estado não comprova inferência nem execução na GPU.
- Para definições gerenciadas, `state: configured` junto a `allowed_models` significa que a entrada do catálogo e o alias estão configurados; o rótulo deve ser `configured`, sem apresentar o endpoint como disponível ou funcional para inferência.
- Se campos obrigatórios estiverem ausentes, nulos ou malformados, mostrar `unknown` e não marcar nenhum modelo como disponível. Se a API retornar `state: unavailable`, mostrar um estado genérico de indisponibilidade, sem exibir o texto bruto de erro.
- HTML, CSS e JavaScript serão arquivos estáticos fixos, empacotados e servidos somente em caminhos exatos pela API local. Nenhum caminho arbitrário de arquivo será servido.
- O endereço canônico será `http://127.0.0.1:8765/`. As duas telas do lado do cliente usarão `/#overview` e `/#models`; abrir qualquer hash diretamente seleciona a tela correspondente sem alterar a rota HTTP.
- As respostas da interface usam `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` e uma Content-Security-Policy restritiva, que permite somente scripts, estilos e conexões da mesma origem; não são necessários scripts ou recursos externos.
- As requisições do navegador permanecem na mesma origem. A implementação não adiciona CORS permissivo, segundo servidor web, CDN remota, envio de telemetria, cookies ou tokens de autenticação.
- Valores vindos da API são inseridos como texto, nunca interpretados como HTML. Erros da API são reduzidos a estados fixos para o usuário; o corpo bruto do erro não é exibido nem salvo.
- A interface é apenas uma camada de apresentação. As validações e autorizações existentes na API continuam sendo a autoridade; a interface não duplica as políticas.

## Critérios de aceitação

1. Com a API disponível, `http://127.0.0.1:8765/` abre a GUI, e navegar diretamente para `/#overview` ou `/#models` seleciona a tela correta.
2. A interface mostra runtimes e modelos da resposta atual da API, incluindo os dois aliases de modelos locais presentes na estação de referência, sob o(s) runtime(s) que os informa(m).
3. Para a aceitação física, capturar o mapeamento real de aliases e runtimes de `GET /v1/runtimes` na estação de referência e compará-lo com a tela da GUI. O desenho não fixa nomes de modelos nem presume um alias por runtime.
4. O operador consegue confirmar a identificação comparando-a com a resposta de leitura da API antes de qualquer inferência ser enviada.
5. Estados de API indisponível, catálogo vazio, dados malformados, runtime apenas configurado e runtime indisponível são compreensíveis e não parecem indicar detecção bem-sucedida de modelo.
6. A GUI não envia prompt ou inferência, não altera runtimes, não chama a nuvem nem requisita recursos externos.
7. As restrições atuais de Host/Origin da API continuam ativas, a GUI é servida somente por loopback e a distribuição Python contém todos os arquivos estáticos necessários.
8. O projeto documenta a implementação inicial e a sequência futura: verificar inferência local, integrar Nemotron e depois migrar para React + TypeScript.

## Decisões deixadas para quem implementar

Quem implementar pode escolher a semântica HTML exata, o layout CSS, a organização dos módulos JavaScript, o indicador de atualização e a técnica dos testes focados. Essas escolhas devem preservar o escopo de duas telas somente para leitura e o limite de segurança da API local existente.
