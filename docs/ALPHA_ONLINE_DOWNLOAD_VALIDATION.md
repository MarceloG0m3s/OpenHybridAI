# Online and download recovery / Online e recuperação de download

## Português

Data: 13/12/2026. Testes autorizados após o merge da PR #42 (`4d6e4ae`). Candidata instalada e ambiente descritos em [evidências Bazzite](ALPHA_BAZZITE_VALIDATION.md). Nenhuma chave ou mensagem privada consta neste relatório.

### NVIDIA online

A [página oficial do Nemotron Ultra](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/build) indicava **Free Endpoint Available** e o endereço `https://integrate.api.nvidia.com/v1`. O [FAQ NVIDIA](https://docs.api.nvidia.com/nim/docs/product) descrevia acesso gratuito para prototipagem pelo programa de desenvolvedores. Esta consulta não constitui garantia permanente nem verificação da fatura da conta.

Um POST autorizado pela candidata instalada em `/v1/nvidia/chat`, com mensagem pública de teste curta e `confirmed: true`, retornou HTTP 200, `provider: nvidia-api` e resposta não vazia em 1,13 s. Usou a chave já configurada no servidor e o modelo fixo `nvidia/nemotron-3-ultra-550b-a55b`. Não foram usados endpoints de parceiros, assinatura paga, mudança de plano ou fallback. A recusa sem consentimento já havia retornado HTTP 403 na PR #42.

### Download interrompido

Modelo escolhido: `qwen3:1.7b-q4_K_M`, o menor do catálogo, ainda não instalado/autorizado na AMD. Espaço disponível conferido antes do teste. O download foi iniciado pela API da candidata com confirmação, não por uma instalação externa ao aplicativo.

Após 13.924.175 bytes de uma camada de 1.359.279.776 bytes, o serviço AMD foi parado de propósito e religado. O aplicativo marcou o job como `failed` e **não adicionou o modelo à lista autorizada**. A repetição pelo aplicativo falhou; consulta direta ao Ollama retornou erro `EOF`. O registro respondeu HTTP 200 tanto pelo host quanto pelo TLS validado no contêiner, afastando uma indisponibilidade geral de conexão naquele momento.

Foram encontrados arquivos de controle de partes com tamanho zero. O comportamento é compatível com falha de leitura dos metadados de retomada: o [código upstream de download](https://github.com/ollama/ollama/blob/main/server/download.go) carrega os registros de partes e propaga erro de leitura. Essa referência à main upstream é explicativa; a versão usada no teste foi Ollama 0.40.19.

Para recuperação, o serviço foi parado e **somente os 15 arquivos parciais do digest do novo modelo** foram movidos para uma pasta de quarentena no mesmo volume. Nenhum modelo instalado foi removido. O serviço foi restaurado e um download novo foi solicitado pelo aplicativo. A prévia deixou de responder durante o diagnóstico e foi reiniciada pelo pacote instalado; não atribuímos a causa sem evidência. Jobs são mantidos em memória e o ID anterior não é um histórico persistente após reiniciar a API.

**Esta recuperação exige intervenção; não comprova retomada automática nem preservação do progresso parcial.** Não apagar arquivos de modelos genericamente. A quarentena é reversível e foi restrita ao digest criado neste teste.

### Resultado final

Após a quarentena dos parciais, o novo job chegou a **completed / 100%** pela API do aplicativo. A configuração persistida passou a autorizar `qwen3:1.7b-q4_K_M` e o inventário o listou na AMD. Os modelos anteriores continuaram disponíveis: Qwen3 4B na NVIDIA; Qwen3 4B e Bolt na AMD. O novo modelo permanece instalado para uso; não foi feita inferência nele nesta etapa.

Quarentena de referência: `/var/mnt/openhybridai/models/ollama-amd/recovery-pr43-bdmvefm8` (15 parciais do teste). A aplicação não oferece limpeza automática desses arquivos. Não usar esse caminho como instrução genérica para outra instalação.

Conclusão: chamada online e download completo validados; falha segura e recuperação **manual por novo download** validadas. A retomada automática a partir dos bytes anteriores falhou neste cenário e permanece uma limitação conhecida. Aprovação da alfa deve considerar essa limitação.

## English

Authorized tests after PR #42 merged, on the installed Bazzite candidate. NVIDIA's model page listed the configured prototype endpoint as free; account billing and future conditions are not inferred. One confirmed short test prompt returned HTTP 200 and a nonempty answer in 1.13 seconds via the fixed NVIDIA endpoint, without paid partners or fallback. Prior denied-consent test returned 403.

A real Qwen3 1.7B download was interrupted after partial progress. The job failed and did not authorize the model. Retrying failed with upstream Ollama EOF; host and container registry TLS checks succeeded. Zero-length partial control files were observed. Only this new model's 15 partial files were quarantined with the runtime stopped, then the runtime was restored and a fresh application download requested. Existing models were preserved. The preview also needed restarting during diagnosis; cause was not established. Job history is process-local.

Recovery with manual intervention must not be described as automatic byte-level resume. No generic cache deletion or runtime upgrade was performed.

Final result: after quarantining the partial files, the application job completed at 100%. Persistent configuration authorized Qwen3 1.7B and AMD inventory listed it; all three previous runtime/model combinations remained available. The new model is retained, without an inference test in this stage. Safe failure and manual recovery via a fresh download passed; automatic byte-level resume did not. Release acceptance must acknowledge that limitation.
