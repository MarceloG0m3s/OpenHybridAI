# Windows · experimental

## Português

Use esta revisão do código, extraída em pasta gravável. A alfa publicada e seu instalador Linux são anteriores à #49. Requisitos para este teste: Windows com PowerShell, Python 3.11–3.13 com pip e venv, internet para obter ferramentas de construção e Ollama instalado separadamente para inferência local.

Na raiz do projeto, em PowerShell como usuário comum:

```powershell
.\scripts\install-windows.ps1
```

Se necessário, passe o caminho do Python com `-Python 'C:\caminho\python.exe'`. Respeite a política de scripts da máquina. O instalador cria um ambiente em `%LOCALAPPDATA%\OpenHybridAI\app-venv` e o atalho **OpenHybridAI** no menu Iniciar. Feche a sessão anterior antes de reinstalar. Não altera drivers, firewall, serviços ou inicialização do Windows.

1. Inicie o Ollama e abra o atalho. Mantenha a janela do terminal aberta. Se o navegador não abrir, acesse http://127.0.0.1:8765/#chat. Se a porta estiver ocupada, feche a instância anterior.
2. Em Modelos locais, escolha um modelo compatível e confirme o download. A análise de memória é opcional. Para autorizar um modelo já instalado, consulte a configuração Ollama no [escopo do MVP](MVP_SCOPE.md). O padrão é 127.0.0.1 na porta 11434. Não copie caminhos, endereços PCI nem configurações de montagem do Linux.
3. Escreva uma mensagem, escolha Neste computador, selecione o modelo e confirme. Feche com Ctrl+C. Reabra e confira se o modelo autorizado continua disponível.

Configuração padrão em `%USERPROFILE%\.config\openhybridai\config.json`, estado em `%USERPROFILE%\.local\state\openhybridai` e arquivos em `%USERPROFILE%\.local\share\openhybridai\assets`. Use pastas privadas dentro do perfil. Para desinstalar, feche o aplicativo, remova o atalho e apenas o ambiente app-venv criado pelo instalador. Preserve os dados e modelos.

A integração NVIDIA é opcional. No Windows só usa NVIDIA_API_KEY fornecida ao processo. Não há gravação de chave pela interface. Não inclua a chave em scripts nem no histórico do terminal. Confira a gratuidade antes de confirmar cada mensagem.

A leitura de RAM usa a API do Windows. Uso de CPU, swap e telemetria de GPU ficam desconhecidos. Não há validação de aceleração, Desktop Guard por GPU, runtimes gerenciados, recuperação systemd ou volumes Linux no Windows. O teste automatizado usa Ollama simulado. Abertura visual do atalho, inferência real, download e reinício ainda precisam de teste em PC Windows.

## English

Use this writable source checkout with PowerShell and Python 3.11–3.13 including pip and venv. Run the command above as a standard user. Build tools require internet. The published alpha predates this work. The installer creates a per-user virtual environment and Start menu shortcut. Install Ollama separately, start it on loopback port 11434, launch OpenHybridAI and keep its console open. Confirm a catalog download or explicitly authorize an installed model. Select local chat, send a test, stop with Ctrl+C and reopen to check persistence.

Use the profile paths listed above. Close the app before reinstalling. Remove only the shortcut and app-venv to uninstall. Keep configuration, state and models. Windows reads the optional NVIDIA key only from the process environment. Check free access before confirming online use.

Physical RAM uses Windows APIs. CPU usage, swap and GPU telemetry remain unknown. GPU acceleration, GPU guarding, managed runtimes, systemd recovery and Linux mount requirements are outside Windows validation. Automated checks use a simulated Ollama endpoint. Real desktop launch, downloads, inference and reboot remain pending on physical Windows hardware.
