# Bazzite · 14–15 Dec 2026 / 14–15 dez 2026

[Candidate / Candidata](ALPHA_FINAL_CANDIDATE.md) · [Procedure / Procedimento](DESKTOP_VALIDATION.md)

## Português

Com o pacote instalado da #45, o coletor mediu o Chrome visível em 1920 × 1080 no Bazzite, com Qwen3 4B no runtime NVIDIA. A mediana entre quadros ficou em 6,1 ms nas três fases. O responsável não percebeu travadas. As 59 amostras da proteção estavam atualizadas, sem alertas de pressão. Nenhum lote do navegador foi rejeitado.

O ensaio teve 20 s de referência e 20 s de recuperação. Uma inferência já iniciada prolongou a carga de 45 s previstos para 90,424 s. Não houve eventos de entrada na recuperação. O resultado descreve o navegador nesta execução, sem medir latência física ou garantir fluidez em outras cargas.

O monitor estava conectado à RTX 2060. A configuração anterior indicava a AMD suspensa, impedindo a leitura de sensores. Testamos com mapeamento temporário e depois salvamos a NVIDIA como GPU do desktop, mantendo os dois runtimes separados. Não copie os endereços PCI desta máquina.

Após confirmar a mudança da sessão de boot em 15/12, iniciamos manualmente os dois serviços e a API. O arquivo de configuração manteve o mesmo hash. Interface e saúde retornaram HTTP 200. O inventário e as autorizações permaneceram iguais (AMD com Bolt E4B e Qwen3 1.7B e 4B, NVIDIA com Qwen3 4B). A proteção obteve três leituras saudáveis por placa. O Qwen3 4B no runtime NVIDIA respondeu em 99,06 s com HTTP 200 e texto não vazio. O responsável confirmou a lista no navegador externo. A visualização integrada não foi validada.

## English

The installed #45 candidate ran the visible Chrome probe at 1920 × 1080 on Bazzite with Qwen3 4B on the NVIDIA runtime. Median frame interval was 6.1 ms throughout. The owner reported no stalls. All 59 guard samples were fresh with no pressure alerts or rejected browser batches. Baseline and recovery lasted 20 seconds each. One accepted inference extended the planned 45-second load to 90.424 seconds. No recovery input events were recorded. Browser scheduling cannot establish physical latency or performance under other loads.

The monitor used the RTX 2060. The previous desktop mapping pointed to the suspended AMD device with unavailable sensors. The corrected mapping was tested temporarily, then saved before reboot. Runtime mappings stayed separate. PCI addresses are machine-specific.

On Dec 15 a changed boot ID confirmed reboot. Both services and the API were started manually. Configuration hash, inventory and authorizations matched (AMD Bolt E4B and Qwen3 1.7B/4B, NVIDIA Qwen3 4B). UI and health returned HTTP 200. Each GPU had three healthy guard samples. NVIDIA Qwen3 4B returned nonempty text with HTTP 200 in 99.06 seconds. The owner confirmed the list in an external browser. Embedded preview remains unverified.

| Phase / Fase | Frames / Quadros | p95 (ms) | Input events / Eventos |
|---|---:|---:|---:|
| Baseline / Referência | 2974 | 6.2 | 11 |
| Load / Carga | 14397 | 6.1 | 121 |
| Recovery / Recuperação | 3211 | 6.1 | 0 |

All three #45 checksums matched. Package inputs at `4e0166f` match build `164d725`. Publication awaits owner approval.

Os três hashes da #45 conferem. As entradas do pacote em `4e0166f` correspondem à construção `164d725`. A publicação aguarda aprovação do responsável.
