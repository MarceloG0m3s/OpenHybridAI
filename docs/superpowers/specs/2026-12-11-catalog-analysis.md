# Consented catalog analysis / Análise autorizada do catálogo

## English

Owner-approved PR #40: local setup analysis after explicit consent, one curated list containing GPU and CPU/RAM options, qualitative performance estimates. No Windows support, automatic inference, model download, driver changes or benchmark is added by analysis.

Design: inventory-only catalog GET; a same-origin JSON POST with exactly `confirmed: true` collects one discovery/resource snapshot. A pure estimator distinguishes total memory capacity from current pressure, with desktop reserves and explicit runtime PCI mapping. Unknown data and duplicate mappings remain unknown. CPU estimation requires CPU identity/cores and memory; GPU estimation additionally requires a unique mapped device/driver and telemetry. Estimates cannot prove backend support or control CPU/GPU placement. Measured throughput is deliberately absent.

The browser confirms each action and stores results only in page memory. Clear, refresh and reload discard results; request generations prevent late-response restoration. Opening Hardware explicitly retains that existing diagnostic path; background Desktop Guard monitoring is independent. This feature's consent is not an OS-wide hardware access permission.

Validation: unit coverage for fit vs pressure, no GPU, unavailable/malformed readings, mapping mismatch/duplicates, no private inventory fields, denied/malformed/foreign-origin consent, GET without collection, shared snapshot, page clear and late response. Local API verification confirmed inventory-only GET, HTTP 403 for refusal and HTTP 200 for an authorized real snapshot, without inference/download. Physical fit/throughput and browser acceptance remain pending.

## Português

Escopo aprovado da PR #40: análise local após consentimento explícito, catálogo único com opções GPU e CPU/RAM e estimativas qualitativas de desempenho. A análise não adiciona suporte Windows, inferência automática, download, alterações de driver ou benchmark.

Desenho: GET do catálogo limitado a inventário; POST JSON da mesma origem, somente com `confirmed: true`, coleta uma leitura de inventário/recursos. Estimador puro separa capacidade total de pressão atual, usa reservas do desktop e mapeamento PCI explícito. Dados desconhecidos ou duplicados não viram recomendações. CPU exige identidade/núcleos e memória; GPU exige também dispositivo/driver e telemetria únicos. Estimativa não comprova backend nem controla alocação CPU/GPU. Não há tokens/s medidos presumidos.

O navegador confirma cada ação e mantém resultados apenas na página. Limpar, atualizar e recarregar descartam leituras; respostas antigas não restauram resultados limpos. Abrir Hardware explicitamente mantém o diagnóstico existente; monitoramento Desktop Guard é independente. O consentimento deste recurso não é permissão global de acesso a hardware do sistema operacional.

Validação cobre capacidade/pressão, ausência de GPU, leituras inválidas, mapeamento incorreto/duplicado, privacidade, consentimento recusado/malformado/origem externa, GET sem coleta, snapshot único, limpeza e resposta tardia. Consulta real local confirmou GET sem análise, HTTP 403 para recusa e HTTP 200 para snapshot autorizado, sem inferência/download. Compatibilidade física, desempenho medido e aceitação visual permanecem pendentes.
