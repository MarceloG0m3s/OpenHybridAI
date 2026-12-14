# Alpha package preparation / Preparação do pacote alfa

**Goal / Objetivo:** Prepare a traceable Linux/Bazzite candidate and consolidate evidence, without publishing. / Preparar candidata rastreável e consolidar evidências, sem publicar.

**Architecture / Arquitetura:** Keep application behavior unchanged. Build the wheel from an identified commit, verify it in an isolated environment and record SHA-256 separately. / Preservar comportamento; construir de commit identificado, verificar isoladamente e registrar SHA-256.

**Stack:** Python 3.12, setuptools, unittest, existing installed-package and desktop collectors.

**Spec / Escopo:** Owner-approved PR #45; docs/ALPHA_ACCEPTANCE.md.

- [ ] Consolidate acceptance, release notes, installation and roadmap in Portuguese/English; preserve historical evidence.
- [ ] Build wheel with source commit provenance; run complete tests and installed lifecycle check; collect current reference versions without secrets.
- [ ] Run feasible local health/consent checks. Desktop collector requires a visible browser and exclusive workload confirmation; OS reboot requires a separate coordinated user action. Record pending checks honestly.
- [ ] Record checksums and results, review diff, push PR and inspect CI. No merge/tag/release or paid requests.

Review focus / Revisão: no-GPU and other hardware remain unvalidated; no automatic services or runtime installation; corrupt download restarts from scratch; quarantine requires disk space; same-version reinstall is not universal migration. / Sem promessa de suporte universal, autostart, retomada exata, limpeza automática ou migração universal.
