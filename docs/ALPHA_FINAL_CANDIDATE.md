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
