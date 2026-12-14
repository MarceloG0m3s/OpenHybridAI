# Alpha acceptance / Aceitação da alfa

## Português

Escopo decidido em 11/12/2026: primeira alfa Linux/Bazzite; Windows na versão seguinte. Skills e migração React/TypeScript continuam planejados. A release requer aprovação do responsável após evidências da candidata; uma versão no pacote não equivale à publicação.

| Área | Evidência / pendência |
|---|---|
| Pacote instalado | PR #39: teste reproduzível de CLI, assets, API, reinício e remoção com dados preservados; CI Ubuntu 3.11–3.13 adicionado |
| Referência local | PR #42: candidata instalada respondeu com Qwen AMD/NVIDIA e Bolt AMD; ver relatório Bazzite. Qualidade e fluidez visual não medidas |
| GUI | Responsável aprovou a interface da candidata instalada antes do merge da PR #42 |
| Instalação Bazzite | PR #42: Python 3.12 isolado, wheel instalado, reinício, reinstalação e remoção preservando dados/chave fictícios passaram. Instalação por iniciante e reboot do SO pendentes |
| Catálogo e download | PR #43: falha sem autorização e download final completo/autorizado verificados. Recuperação manual exigiu isolar parciais inválidos do Ollama; retomada automática falhou |
| Análise autorizada do setup | PR #40 integrada e apresentação aprovada; análise real com/sem consentimento verificada na PR #42; validação física ampla pendente: consentimento para leitura, lista única GPU e CPU/RAM, modo de execução e desempenho estimado explícitos |
| NVIDIA API | Chamada curta autorizada retornou HTTP 200; endpoint gratuito de prototipagem confirmado na fonte NVIDIA em 13/12/2026. Não garante preços futuros; erros de autenticação permanecem testados por simulação |
| Persistência/recuperação | Revalidar configuração, chave e estado após reinício da candidata; tratar serviço parado e volume indisponível sem perda de dados |
| Proteção do desktop | Testes de bloqueio simulados e ensaio físico limitado conforme funcionalidades incluídas; não prometer fluidez ou suporte universal |
| Release | Matriz SO/driver/GPU/runtime, limitações e notas da versão; aprovação do responsável antes de publicar tag/artefatos |

### Próxima ampliação do catálogo

O usuário escolheu uma única lista com opções GPU e CPU/RAM e indicação de desempenho esperado. A PR #40 acrescenta estimativas de RAM/VRAM com reservas, mapeamento explícito e consentimento por consulta. Ainda não comprova execução integral GPU/CPU nem desempenho; a apresentação foi aprovada; validações físicas amplas continuam pendentes.

Critérios de aceitação da análise:

- Consentimento específico para leitura do setup, informando CPU, RAM, GPU/VRAM e runtime coletados; análise local, sem enviar inventário a terceiros.
- Download e inferência de validação como autorizações separadas. Sem mudanças automáticas de driver, serviço ou proteção de recursos.
- RAM/VRAM disponíveis, reservas para o desktop, mapeamento confiável do runtime, suporte de backend e contexto considerado. Dados faltantes produzem estado desconhecido.
- Uma lista com modo GPU, CPU/RAM ou híbrido, motivos e limitações. Capacidade estimada e pressão momentânea são informações distintas.
- Desempenho qualitativo como estimativa quando não houver benchmark. Tokens/s e estado validado somente após medição autorizada do modelo/runtime nessa configuração.
- Testes com setup sem GPU, memória insuficiente, múltiplas GPUs, runtime parado, consentimento recusado e ausência de telemetria. Um detector não pode garantir execução de todos os modelos apenas pelo nome da placa.

Registrar os resultados com revisão/commit, data, ambiente, comando ou ação e limitação. Não incluir chaves, prompts privados ou respostas pessoais no relatório.

## English

Decision on 2026-12-11: first alpha on Linux/Bazzite; Windows in the following version. Skills and React/TypeScript migration remain planned. Release requires owner approval of the candidate's evidence.

PR #39 adds an installed-package check (CLI/assets/API/restart/data-preserving uninstall) and Ubuntu Python 3.11–3.13 CI. Existing user-confirmed local inference and diagnostics are useful evidence, but do not replace validation of the installed release candidate. Remaining acceptance includes manual Bazzite setup/upgrade/removal, confirmed downloads and failure recovery, credential/state persistence, NVIDIA consent and zero-cost safeguards, bounded physical desktop validation, compatibility matrix, release notes and owner approval. Live API calls require authorization and confirmed free-use conditions.

The requested permission-based hardware catalog now has heuristic implementation in PR #40; browser presentation was accepted; broad physical validation remains pending. The user chose one list covering GPU and CPU/RAM with expected performance. The estimates and runtime labels do not prove full GPU/CPU execution.

The catalog extension must specify informed local setup-read consent; separate download/inference authorization; available RAM/VRAM and desktop reserves; trustworthy runtime/backend mapping; context assumptions; unknown status for missing data; GPU/CPU/hybrid execution modes and limitations; qualitative estimates rather than fabricated throughput. Validated status and tokens/s require authorized measurements on the specific model/runtime/setup. Test no-GPU setups, insufficient memory, multiple GPUs, stopped runtimes, denied consent and unavailable telemetry. Record candidate revision, environment, action and limitations without private prompts or credentials.

## PR #42 — evidence and release gate / evidências e condição de publicação

See [Bazzite evidence](ALPHA_BAZZITE_VALIDATION.md) and [draft release notes](releases/v0.1.0-alpha-draft.md). The installed candidate passed local inference, restart/reinstall/uninstall preservation and runtime stop/recovery tests on Bazzite. Denied cloud/download consent was checked without external calls. At PR #42, remaining gates were installed UI acceptance, online validation and real download recovery; see the PR #43 update below for results and the remaining limitation acceptance. No release/tag has been published by this preparation.

Consulte as [evidências Bazzite](ALPHA_BAZZITE_VALIDATION.md) e as [notas em rascunho](releases/v0.1.0-alpha-draft.md). A candidata instalada passou em inferência local, preservação no reinício/reinstalação/remoção e recuperação de runtime. A recusa de consentimento online/download foi conferida sem chamadas externas. Na PR #42, restavam aceitação visual, validação online e recuperação real; veja a atualização da PR #43 abaixo para os resultados e a aceitação de limitações ainda necessária. Esta preparação não publicou release nem tag.

## PR #43 — online and recovery / online e recuperação

See [live test evidence](ALPHA_ONLINE_DOWNLOAD_VALIDATION.md). Owner accepted the installed UI. Confirmed NVIDIA test passed. Real download interruption correctly failed without authorizing the model, but retry encountered Ollama EOF with empty partial metadata. Recovery requires scoped operator intervention, not generic deletion. Release acceptance must explicitly acknowledge this limitation; no claim of automatic resume is supported. No release/tag was published by this validation.

Consulte as [evidências reais](ALPHA_ONLINE_DOWNLOAD_VALIDATION.md). O responsável aprovou a interface instalada. O teste NVIDIA autorizado passou. A interrupção real do download gerou falha sem autorizar o modelo, mas a nova tentativa encontrou EOF no Ollama com metadados parciais vazios. A recuperação exige intervenção delimitada, não exclusão genérica. A aceitação da release precisa reconhecer essa limitação; não há evidência para prometer retomada automática. Esta validação não publicou release nem tag.

Final PR #43 outcome: fresh download completed after scoped manual recovery, configuration authorization persisted and existing models were preserved. Remaining release decision: accept/document the Ollama resume limitation or fix it before publishing; approve final artifacts and release. A successful HTTP response is not a billing audit.

Resultado final da PR #43: novo download concluído após recuperação manual delimitada, autorização persistida e modelos existentes preservados. Decisão restante: aceitar/documentar a limitação de retomada do Ollama ou corrigi-la antes de publicar; aprovar artefatos finais e release. Resposta HTTP bem-sucedida não equivale a auditoria de cobrança.


## Startup recovery update / Atualização da recuperação

PR #44 adds opt-in offline Ollama startup recovery. Invalid partial groups are quarantined before startup, enabling a fresh confirmed download; this is not automatic byte-level resume. See [recovery documentation](DOWNLOAD_RECOVERY.md). Release still requires final artifact review and owner approval.

A PR #44 adiciona recuperação offline opcional na inicialização do Ollama. Grupos parciais inválidos vão para quarentena antes do início, permitindo um novo download confirmado; isso não é retomada automática dos bytes anteriores. Consulte a documentação vinculada. A release ainda exige revisão dos artefatos finais e aprovação do responsável.
