# Bazzite candidate evidence / Evidências da candidata Bazzite

## Português

Data: 13/12/2026. Base executável: `2a75db1c7a764702bcb04437856bfb23f7cf1a8f` (PR #41 integrada). A PR #42 altera verificação de pacote, CI e documentação; não altera a aplicação. Pacote instalado: `openhybridai-0.1.0a0-py3-none-any.whl`, SHA-256 `87ef2cebbb209265190910e331dcb929f44d7bca5d4945316d99e82f96f7f4cd`. Não é artefato publicado; uma construção futura pode ter outro hash.

Ambiente: Bazzite 45.20261207, kernel `7.3.6-ogc4.1.fc45.x86_64`, Python **3.12.16** isolado (não o Python 3.15 do sistema). CPU Ryzen 5 3600X, RAM 15,5 GiB; GPUs detectadas AMD `0x73bf` com amdgpu, NVIDIA `0x1f08` com driver nvidia; Ollama 0.40.19. Isso não valida outras combinações de OS/driver/runtime. Telemetria AMD parcial: temperatura, potência e utilização ausentes na leitura; VRAM disponível. NVIDIA também não informou todos os sensores.

### Procedimentos e resultados

- Construção isolada do wheel: passou, com aviso não bloqueante de depreciação da tabela de licença pelo setuptools. Atualização dessa metadata permanece manutenção futura.
- `PYTHONPATH=src python -m unittest discover -s tests` com Python 3.12 e Node disponível: **400 testes passaram**.
- Instalar o wheel em venv descartável e executar `python -I scripts/check_installed.py --upgrade-wheel dist/openhybridai-0.1.0a0-py3-none-any.whl`: passou. Verifica CLI, assets servidos, API fora do checkout, reinício, reinstalação local sem rede, configuração, conteúdo SQLite, arquivo de dados e credencial fictícia/permissões. Remove somente o pacote descartável e confirma que não é mais importável.
- Em outro venv, pacote instalado iniciado com `python -I -m openhybridai serve --port 8771`, diretório de trabalho fora do checkout, configuração de referência preservada. Health, inventário, sistema e recursos: HTTP 200. Reconheceu Qwen3 AMD/NVIDIA e Bolt AMD autorizados.
- POST análise sem consentimento: HTTP 403; com consentimento: HTTP 200. POST download e NVIDIA sem consentimento: HTTP 403. Nenhum download ou envio externo foi iniciado.

### Inferência local e recuperação

Três requisições sequenciais à API **instalada**, com mensagem de teste curta, retornaram HTTP 200 e resposta não vazia:

| Runtime | Modelo | Duração da requisição |
|---|---|---|
| NVIDIA | qwen3:4b-instruct-2507-q4_K_M | 92,23 s |
| AMD | qwen3:4b-instruct-2507-q4_K_M | 9,08 s |
| AMD | nemotron-3.5-bolt:e4b-q4_K_M | 37,56 s |

Esses tempos incluem carregamento/processamento e não constituem benchmark nem tokens/s. Não houve medição padronizada de aquecimento, consumo ou responsividade; não comparar placas a partir desta tabela. O endpoint Ollama NVIDIA informou o Qwen carregado com contexto 4096 e memória de modelo em VRAM durante a consulta; não extrapolar para outros modelos.

Após concluir as inferências, parar o serviço AMD levou o inventário a `unavailable`; religá-lo restaurou `available`. O serviço foi deixado ativo. Nenhuma política de memória foi desativada. Os testes não validam a qualidade semântica das respostas.

### Limites desta evidência

Não é teste de instalação por uma pessoa sem assistência, de autostart, de reinício completo do sistema operacional ou de todas as migrações históricas. Não valida download real interrompido, chamada NVIDIA real atual, condições gratuitas da conta, todos os modelos do catálogo ou responsividade visual sob carga. O teste de reinstalação usa dados fictícios; não remove a instalação nem a chave do usuário.

## English

Date: 2026-12-13. Runtime base: merged PR #41, commit above; PR #42 changes package validation, CI and documentation only. Tested Bazzite 45.20261207/kernel above with isolated CPython 3.12.16, Ryzen 5 3600X, 15.5 GiB RAM and AMD/NVIDIA devices above, Ollama 0.40.19. Telemetry is partial; no claim of support for other environments.

Wheel build, 400 tests, isolated installed CLI/assets/API restart/local reinstall and data/credential-preserving uninstall passed. Installed candidate ran outside the checkout with reference configuration. Local inventory and telemetry responded; denied catalog-analysis/download/cloud consent returned 403, confirmed local analysis returned 200. No external prompt or model download performed.

This does not validate novice installation, login autostart, OS reboot, all historic migrations, live download recovery, current NVIDIA free-use conditions, every catalog model or visual responsiveness under load. Temporary credentials were fictitious. Final publication remains a separate owner-approved step.

Installed API local inference returned HTTP 200/nonempty responses for Qwen NVIDIA (92.23 s), Qwen AMD (9.08 s) and Bolt AMD (37.56 s), sequentially. These are request durations, not throughput benchmarks or comparative GPU measurements. Afterward, stopping AMD produced unavailable inventory and restarting restored available inventory; the service was restored. Memory protection remained enabled. Response quality and desktop responsiveness were not evaluated.
