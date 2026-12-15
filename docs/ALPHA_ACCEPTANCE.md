# Alpha acceptance / Aceitação da alfa

## Português

Atualizado em 15/12/2026. Alfa experimental Linux/Bazzite com instalação manual. Windows, skills e React/TypeScript ficam para depois.

| Área | Estado e evidência |
|---|---|
| Interface | Aprovada pelo responsável na candidata da PR #42; abre em Conversa com escolha local/online |
| Inferência local | PR #42: pacote instalado respondeu com Qwen3 4B AMD/NVIDIA e Bolt AMD; não é benchmark nem teste de qualidade |
| Catálogo e consentimento | PR #42: análise real autorizada passou; análise/download/nuvem sem consentimento foram recusados |
| Download completo | PR #43: falha não autorizou o modelo; novo download concluído persistiu a autorização |
| Recuperação de download | PR #44: EOF reproduzido em ambiente isolado, quarentena automática antes do início do Ollama e novo download concluído. Integração opcional por serviço; não é retomada exata dos bytes |
| NVIDIA online | PR #43: chamada curta autorizada passou no endpoint então listado como gratuito; não comprova faturamento nem preços futuros |
| Instalação e dados | Verificação de pacote instalado, reinício da API, reinstalação local e remoção preservando dados/chave fictícios: PRs #42/#44; pacote final e resultados em [candidata final](ALPHA_FINAL_CANDIDATE.md) |
| Recuperação do runtime | PR #42: parar AMD tornou inventário indisponível; iniciar restaurou disponibilidade. PR #44: ambos iniciaram com hook e modelos preservados |
| Hardware | Matriz de referência em [candidata final](ALPHA_FINAL_CANDIDATE.md); estimativas do catálogo não garantem compatibilidade, desempenho ou execução integral na GPU |
| Fluidez sob carga | [Ensaio #46](ALPHA_REBOOT.md) completo, sem travadas percebidas |
| Reinício do computador | Abertura manual, configuração, inventário e resposta NVIDIA verificados |
| Instalação por iniciante | Não validada; instalação manual experimental, sem instalador gráfico/autostart |
| Publicação | Pacote, hash e evidências devem ser revisados; depende de aprovação explícita do responsável. Nenhum merge publica a release |

### Para concluir

1. Revisar as [evidências da #46](ALPHA_REBOOT.md) e as limitações da candidata.
2. Comparar as entradas do pacote com a revisão escolhida para a tag e verificar os hashes.
3. Obter aprovação do responsável para publicar os arquivos verificados.


Não expor chaves ou mensagens privadas nos relatórios. Não exigir novos testes pagos. Revalidar condições gratuitas antes de qualquer novo envio NVIDIA. O catálogo reúne estimativas GPU e CPU/RAM mediante consentimento; configurações sem GPU, todos os modelos e outras máquinas permanecem sem validação física ampla.

## English

Updated 2026-12-14 after PRs #43/#44 merged. Scope: experimental Linux/Bazzite alpha on the reference workstation, manual installation. Windows follows later; skills and React/TypeScript remain planned. A package version is not publication or release approval.

| Area | State and evidence |
|---|---|
| UI | Owner accepted PR #42's installed candidate; Conversation opens with local/online choice |
| Local inference | Installed PR #42 candidate answered with AMD/NVIDIA Qwen3 4B and AMD Bolt; not a benchmark/quality test |
| Catalog and consent | PR #42: confirmed real analysis passed; denied analysis/download/cloud requests were refused |
| Download | PR #43: failed job did not authorize a model; completed fresh download persisted authorization |
| Recovery | PR #44: isolated EOF reproduction, automatic pre-start quarantine and completed fresh download. Opt-in per-service integration, not byte-level resume |
| NVIDIA | PR #43: confirmed short call passed on an endpoint then listed as free; no billing/future-pricing guarantee |
| Installation/data | Installed-package API restart, local reinstall and data/fictitious-key-preserving uninstall checked in #42/#44; final package evidence in [candidate report](ALPHA_FINAL_CANDIDATE.md) |
| Runtime | AMD stop/start inventory recovery in #42; both startup hooks preserved existing models in #44 |
| Hardware | Reference matrix in candidate report; catalog estimates do not prove fit, speed or full GPU placement |
| Responsiveness | [Reference run](ALPHA_REBOOT.md) complete, no stalls reported |
| OS reboot | Manual startup, configuration, inventory and NVIDIA response verified |
| Novice installation | Unvalidated; manual experimental installation, no GUI installer/autostart |
| Publication | Final artifacts/evidence and explicit owner approval required; merging does not publish |

Review the #46 evidence and limitations, compare package inputs against the intended tag revision and verify checksums before owner approval. Novice installation and broad hardware coverage remain unvalidated. Verify free-use conditions before any new online call.

## Evidence / Evidências

- [Bazzite installed candidate / Candidata instalada](ALPHA_BAZZITE_VALIDATION.md)
- [Online and interrupted download / Online e interrupção](ALPHA_ONLINE_DOWNLOAD_VALIDATION.md)
- [Startup recovery / Recuperação na inicialização](DOWNLOAD_RECOVERY.md)
- [Final package / Pacote final](ALPHA_FINAL_CANDIDATE.md)
- [Release notes draft / Notas em rascunho](releases/v0.1.0-alpha-draft.md)
