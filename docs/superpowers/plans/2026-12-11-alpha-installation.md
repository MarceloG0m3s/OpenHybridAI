# Alpha Installation Implementation Plan

> Implementation performed directly in this session under the owner's approved PR #39 scope.

**Goal:** Verify the installed Linux package and document the alpha acceptance boundary.
**Architecture:** Use the existing setuptools wheel and a disposable venv. Exercise real installed CLI/API/assets with isolated temporary configuration and no hardware inference. Add a separate Ubuntu CI job.
**Tech stack:** Python standard library, venv, pip/setuptools, GitHub Actions.
**Scope:** Owner-approved Linux/Bazzite alpha; Windows follows later. Expanded consent-based GPU/CPU catalog analysis is recorded as a remaining acceptance requirement, not claimed as implemented here.

## Tasks

- [x] Add `scripts/check_installed.py`: reject checkout imports, check CLI version and packaged assets, serve HTTP assets, restart with state preserved and uninstall while retaining user data.
- [x] Add CI installed-package matrix for Python 3.11–3.13 on Ubuntu, independent of unit tests.
- [x] Document build/install/start/upgrade/remove procedures, including separately started Ollama and preservation of existing configuration.
- [x] Add alpha acceptance checklist distinguishing reference evidence from candidate validation; record the requested GPU/CPU catalog behavior and permission boundaries.
- [x] Execute local wheel installation smoke test; review diff and syntax.
- [ ] Verify remote CI and open the PR for review. Manual owner acceptance of the installed candidate remains pending.

## Review focus

No import through PYTHONPATH; complete installed static assets; no use of live keys or model endpoints; persistence across restart; uninstall preserving data. Hardware/driver installation and resource stress are outside this test.

## Português

Plano executado diretamente conforme escopo aprovado da PR #39: validar wheel instalado em ambiente descartável, CLI e assets, API/reinício, preservação de dados na remoção; adicionar CI Ubuntu e guias bilíngues. Primeira alfa Linux/Bazzite, Windows posterior. A análise autorizada ampliada GPU/CPU do catálogo permanece requisito de aceitação a implementar. A verificação local não substitui aceitação manual da candidata nem validação física de hardware.
