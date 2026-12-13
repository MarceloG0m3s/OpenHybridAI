# Conversation-first implementation plan / Plano de entrada pela conversa

Goal / Objetivo: implement the owner-approved pre-alpha PR #41: open in Conversation with explicit local/online selection / implementar a entrada aprovada em Conversa com escolha local ou online.

Architecture / Arquitetura: retain vanilla HTML/CSS/JS and existing APIs. Page-memory destination choice gates submission; online still confirms every message. Preserve explicit hash links. No changes to provider policy, billing or backend / manter APIs e tecnologias existentes, escolha apenas em memória e confirmação online por mensagem; preservar links diretos.

- [x] Add executable JS behavior tests for initial view, no send before choice, filtered local/online models, unavailable setup guidance, refresh without destination changes, cancelled online consent and duplicate-send protection.
- [x] Update index.html, app.css and app.js: greeting, destination buttons, setup links, guarded submission and chat default.
- [x] Run focused tests, full suite and syntax checks; update bilingual GUI docs and roadmap.
- [ ] Publish PR #41 without merging; offer browser validation.

Review focus / Foco: no key configured; no local runtime; refresh during inference; chosen model disappears; cancelled online confirmation. Never send automatically or silently fall back / nunca enviar automaticamente nem mudar o destino silenciosamente.

Validation / Validação: full suite 399 tests passed; after adding the online-failure regression, 36 focused tests passed (total suite now 400 tests). JavaScript syntax and diff clean. Browser visual acceptance pending; no browser executable installed / suíte com 399 testes passou; após regressão de falha online, 36 testes focados passaram (total agora 400). Aceitação visual pendente.
