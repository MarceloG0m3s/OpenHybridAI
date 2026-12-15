# Linux installation preview / Prévia de instalação Linux

[Windows experimental · instalação e limites / installation and limits](WINDOWS.md)

## English

This guide prepares the Linux/Bazzite alpha candidate from source; it does not announce a released alpha or a graphical installer. Windows is scheduled for the following version. Reference hardware support is limited to combinations actually validated; installing the package does not install Ollama, models or GPU drivers.

### Prerequisites and build

Use Python 3.11–3.13 with pip and venv available, Git, and a writable user home. On Bazzite, use a Python environment already available on your host or development container; this guide does not modify the immutable OS. If running inside a container, its loopback, hardware visibility and mounted paths may differ from the host. Install and configure a trusted local Ollama runtime separately. Internet is needed to obtain build tools; model downloads require separate confirmation.

From the repository root, build in an isolated environment:

```bash
python3 -m venv .venv-build
.venv-build/bin/python -m pip install 'setuptools>=68' wheel
.venv-build/bin/python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
python3 -m venv "$HOME/.local/share/openhybridai/app-venv"
"$HOME/.local/share/openhybridai/app-venv/bin/python" -m pip install --no-deps dist/openhybridai-0.1.0a0-py3-none-any.whl
```

The packaging version `0.1.0a0` corresponds to the CLI display `0.1.0-alpha`. The name does not establish release acceptance. Building a wheel for this preview does not publish it to a registry.

### Configuration and startup

Default config: `~/.config/openhybridai/config.json`; state: `~/.local/state/openhybridai`; assets: `~/.local/share/openhybridai/assets`. XDG variables and `OPENHYBRIDAI_*` overrides take precedence. Preserve your existing configuration. For a new installation, create a config file only after choosing the local endpoint and explicit model allowlist; examples are in [MVP scope](MVP_SCOPE.md). Empty allowlists prevent inference until models are explicitly authorized. The catalog recognizes configured runtime names, including `default`. GPU and CPU/RAM memory estimates require explicit setup-analysis consent; they do not validate backend support or force an execution mode.

If you already use a trusted storage environment file, load it before every startup. For the existing Bazzite reference configuration only:

```bash
. "$HOME/.config/openhybridai/storage.env"
```

Do not copy somebody else's volume UUIDs, PCI mappings or filesystem paths. The default home installation needs no external disk. Custom volumes require the storage checks described in the MVP scope.

```bash
"$HOME/.local/share/openhybridai/app-venv/bin/openhybridai" storage status
"$HOME/.local/share/openhybridai/app-venv/bin/openhybridai" serve --port 8765
```

Keep that terminal open and visit `http://127.0.0.1:8765/#diagnostics` in a normal browser. Use another free port if needed. Stop with Ctrl+C. No `PYTHONPATH=src` is required.

Starting OpenHybridAI does not start Ollama. On the reference workstation, if these existing services were previously configured:

```bash
systemctl --user start openhybridai-ollama-amd.service openhybridai-ollama-nvidia.service
```

On another machine, use that installation's documented Ollama startup method. Do not create services with these names merely by copying the command. Refresh status after services finish starting. An accessible model inventory is not proof of successful GPU inference. Test one authorized local model before moving to larger workloads. Low RAM/VRAM or high swap can block inference; free resources rather than disabling protection. NVIDIA key setup remains optional and is available through Settings → Connect NVIDIA online AI; no key is needed for installation tests.

### Upgrade and remove

Stop the API before upgrading. Retain a copy of configuration and the stopped SQLite state database in a private backup location; treat the NVIDIA key file as a secret. Build the intended revision, then install its wheel into the same environment with `pip install --upgrade --force-reinstall --no-deps /path/to/the-built-wheel.whl`. A force reinstall is needed while development revisions share the same package version. Confirm storage environment and restart. This is a manual workflow, not an automatic migration or backup service.

To remove only the application package:

```bash
"$HOME/.local/share/openhybridai/app-venv/bin/python" -m pip uninstall openhybridai
```

Config, state, keys, model assets and external Ollama installations are retained. This command does not stop running processes; stop the API first. Do not remove data directories to uninstall the package.

### Reproduce the package check

Use a **disposable** venv because the final step uninstalls the package from that venv:

```bash
python3 -m venv .venv-package
.venv-package/bin/python -m pip install --no-deps dist/openhybridai-0.1.0a0-py3-none-any.whl
.venv-package/bin/python -I scripts/check_installed.py --upgrade-wheel dist/openhybridai-0.1.0a0-py3-none-any.whl
```

The check rejects source-tree imports, runs the installed CLI from a temporary directory, starts the loopback API twice with temporary configuration, checks packaged GUI/probe assets, and verifies that uninstall preserves temporary config/state/assets. It creates a temporary directory inside the user's home for the default storage policy, then removes that directory. It makes no model/cloud requests and does not use existing credentials. Success is not a hardware or full user-installation acceptance test.

## Português

Este guia prepara a candidata alfa Linux/Bazzite a partir do código; não anuncia uma alfa publicada nem um instalador gráfico. Windows fica para a versão seguinte. O suporte a hardware se limita às combinações validadas. Instalar o pacote não instala Ollama, modelos ou drivers.

### Pré-requisitos e instalação

Tenha Python 3.11–3.13 com pip/venv, Git e diretório pessoal gravável. Na Bazzite, use um ambiente Python já disponível no host ou contêiner de desenvolvimento, sem modificar o sistema imutável. Dentro de contêiner, loopback, visibilidade das GPUs e caminhos podem diferir do host. Configure um Ollama local confiável separadamente.

Execute os comandos de **Prerequisites and build** na raiz do repositório. Eles criam ambiente de construção isolado, geram o wheel e o instalam em `~/.local/share/openhybridai/app-venv`. A obtenção das ferramentas de construção usa internet. `0.1.0a0` é a versão do pacote; a CLI mostra `0.1.0-alpha`. Esse nome não significa que a release foi aprovada ou publicada.

### Configuração e uso

Os padrões são `~/.config/openhybridai/config.json`, `~/.local/state/openhybridai` e `~/.local/share/openhybridai/assets`. Variáveis XDG e `OPENHYBRIDAI_*` podem alterá-los. Preserve configurações existentes. Em instalação nova, crie a configuração após escolher endpoint local e modelos explicitamente autorizados, seguindo [escopo do MVP](MVP_SCOPE.md). Uma lista autorizada vazia bloqueia inferência. O catálogo reconhece os nomes dos runtimes configurados, inclusive `default`. Estimativas de memória GPU e CPU/RAM exigem consentimento para análise; não validam backend nem forçam modo de execução.

Se já usa `~/.config/openhybridai/storage.env`, carregue esse arquivo confiável antes de iniciar, conforme o exemplo acima. Não copie UUIDs, endereços PCI ou caminhos de outra máquina. A instalação padrão no diretório pessoal não exige disco externo; volumes personalizados seguem as verificações do Storage Guard.

Execute os comandos `storage status` e `serve` acima. Mantenha o terminal aberto, acesse `http://127.0.0.1:8765/#diagnostics` no navegador e use Ctrl+C para encerrar. Escolha outra porta livre se necessário. O pacote instalado dispensa `PYTHONPATH=src`.

Iniciar a API não inicia Ollama. Na estação de referência, o comando `systemctl --user start` acima inicia os dois serviços já configurados; em outra máquina, siga o método de inicialização daquela instalação Ollama. Não pressuponha que esses serviços existam. Após a inicialização, atualize o status. Inventário disponível não comprova inferência na GPU. Teste um modelo autorizado antes de cargas maiores. Falta de RAM/VRAM ou swap ocupada pode bloquear execução: libere recursos. A chave NVIDIA é opcional, cadastrada em Configurações → Conectar uma IA online da NVIDIA, e não é usada na validação de instalação.

### Atualização e remoção

Pare a API, preserve cópia privada das configurações e do SQLite parado e proteja o arquivo da chave NVIDIA. Construa a revisão desejada e execute `pip install --upgrade --force-reinstall --no-deps /caminho/do/pacote.whl` com o Python do ambiente instalado. Durante o desenvolvimento, revisões compartilham a versão, exigindo reinstalação forçada. Recarregue o ambiente de armazenamento e reinicie. O procedimento é manual; não há migração nem backup automático.

Para remover apenas a aplicação, use o comando `pip uninstall openhybridai` acima, após parar a API. Configurações, estado, chaves, modelos e instalações externas do Ollama permanecem. Não apague os diretórios de dados para desinstalar.

### Verificação reproduzível

Os comandos de **Reproduce the package check** devem usar ambiente **descartável**: o teste desinstala o pacote desse ambiente ao terminar. Ele recusa importações do checkout, confere CLI e arquivos do pacote, sobe a API duas vezes com configuração temporária e verifica preservação de configuração/estado/assets após remoção. Os dados de teste ficam temporariamente sob o diretório pessoal e são limpos ao final. Nenhuma inferência, download de modelo, chamada de nuvem ou chave existente é usada. Passar nesse teste não valida hardware nem todos os passos manuais de instalação.

### Start again after closing the session / Abrir novamente após fechar a sessão

Closing the terminal or restarting the machine can stop the development preview. Start your configured Ollama services, load your trusted storage environment, then run the **installed** `openhybridai serve` command above and keep its terminal open. Open the root URL for Conversation; choose local or online. This guide does not enable login autostart or install system services. If local models are missing, first check the Ollama service and refresh status.

Fechar o terminal ou reiniciar o computador pode encerrar a prévia. Inicie seus serviços Ollama configurados, carregue o ambiente de armazenamento confiável e execute o comando **instalado** `openhybridai serve` acima, mantendo o terminal aberto. Abra o endereço inicial para entrar em Conversa e escolha local ou online. Este guia não ativa inicialização no login nem instala serviços do sistema. Se faltarem modelos locais, confira primeiro o serviço Ollama e atualize o status.

The optional `--upgrade-wheel` check reinstalls the supplied local wheel without network/dependencies between API starts, verifies configuration, SQLite data, assets and a fictitious credential with private permissions, then uninstalls only the disposable package. It validates same-version reinstall, not migration from every historic release.

A opção `--upgrade-wheel` reinstala o pacote local sem rede/dependências entre as inicializações da API, verifica configuração, dados SQLite, arquivos e uma credencial fictícia com permissões privadas e depois remove apenas o pacote descartável. Valida reinstalação da mesma versão, não migração de todas as versões históricas.


## Prepared wheel / Wheel preparado

For PR #45 candidate provenance, checksums and pending acceptance, see [final candidate](ALPHA_FINAL_CANDIDATE.md). Until publication there is no public release asset URL. With the candidate wheel, `candidate-manifest.json`, `local-check.json` and `SHA256SUMS` in the same directory, run `sha256sum -c SHA256SUMS` from that directory, then install using the isolated environment described above. Install **that verified wheel**, not an unrelated rebuild. A checksum detects corruption; it does not establish publisher identity. [Manual startup after reboot](ALPHA_REBOOT.md) was verified on Bazzite.

Consulte [candidata final](ALPHA_FINAL_CANDIDATE.md) para origem, hashes e pendências da PR #45. Antes da publicação não há URL pública de artefatos. Com o wheel, `candidate-manifest.json`, `local-check.json` e `SHA256SUMS` na mesma pasta, execute `sha256sum -c SHA256SUMS` dentro dessa pasta e instale **esse arquivo verificado** no ambiente isolado descrito acima. O hash detecta corrupção; não comprova a identidade de quem publicou. A [abertura manual após reboot](ALPHA_REBOOT.md) foi verificada no Bazzite.

### Optional download recovery / Recuperação opcional de download

The wheel includes the [offline startup helper](DOWNLOAD_RECOVERY.md), but installing it does not configure service hooks. Follow that guide for a single-owner Linux Ollama store. Use a dedicated persistent environment for the helper. Before uninstalling an environment referenced by `ExecStartPre`, remove only its recovery drop-in and reload user systemd; otherwise runtime startup will fail. Preserve model and quarantine directories.

O wheel contém o [recuperador offline](DOWNLOAD_RECOVERY.md), mas instalá-lo não configura serviços. Siga o guia para um diretório Linux exclusivo de um Ollama. Use ambiente persistente separado para o recuperador. Antes de remover um ambiente referenciado em `ExecStartPre`, remova somente seu drop-in de recuperação e recarregue o systemd do usuário; caso contrário o runtime não iniciará. Preserve modelos e quarentena.

## Instalador Linux por usuário / Per-user Linux installer

Para a alfa publicada, baixe o arquivo scripts/install-linux.sh desta revisão e execute `bash scripts/install-linux.sh` na raiz do projeto. O script procura o wheel ao lado dele ou baixa do GitHub e verifica o SHA-256. A versão empacotada Instalar-OpenHybridAI.sh já inclui o wheel e funciona offline com Python 3.11–3.13, venv e pip. Execute sem sudo. Procure OpenHybridAI no menu. O atalho inicia a API local na primeira porta disponível entre 8765 e 8775, reaproveita a sessão e abre a conversa. Fechar a aba mantém a API até o encerramento do processo ou da sessão. Sem início automático no login.

O atalho carrega o arquivo de shell confiável ~/.config/openhybridai/storage.env se existir. Com Zenity, oferece iniciar serviços AMD/NVIDIA da instalação de referência quando detectados e indisponíveis. Em outras instalações, inicie o Ollama separadamente. Modelos, drivers e chaves não estão incluídos. Para remover, encerre o processo launcher.py desta instalação e remova apenas o atalho openhybridai.desktop em ~/.local/share/applications (ou XDG_DATA_HOME/applications) e a pasta ~/.local/share/openhybridai/linux-alpha. Preserve os demais diretórios.

Run `bash scripts/install-linux.sh` from this checkout without sudo. It verifies the pinned alpha wheel from the script directory or GitHub. The self-contained variant includes the wheel. Both require Python 3.11–3.13 with venv and pip. The menu entry starts or reuses a loopback session on ports 8765–8775 and opens chat. Closing a tab leaves the API running. No login autostart. Only use a trusted storage.env as it runs as shell code. Zenity can offer to start existing reference Quadlets. Other Ollama setups, drivers, credentials and model downloads remain separate. To uninstall, stop this launcher.py process and remove only the desktop entry and linux-alpha directory listed above.

Build offline installer / Gerar instalador offline:

```bash
scripts/bundle-linux.sh dist/openhybridai-0.1.0a0-py3-none-any.whl > Instalar-OpenHybridAI.sh
```

Use the exact published wheel / Use o wheel exato da release.
