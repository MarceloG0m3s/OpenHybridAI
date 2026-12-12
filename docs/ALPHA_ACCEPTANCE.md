# Alpha acceptance / Aceitação da alfa

## Português

Escopo decidido em 11/12/2026: primeira alfa Linux/Bazzite; Windows na versão seguinte. Skills e migração React/TypeScript continuam planejados. A release requer aprovação do responsável após evidências da candidata; uma versão no pacote não equivale à publicação.

| Área | Evidência / pendência |
|---|---|
| Pacote instalado | PR #39: teste reproduzível de CLI, assets, API, reinício e remoção com dados preservados; CI Ubuntu 3.11–3.13 adicionado |
| Referência local | Usuário confirmou modelos disponíveis e inferência após liberar memória; teste anterior não substitui aceitação da candidata instalada |
| GUI | Usuário aceitou diagnósticos da PR #38; repetir fluxo crítico na candidata instalada |
| Instalação manual Bazzite | Reproduzir guia com novo ambiente, configurar endpoint/allowlist, iniciar Ollama e API, atualizar e remover sem perder dados |
| Catálogo e download | Validar confirmação, progresso, falha e autorização somente após sucesso; não inferir sucesso real apenas dos testes simulados |
| Análise autorizada do setup | PR #40 implementa estimativas; aceitação visual e validação física pendentes: consentimento para leitura, lista única GPU e CPU/RAM, modo de execução e desempenho estimado explícitos |
| NVIDIA API | Revalidar consentimento por mensagem, chave protegida, erros de autenticação e política de custo zero; chamada real só com autorização e condição gratuita confirmada |
| Persistência/recuperação | Revalidar configuração, chave e estado após reinício da candidata; tratar serviço parado e volume indisponível sem perda de dados |
| Proteção do desktop | Testes de bloqueio simulados e ensaio físico limitado conforme funcionalidades incluídas; não prometer fluidez ou suporte universal |
| Release | Matriz SO/driver/GPU/runtime, limitações e notas da versão; aprovação do responsável antes de publicar tag/artefatos |

### Próxima ampliação do catálogo

O usuário escolheu uma única lista com opções GPU e CPU/RAM e indicação de desempenho esperado. A PR #40 acrescenta estimativas de RAM/VRAM com reservas, mapeamento explícito e consentimento por consulta. Ainda não comprova execução integral GPU/CPU nem desempenho; a aceitação visual e validações físicas continuam pendentes.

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

The requested permission-based hardware catalog now has heuristic implementation in PR #40; browser and physical validation remain pending. The user chose one list covering GPU and CPU/RAM with expected performance. The estimates and runtime labels do not prove full GPU/CPU execution.

The catalog extension must specify informed local setup-read consent; separate download/inference authorization; available RAM/VRAM and desktop reserves; trustworthy runtime/backend mapping; context assumptions; unknown status for missing data; GPU/CPU/hybrid execution modes and limitations; qualitative estimates rather than fabricated throughput. Validated status and tokens/s require authorized measurements on the specific model/runtime/setup. Test no-GPU setups, insufficient memory, multiple GPUs, stopped runtimes, denied consent and unavailable telemetry. Record candidate revision, environment, action and limitations without private prompts or credentials.
