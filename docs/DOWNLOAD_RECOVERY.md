# Ollama startup recovery / Recuperação na inicialização do Ollama

## Português

Correção Linux experimental para o `EOF` observado na PR #43 com Ollama 0.40.19. O módulo `openhybridai.download_recovery` verifica os metadados de downloads parciais **antes de iniciar o runtime**. Grupos inválidos ou incompletos são movidos para `.openhybridai-recovery/` no próprio diretório de modelos, com manifesto. Nenhum arquivo é apagado. Modelos completos e grupos parciais válidos permanecem intactos.

### Instalação e uso

Instale o wheel que contém esta correção em um ambiente Python persistente. Configure um drop-in do serviço systemd do usuário, adaptando os caminhos absolutos e a porta ao mapeamento real do contêiner:

```ini
# ~/.config/systemd/user/SEU-RUNTIME.service.d/20-download-recovery.conf
[Service]
ExecStartPre=/CAMINHO/venv/bin/python -I -m openhybridai.download_recovery --models-dir /CAMINHO/modelos --runtime-url http://127.0.0.1:11435
```

Não coloque uma linha `ExecStartPre=` vazia: ela apagaria as verificações já existentes. Execute `systemctl --user daemon-reload`. No próximo início do serviço, a verificação ocorre antes do Ollama. Se o download já falhou, aguarde o fim das operações, reinicie esse runtime e solicite novamente o download no catálogo, com confirmação. A integração é opt-in; instalar apenas o wheel não altera serviços.

**Pré-requisito:** o diretório pertence exclusivamente a esse runtime, sem outro processo ou contêiner usando os mesmos modelos. A porta deve ser a porta publicada desse runtime. Uma conexão recusada é uma proteção adicional, não uma prova de exclusividade do armazenamento. Não execute o utilitário manualmente enquanto um processo usa a pasta. Não configure `ExecStartPre` com prefixo `-`, que ignoraria falhas.

O utilitário recusa runtime acessível, conexão inconclusiva, links simbólicos nos arquivos envolvidos e arquivos com múltiplos links físicos. Usa trava para evitar duas recuperações simultâneas. Se a verificação falhar, o serviço permanece parado para inspeção; não remove arquivos para forçar a inicialização.

### Limites

- A recuperação de metadados corrompidos exige **novo download**; não preserva o progresso desse grupo. Parciais válidos ficam disponíveis para a retomada normal do Ollama.
- Não há reparo enquanto o runtime está ativo nem repetição automática de jobs. A autorização do modelo continua ocorrendo apenas após o download completo.
- Não altera chaves, permissões de nuvem, drivers, modelos completos ou outros runtimes. Não habilita inicialização automática no login.
- A quarentena ocupa espaço e não tem limpeza automática. Não restaure metadados corrompidos ao diretório `blobs`.
- Formato de arquivos Ollama é dependente da versão; outras versões precisam de validação. Windows e diretórios compartilhados não são suportados por este utilitário.

Para desfazer a integração, remova somente o drop-in criado para ela e execute `systemctl --user daemon-reload`. Preserve os diretórios de modelos e quarentena. Não remova o ambiente Python enquanto algum serviço ainda o referencia.

## English

Experimental Linux startup correction for the Ollama 0.40.19 EOF observed in PR #43. `openhybridai.download_recovery` validates partial-download metadata before the runtime starts. Invalid/incomplete groups are renamed into `.openhybridai-recovery/` inside the model store, with a manifest. No files are deleted; completed models and valid partial groups are preserved.

Install the corrected wheel in a persistent Python environment, then add the user-systemd drop-in shown above with actual absolute paths and the mapped loopback port. Keep existing startup checks: do not clear `ExecStartPre` or prefix the helper command with `-`. Reload user systemd. After a failed download, wait for current operations to finish, restart that runtime, then explicitly retry in the catalog. Installing the wheel alone does not modify services.

The store must have exactly one runtime owner, with no other process sharing it. A refused loopback connection is an additional safeguard, not proof of exclusive filesystem ownership. The helper refuses reachable/uncertain endpoints, relevant symlinks and multiply linked files; an advisory lock excludes concurrent helpers. Failure prevents runtime startup for inspection.

Corrupt metadata requires a **fresh download**, not byte-level resume. Healthy partials remain available for Ollama's normal resume. There is no live-runtime repair, automatic job retry, model authorization or download in this helper. Existing completion-only authorization remains unchanged. Quarantine consumes disk space and has no automatic retention cleanup. Other Ollama versions require validation; Windows/shared stores are unsupported. No keys, cloud permissions, drivers or login autostart are changed.

Rollback: remove only this integration's drop-in, reload user systemd, and preserve model/quarantine directories. Keep the Python environment while any service references it.

## Validation / Validação — 2026-12-14

Bazzite reference workstation, Python 3.12.16, installed wheel, Ollama 0.40.19. An isolated CPU-only container on port 11436 used a disposable model directory, separate from all existing models. The fixture reproduced the PR #43 corruption: sparse partial layer of 1,359,279,776 bytes and an empty `-partial-0` metadata file for Qwen3 1.7B.

1. Without the hook, `/api/pull` returned `EOF`.
2. After stopping the test runtime and adding `ExecStartPre`, startup quarantined exactly one group without manual file moves.
3. A confirmed download through the installed OpenHybridAI API completed and persisted model authorization.
4. The disposable service, container and model store were removed after the test; existing user models were not part of that fixture.
5. The helper was then installed for the reference AMD and NVIDIA services. Both started, each reporting zero invalid groups. Model inventories and blob filenames remained unchanged: AMD Bolt, Qwen3 4B and Qwen3 1.7B; NVIDIA Qwen3 4B. No inference was requested in this validation.

Na estação Bazzite, com Python 3.12.16, wheel instalado e Ollama 0.40.19, um contêiner isolado sem GPU reproduziu o `EOF` usando uma camada parcial esparsa e metadado vazio. A reinicialização com o hook colocou um grupo em quarentena automaticamente. Um download confirmado pela API do aplicativo terminou e persistiu a autorização. O ambiente descartável foi removido. Nos serviços reais AMD/NVIDIA, a verificação encontrou zero grupos inválidos; inventário e nomes dos blobs foram preservados. Este teste reproduz a corrupção observada; a interrupção física original está documentada na PR #43. Não mede retomada dos bytes, desempenho de inferência ou resistência a queda de energia.

Reference installation / Instalação de referência:

- Helper: `~/.local/share/openhybridai/download-recovery-venv/bin/python` (isolated Python 3.12 environment).
- AMD store: `/var/mnt/openhybridai/models/ollama-amd`, port 11435.
- NVIDIA store: `/var/mnt/openhybridai/models/ollama`, port 11434.
- Drop-ins: `~/.config/systemd/user/openhybridai-ollama-{amd,nvidia}.service.d/20-download-recovery.conf`.

Do not reuse these paths blindly on another machine. / Não reutilize esses caminhos sem conferir o mapeamento em outra máquina.

Automated checks / Verificações automatizadas:

- `PYTHONPATH=src python -m unittest discover -s tests`: **413 passed**, including 13 recovery tests (Python 3.12.16; Node available for UI tests).
- `python -m compileall -q src tests`: passed / passou.
- Disposable installed-wheel check: CLI, assets, API restart, reinstall, credential permissions and data-preserving uninstall passed / verificação do pacote instalado passou.
- The first full run used a broken local Node wrapper (17 errors, 18 skipped); rerunning with the packaged Node executable completed all 413 tests without skips. / A primeira execução usou um wrapper Node local defeituoso; a repetição com o executável funcional passou sem testes ignorados.
