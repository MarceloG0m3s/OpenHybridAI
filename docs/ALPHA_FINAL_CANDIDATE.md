# Final alpha candidate / Candidata final da alfa

## Português

Preparação da PR #45 em 14/12/2026. **Não publicada.** Base funcional: `5d6c31bea8984efbcb7e484dee22bc47bfe43685` (PR #44 integrada). Esta PR consolida documentação e validação, sem alterar comportamento da aplicação. O manifesto dos artefatos identifica o commit exato usado na construção.

### Matriz de referência observada

| Componente | Versão/configuração |
|---|---|
| Sistema | Bazzite 45.20261207 (Silverblue), x86_64 |
| Kernel / desktop | 7.3.6-ogc4.1.fc45.x86_64 / GNOME Shell 51.1 |
| Python de validação | CPython 3.12.16 isolado; CI Ubuntu 3.11–3.13 |
| NVIDIA | GeForce RTX 2060, 6 GiB, driver 620.85.02, PCI 2b:00.0 |
| AMD | Família Navi 21, PCI ID 1002:73bf, amdgpu, PCI 06:00.0; estação identificada pelo responsável como RX 6800 |
| Runtime | Ollama 0.40.19; serviços AMD e NVIDIA separados |

A matriz registra a estação observada, não uma lista de hardware universalmente suportado. O nome de família PCI sozinho não determina o modelo comercial AMD. Não é teste de regressão entre versões de drivers.

### Condições para publicar

- Revisar os hashes e resultados do pacote abaixo, integrar a PR e conferir o código empacotado contra o commit escolhido para tag.
- Medição física da fluidez **adiada pelo responsável** nesta sessão; coletor não executado.
- Reboot completo do Bazzite **não executado**; precisa de sessão coordenada. Usar a abertura manual documentada, sem presumir autostart.
- Instalação por iniciante e outras máquinas não foram validadas.
- Publicação requer decisão explícita sobre essas pendências e aprovação final. Não há tag/release gerada aqui.

## English

PR #45 preparation on 2026-12-14, **unreleased**. Functional base is merged PR #44 at the commit above; this PR changes documentation/validation only. The artifact manifest records the exact build commit. Reference: Bazzite 45.20261207 x86_64, kernel 7.3.6-ogc4.1.fc45.x86_64, GNOME 51.1, isolated CPython 3.12.16; NVIDIA RTX 2060 6 GiB driver 620.85.02 at PCI 2b:00.0; AMD Navi21 PCI ID 1002:73bf/amdgpu at 06:00.0 (owner identifies RX6800); separate Ollama 0.40.19 services. PCI family naming alone does not identify an exact AMD retail model. No universal compatibility or driver regression claim.

Before publication: review artifact hashes/tests, merge PR and compare packaged source to tag candidate. Physical responsiveness was explicitly deferred by the owner; collector not run. Full OS reboot not performed; arrange manual-start acceptance separately. Novice installation/other machines unvalidated. Explicit acceptance of remaining limits and release approval are required; no tag/release created.


## Artifact and verification / Artefato e verificações

- Build commit / Commit de construção: `164d725fa9c27eaaf72fff5808d12c7020810b7b`.
- File / Arquivo: `openhybridai-0.1.0a0-py3-none-any.whl` (129570 bytes).
- SHA-256: `0f00cf6f6ee5e4842d64fac8c98f4bf13d2269b13742d9852c438272eedd9797`.
- [Manifest / Manifesto](releases/alpha-candidate/candidate-manifest.json), [checksums / hashes](releases/alpha-candidate/SHA256SUMS), [local results / resultados locais](releases/alpha-candidate/local-check.json).
- Local artifact directory / Pasta local dos artefatos: `outputs/pr45-alpha-candidate` in the task workspace / no workspace da tarefa. The wheel is not committed to Git / O wheel não foi adicionado ao Git.

**Results:** 413 tests passed with Python 3.12.16 and Node available; installed CLI, GUI assets, API restart, local reinstall, credential permissions and data-preserving uninstall passed using this exact wheel in a disposable environment. ZIP integrity passed and all 37 packaged application files matched the source checkout byte-for-byte. SHA256SUMS verified from the artifact directory. Source/tests/package metadata unchanged from the merged functional base. Build used setuptools 84.2.1, wheel 0.48.0 and pip 26.3; the pre-existing license-metadata deprecation warning is nonblocking. This does not assert byte-reproducibility across other build times/tools.

**Resultados:** 413 testes passaram; CLI, assets da interface, reinício da API, reinstalação local, permissões da credencial e remoção preservando dados passaram usando exatamente esse wheel em ambiente descartável. Integridade ZIP e correspondência byte a byte dos 37 arquivos da aplicação conferidas. Hashes verificados na pasta dos artefatos. Código, testes e metadados do pacote não mudaram em relação à base integrada. O aviso preexistente de depreciação da metadata de licença não bloqueou a construção. Não se presume reprodução byte a byte em outros ambientes/horários de construção.

Live local checks used a temporary configuration and the two existing Ollama services: health, runtime inventory, system and resources returned HTTP 200; AMD/NVIDIA were available. Unconfirmed analysis/download/NVIDIA calls returned 403; confirmed local hardware analysis returned 200. Temporary config remained unchanged. No inference, model download, confirmed cloud request or real credential access was performed in this stage; prior inference/online/download evidence remains in PRs #42–#44.

As verificações locais usaram configuração temporária e os dois Ollamas existentes: saúde, inventário, sistema e recursos retornaram HTTP 200; AMD/NVIDIA disponíveis. Análise/download/NVIDIA sem confirmação retornaram 403; análise local confirmada retornou 200. Configuração temporária preservada. Esta etapa não executou inferência, download, envio confirmado à nuvem nem leu a chave real; evidências anteriores estão nas PRs #42–#44.

Later documentation-only commits record these results without rebuilding the tested wheel. Before tagging, compare `src/`, `pyproject.toml` and `README.md` against the build commit and verify the artifact hash. If packaged inputs change, rebuild and repeat the installed checks. Publish only after owner approval; GitHub-generated source archives will correspond to the tag, not necessarily to the earlier documentation snapshot used for this wheel.

Commits posteriores apenas de documentação registram estes resultados sem reconstruir o wheel testado. Antes da tag, compare `src/`, `pyproject.toml` e `README.md` com o commit de construção e confira o hash. Mudanças nas entradas do pacote exigem nova construção e verificação instalada. Publique somente após aprovação; arquivos de código gerados pelo GitHub correspondem à tag, não necessariamente à documentação anterior usada nesta construção.
