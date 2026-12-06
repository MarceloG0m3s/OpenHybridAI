# PR 32 GUI Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a loopback-only, read-only HTML/CSS/JavaScript GUI that clearly identifies configured local runtimes and their authorized local model aliases.

**Architecture:** Extend the existing Python API server to serve a small set of packaged UI assets on the same `127.0.0.1` origin. Keep the frontend split into a same-origin API client, runtime/model response normalization, and DOM rendering; it consumes `GET /health` and `GET /v1/runtimes` only. No inference, mutation, external request, or new runtime dependency is added.

**Tech Stack:** Python 3.11+ standard library; packaged HTML, CSS, and browser ES modules; existing `unittest` suite. No Node build chain or frontend framework in this PR.

**Spec:** `docs/superpowers/specs/2026-12-06-pr32-gui-foundation-design.md`

## Global Constraints

- Bind the application and UI to `127.0.0.1` only; preserve the existing exact Host check and rejection of requests carrying an `Origin` header.
- Serve only fixed packaged files at the exact routes `/`, `/assets/app.css`, and `/assets/app.js`; never map request paths to arbitrary filesystem paths.
- Keep browser API calls same-origin; do not add CORS or a second server.
- Use only `GET /health` and `GET /v1/runtimes`; do not send prompts, inference requests, runtime mutations, cloud calls, or external asset requests.
- For Ollama, show only aliases from `authorized_models` when `state` is `available`; this means version/inventory lookup succeeded, not that inference or GPU execution was validated.
- For managed entries, `state: configured` plus `allowed_models` is catalog configuration only; label it configured, not available or inference-ready.
- Treat absent, null, and malformed required fields as unknown; never render raw API error bodies or API values as HTML.
- Keep HTML semantics, API/data normalization, and rendering in separate files so a later React + TypeScript migration can replace the view layer.
- Physical acceptance compares the GUI with the actual `GET /v1/runtimes` mapping on the Bazzite reference workstation; model aliases are not hardcoded.
- Initial GUI acceptance performs identification only. Local inference checks and NVIDIA Nemotron integration remain separate future work.

## Review Focus

- Runtime status or aliases missing/null/malformed: display `unknown` and no model as available; cover in response-normalization checks and Bazzite acceptance.
- Configured managed runtime: display `configured` and catalog aliases without implying a live/validated inference endpoint; cover in managed-state checks and Bazzite acceptance.
- Ollama runtime unavailable or authorized model list empty: do not display a successful model state; cover in runtime-state checks and Bazzite acceptance.
- API unavailable or runtime probe returns an error: show a fixed user-facing status and retain no raw error text; cover with HTTP/API behavior checks and browser acceptance.
- Forged Host/Origin, unknown asset route, or traversal-like path: deny or return not found without serving files; cover in API server integration tests.

---

### Task 1: Same-origin packaged GUI asset serving

**Files:**
- Modify: `src/openhybridai/api.py`
- Modify: `pyproject.toml`
- Create: `src/openhybridai/gui/index.html`
- Create: `src/openhybridai/gui/app.css`
- Create: `src/openhybridai/gui/app.js` (minimal local module; Task 2 fills in behavior)
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes the existing `BoundedHTTPServer` and `Handler._trusted_request()` boundary.
- Produces exact GET routes `/`, `/assets/app.css`, and `/assets/app.js`; UI responses include `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, and a restrictive Content-Security-Policy.
- Static assets are loaded from `importlib.resources.files("openhybridai") / "gui"`, never by joining an unchecked request path.

- [x] **Step 1: Write failing API tests** for the root HTML, both fixed asset routes, expected MIME types/security headers, rejection of an Origin header and invalid Host, and 404 for unknown or traversal-like paths.
- [x] **Step 2: Run focused tests and confirm they fail** because the UI routes/assets are not implemented.

  Run: `PYTHONPATH=src python3 -m unittest tests.test_api -v`

- [x] **Step 3: Implement exact static routes** in `api.py`; use fixed resource names and a restrictive CSP allowing only same-origin scripts, styles, and fetches. Add `gui/*.html`, `gui/*.css`, and `gui/*.js` package data in `pyproject.toml`.
- [x] **Step 4: Rerun focused API tests** and verify the existing Host/Origin boundary is unchanged.
- [x] **Step 5: Commit Task 1** with the server and packaging changes.

### Task 2: Runtime/model status views and same-origin API client

**Files:**
- Modify: `src/openhybridai/gui/app.js`
- Modify: `src/openhybridai/gui/index.html`
- Modify: `src/openhybridai/gui/app.css`
- Create: `tests/test_gui_assets.py`

**Interfaces:**
- `fetchStatus()` reads `/health` and `/v1/runtimes` from the current origin and returns raw JSON objects only to the normalization layer.
- `normalizeRuntimeCatalog(payload)` returns presentation rows shaped as `{name, kind, state, models}`; `state` is one of `available`, `unavailable`, `configured`, or `unknown`, and `models` contains only string aliases authorized by the corresponding API field. Ollama rows use `authorized_models` only when `state === "available"`; managed rows use `allowed_models` only when `state === "configured"`; malformed/null fields become `unknown` with an empty model list.
- `renderStatus(data, root)` updates the current view using DOM text nodes/`textContent`; API data is never interpolated as HTML.
- Hash navigation selects `/#overview` or `/#models`; direct navigation to either path hash works without a server route for the hash.

- [x] **Step 1: Write failing static-contract tests** named `test_gui_uses_only_same_origin_read_routes`, `test_gui_normalizes_runtime_status_and_model_aliases`, `test_gui_renders_api_values_as_text`, `test_gui_does_not_render_raw_backend_errors`, and `test_gui_views_support_direct_hash_navigation`. Assert the browser client uses only GET `/health` and `/v1/runtimes`; maps Ollama `available`/`unavailable` and managed `configured` states using only their authorized alias fields; falls back to `unknown`/empty aliases for malformed inputs; has no external asset/API URL or inference POST; inserts API values through text nodes/`textContent`; renders fixed error copy rather than raw backend errors; and contains both view anchors.
- [x] **Step 2: Run the static-contract tests** and confirm they fail because the GUI assets are not implemented.

  Run: `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_gui_assets.py' -v`

- [x] **Step 3: Implement browser modules and page behavior**: accessible nav links, status region, refresh button and checked-at timestamp, API status, runtime states, and authorized model aliases. Use only same-origin GET requests. Provide clear loading, empty, unknown, and unavailable states; do not add prompt/inference or configuration controls.
- [x] **Step 4: Rerun static-contract tests** and the fixed-route API tests; verify all scripts/styles are local and API values use text insertion.
- [ ] **Step 5: Perform browser acceptance on the Bazzite workstation**: visit `http://127.0.0.1:8765/`, use `/#overview` and `/#models`, refresh, compare the displayed two model aliases/runtime mapping with `GET /v1/runtimes`, confirm status meanings, and verify no `POST /v1/inference` occurs. Record the actual alias/runtime mapping in the PR validation notes; do not add model names to source code. (Pending reference-workstation check.)
- [x] **Step 6: Commit Task 2** with the GUI views and status normalization.

### Task 3: Bilingual operator docs and roadmap

**Files:**
- Create: `docs/GUI.md`
- Modify: `README.md`
- Modify: `ROADMAP.md`

**Interfaces:**
- Operator guide is maintained in English and Brazilian Portuguese.
- Documentation describes the loopback URL, runtime/model status semantics, refresh, known limitations, no-inference scope, and the later sequence: local inference, Nemotron integration, then React + TypeScript migration.

- [x] **Step 1: Add the guide and README links** in English and PT-BR; update the PR 32 roadmap status to distinguish implementation from the pending Bazzite model-identification acceptance.
- [x] **Step 2: Review terminology and links** in both languages and ensure no future feature is described as operational.
- [x] **Step 3: Commit Task 3** with bilingual docs and roadmap updates.

### Task 4: Integrated verification and reviewable PR branch

**Files:**
- Verify: all files from Tasks 1–3

- [x] Run `PYTHONPATH=src python3 -m unittest discover -s tests -q` and `python3 -m compileall -q src tests`.
- [x] Build a wheel without dependencies and inspect that `gui/index.html`, `gui/app.css`, and `gui/app.js` are included.
- [x] Review the full diff for same-origin-only networking, fixed asset routes, no raw API error rendering, no prompts/inference/mutations, and bilingual docs.
- [x] Open the PR as a draft after code checks. Mark the two-model Bazzite visual identification check as pending until it is performed and reviewed; do not merge. (Draft PR #32 is open; Bazzite acceptance pending.)
- [x] Keep local inference checks, Nemotron design/implementation, and React + TypeScript migration as separate follow-up work in that order.

---

# Plano de implementação da fundação da GUI da PR 32

> **Para agentes de implementação:** SUBSKILL OBRIGATÓRIA: use `superpowers:executing-plans` para executar este plano tarefa por tarefa. As etapas usam caixas de seleção (`- [ ]`) para acompanhamento.

**Objetivo:** Adicionar uma GUI HTML/CSS/JavaScript somente para leitura, restrita a loopback, que identifique claramente runtimes locais configurados e seus aliases de modelos locais autorizados.

**Arquitetura:** Estender o servidor Python existente da API para servir um pequeno conjunto de arquivos estáticos empacotados na mesma origem `127.0.0.1`. Manter o frontend separado em cliente de API da mesma origem, normalização das respostas de runtime/modelo e renderização do DOM; consumir somente `GET /health` e `GET /v1/runtimes`. Não adicionar inferência, mutações, requisições externas nem dependências de execução.

**Pilha técnica:** Python 3.11+ da biblioteca padrão; HTML, CSS e módulos ES do navegador empacotados; suíte `unittest` existente. Sem cadeia de build Node nem framework frontend nesta PR.

**Especificação:** `docs/superpowers/specs/2026-12-06-pr32-gui-foundation-design.md`

## Restrições gerais

- Vincular a aplicação e a GUI somente a `127.0.0.1`; preservar a verificação exata de Host existente e a rejeição de solicitações que contenham cabeçalho `Origin`.
- Servir somente os arquivos fixos empacotados nas rotas exatas `/`, `/assets/app.css` e `/assets/app.js`; nunca mapear caminhos de solicitação diretamente ao sistema de arquivos.
- Manter as chamadas de API do navegador na mesma origem; não adicionar CORS nem um segundo servidor.
- Usar somente `GET /health` e `GET /v1/runtimes`; não enviar prompts, solicitações de inferência, mutações de runtime, chamadas em nuvem nem requisições de recursos externos.
- Para Ollama, exibir somente aliases de `authorized_models` quando `state` for `available`; isso significa que a consulta de versão/inventário funcionou, não que inferência ou execução na GPU foi validada.
- Para runtimes gerenciados, `state: configured` com `allowed_models` indica somente configuração de catálogo; rotular como configurado, sem sugerir disponibilidade ou prontidão para inferência.
- Tratar campos obrigatórios ausentes, nulos ou malformados como desconhecidos; nunca renderizar corpos brutos de erro da API nem interpretar valores da API como HTML.
- Manter HTML semântico, normalização de dados/API e renderização em arquivos separados para permitir que uma migração posterior para React + TypeScript troque a camada visual.
- A aceitação física compara a GUI com o mapeamento real retornado por `GET /v1/runtimes` na estação Bazzite de referência; os aliases dos modelos não são fixados no código.
- A aceitação inicial da GUI verifica somente a identificação. Testes de inferência local e integração NVIDIA Nemotron são trabalhos futuros separados.

## Foco da revisão

- Estado ou aliases de runtime ausentes, nulos ou malformados: mostrar `unknown` e nenhum modelo disponível; cobrir nos testes de normalização e na aceitação Bazzite.
- Runtime gerenciado configurado: mostrar `configured` e aliases do catálogo sem sugerir endpoint ativo/validado para inferência; cobrir nos testes de estado gerenciado e na aceitação Bazzite.
- Runtime Ollama indisponível ou lista de modelos autorizados vazia: não apresentar estado de modelo bem-sucedido; cobrir nos testes de estado de runtime e na aceitação Bazzite.
- API indisponível ou consulta de runtime com erro: mostrar um status fixo para o usuário e não reter o texto bruto do erro; cobrir nos testes HTTP/API e na aceitação no navegador.
- Host/Origin forjado, rota de asset desconhecida ou caminho semelhante a traversal: negar ou responder não encontrado sem servir arquivos; cobrir nos testes de integração do servidor API.

---

### Tarefa 1: Servir os arquivos da GUI empacotados na mesma origem

**Arquivos:**
- Modificar: `src/openhybridai/api.py`
- Modificar: `pyproject.toml`
- Criar: `src/openhybridai/gui/index.html`
- Criar: `src/openhybridai/gui/app.css`
- Criar: `src/openhybridai/gui/app.js` (módulo local mínimo; a Tarefa 2 adiciona o comportamento)
- Testar: `tests/test_api.py`

**Interfaces:**
- Usa o `BoundedHTTPServer` existente e o limite de segurança `Handler._trusted_request()`.
- Cria as rotas GET exatas `/`, `/assets/app.css` e `/assets/app.js`; respostas da GUI incluem `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` e Content-Security-Policy restritiva.
- Arquivos estáticos são carregados por `importlib.resources.files("openhybridai") / "gui"`, nunca usando um caminho de solicitação sem validação.

- [ ] **Etapa 1: Escrever testes de API que falham** para o HTML raiz, as duas rotas fixas de assets, tipos MIME/cabeçalhos de segurança esperados, rejeição de cabeçalho Origin e Host inválido, e 404 para caminhos desconhecidos ou semelhantes a traversal.
- [ ] **Etapa 2: Executar os testes focados e confirmar que falham** porque as rotas/assets da GUI ainda não existem.

  Execute: `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_api.py' -v`

- [ ] **Etapa 3: Implementar as rotas estáticas exatas** em `api.py`; usar nomes de recursos fixos e CSP restritiva que permita somente scripts, estilos e consultas da mesma origem. Adicionar `gui/*.html`, `gui/*.css` e `gui/*.js` aos dados do pacote em `pyproject.toml`.
- [ ] **Etapa 4: Reexecutar os testes focados da API** e verificar que o limite Host/Origin existente não mudou.
- [ ] **Etapa 5: Fazer commit da Tarefa 1** com as alterações do servidor e empacotamento.

### Tarefa 2: Telas de estado de runtime/modelo e cliente de API da mesma origem

**Arquivos:**
- Modificar: `src/openhybridai/gui/app.js`
- Modificar: `src/openhybridai/gui/index.html`
- Modificar: `src/openhybridai/gui/app.css`
- Criar: `tests/test_gui_assets.py`

**Interfaces:**
- `fetchStatus()` lê `/health` e `/v1/runtimes` da origem atual e entrega objetos JSON brutos apenas à camada de normalização.
- `normalizeRuntimeCatalog(payload)` retorna linhas para apresentação no formato `{name, kind, state, models}`; `state` é um entre `available`, `unavailable`, `configured` ou `unknown`, e `models` contém somente aliases de texto autorizados pelo campo correspondente da API. Linhas Ollama usam `authorized_models` somente quando `state === "available"`; linhas gerenciadas usam `allowed_models` somente quando `state === "configured"`; campos nulos/malformados tornam o estado `unknown` e deixam a lista de modelos vazia.
- `renderStatus(data, root)` atualiza a tela usando nós de texto/`textContent`; valores da API nunca são interpolados como HTML.
- Navegação por hash seleciona `/#overview` ou `/#models`; navegar diretamente para qualquer hash funciona sem criar rota HTTP para ele.

- [ ] **Etapa 1: Escrever testes estáticos de contrato que falham** chamados `test_gui_uses_only_same_origin_read_routes`, `test_gui_renders_api_values_as_text` e `test_gui_views_support_direct_hash_navigation`. Verificar que o cliente do navegador usa somente GET `/health` e `/v1/runtimes`, não contém URL de API/asset externo nem POST de inferência, insere valores da API via nós de texto/`textContent` e contém os dois links de tela.
- [ ] **Etapa 2: Executar os testes de contrato** e confirmar que falham porque os assets da GUI ainda não foram implementados.

  Execute: `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_gui_assets.py' -v`

- [ ] **Etapa 3: Implementar os módulos e o comportamento da página**: links de navegação acessíveis, região de status, botão de atualização e horário da consulta, estado da API, estados dos runtimes e aliases autorizados. Usar somente GET da mesma origem. Mostrar claramente carregamento, vazio, desconhecido e indisponível; não adicionar controles de prompt/inferência ou configuração.
- [ ] **Etapa 4: Reexecutar os testes de contrato estático** e os testes de rota fixa da API; verificar que todos os scripts/estilos são locais e os valores da API são inseridos como texto.
- [ ] **Etapa 5: Fazer a aceitação no navegador na estação Bazzite**: abrir `http://127.0.0.1:8765/`, usar `/#overview` e `/#models`, atualizar, comparar os dois aliases de modelos exibidos e o mapeamento de runtime com `GET /v1/runtimes`, confirmar o significado dos estados e verificar que não ocorre `POST /v1/inference`. Registrar no PR o mapeamento real de aliases/runtimes; não adicionar nomes de modelos ao código-fonte. (Conferência na estação de referência pendente.)
- [ ] **Etapa 6: Fazer commit da Tarefa 2** com as telas da GUI e normalização de estados.

### Tarefa 3: Documentação bilíngue para operadores e roadmap

**Arquivos:**
- Criar: `docs/GUI.md`
- Modificar: `README.md`
- Modificar: `ROADMAP.md`

**Interfaces:**
- O guia do operador é mantido em inglês e português brasileiro.
- A documentação descreve URL local, significado dos estados de runtime/modelo, atualização, limitações conhecidas, escopo sem inferência e a sequência posterior: inferência local, integração Nemotron e migração para React + TypeScript.

- [ ] **Etapa 1: Adicionar o guia e os links no README** em inglês e PT-BR; atualizar o status da PR 32 no roadmap para distinguir implementação da aceitação pendente de identificação de modelos na Bazzite.
- [ ] **Etapa 2: Revisar terminologia e links** nos dois idiomas e garantir que nenhum recurso futuro seja descrito como operacional.
- [ ] **Etapa 3: Fazer commit da Tarefa 3** com a documentação bilíngue e o roadmap.

### Tarefa 4: Verificação integrada e branch revisável da PR

**Arquivos:**
- Verificar: todos os arquivos das Tarefas 1–3

- [ ] Executar `PYTHONPATH=src python3 -m unittest discover -s tests -q` e `python3 -m compileall -q src tests`.
- [ ] Criar um wheel sem dependências e inspecionar se `gui/index.html`, `gui/app.css` e `gui/app.js` foram incluídos.
- [ ] Revisar o diff completo para garantir rede somente na mesma origem, rotas fixas de assets, ausência de renderização de erros brutos, prompts/inferências/mutações e documentação bilíngue.
- [x] Abrir a PR como rascunho após as verificações de código. Marcar a aceitação visual dos dois modelos na Bazzite como pendente até que seja executada e revisada; não fazer merge. (PR #32 aberta como rascunho; conferência Bazzite pendente.)
- [ ] Manter testes de inferência local, desenho/implementação do Nemotron e migração para React + TypeScript como trabalhos futuros separados e nessa ordem.
