# Revisão independente do Bloco 6 (02/11/2026)

30 agentes: 10 revisores em três frentes (atualização, kit de estudos, leitura e catálogo) e até 20 verificadores que tentaram refutar os achados mais graves.
Achados: 42 brutos, 39 únicos, 20 verificados, 16 confirmados, 4 refutados e 19 sem verificação.
Cada achado confirmado foi conferido de novo à mão antes da correção. O texto completo, com a evidência e o veredito de cada um, está em `achados.json`.

| # | Severidade | Achado | Correção |
|---|---|---|---|
| 1 | media | A safra baixa só os arquivos de ano-1 e ano: reapresentação ou entrega tardia de documento com referência dois ou mais anos antes some sem aviso (`marketdata/live/sources.py:74`) | a safra baixa sete anos de arquivos (N-6 a N), e o recibo registra os anos cobertos |
| 2 | media | A robustez padrão do kit não é a regra de leitura da v17 para o conjunto mercado; a conferência só bate porque injeta a regra à mão (`marketdata/fundamentals/study.py:228`) | hipótese no mercado sem robustez declarada é recusada |
| 3 | media | A conferência de tickers contra pregões passa por construção: o conjunto de símbolos vem da própria tabela da leitura, e não do COTAHIST (`data/audits/instrumento_20261031/conferir_leitura.py:88`) | o dono de cada símbolo vem também do FCA; ATMP3 e CYRE4 entraram na errata |
| 4 | baixa | Documentos novos são procurados só nos códigos CVM que já têm documento: uma companhia que entra na seleção nunca é ingerida, sem erro (`marketdata/live/vintage.py:94`) | a preparação por safra procura documentos em toda a seleção e recusa companhia sem histórico |
| 5 | media | apply_rule decide 'ação em bolsa' pelo campo Mercado autodeclarado no FCA, não pela negociação no lote padrão da regra do universo; a sucessora da Brisanet sai como 'sem ação em bolsa' (`marketdata/live/companies.py:67`) | o campo de mercado do FCA não é lido; balcão vem do cadastro e a negociação do COTAHIST |
| 6 | media | publicar não exige o gate pit_no_rewrite: allowed_changes libera qualquer coluna PIT de chave antiga das companhias com entrada nova (`marketdata/live/release.py:117`) | a publicação roda pit_no_rewrite contra o próprio release anterior, e reescrita sai com erro quando reprova |
| 7 | baixa | Guia cita '146 células diferem' na safra real; o JSON, pelo critério de célula do próprio guia, dá 3.404 (`docs/operacao/ATUALIZACAO.md:99`) | o guia cita 3.404 células, separadas por valor, situação e origem |
| 8 | media | `menos` tira a regressora do conjunto, mas a amostra continua exigindo essa regressora (`marketdata/fundamentals/study.py:179`) | a amostra de um conjunto segue a regra da v17: complete_basico e as regressoras fora do básico |
| 9 | baixa | Clark-West aplicado a par não aninhado (ampliado × mercado na v17) sem nenhuma verificação de aninhamento (`marketdata/estimation/same_sample.py:29`) | chave cw_so_aninhados; a v17 entrou na errata |
| 10 | baixa | `menos` não é validado contra o conjunto pai: o remédio para colinearidade que o guia indica falha em silêncio (`marketdata/fundamentals/study.py:125`) | menos fora do conjunto base é recusado |
| 11 | media | `ler` não confere se resultado/ veio da preparação atual e pode ler coeficientes velhos sob a declaração nova (`marketdata/fundamentals/study.py:196`) | ler recusa resultado/ de outra preparação |
| 12 | baixa | provenance(full=True) num release vivo devolve a linhagem sem calculation_json e não avisa (`marketdata/fundamentals/reader.py:415`) | provenance(full=True) recusa um release sem calculation_json |
| 13 | media | As datas do teste de look-ahead saem da tabela de conhecimento da leitura: uma linha perdida nessa tabela pode escapar do oráculo (`data/audits/instrumento_20261031/conferir_leitura.py:127`) | as datas do teste saem do oráculo |
| 14 | media | Num release vivo, o teste de look-ahead não exercita nenhuma linha nova da safra, e isso não aparece na saída (`data/audits/instrumento_20261031/conferir_leitura.py:28`) | a última data de conhecimento do painel entra no teste, e nenhum demonstrativo fica depois dela |
| 15 | baixa | `snapshot` grava direto na pasta datada final: uma falha no meio deixa uma safra sem manifest e impede repetir o download no mesmo dia (`marketdata/live/download.py:33`) | a safra é gravada em pasta .parcial e renomeada no fim |
| 16 | baixa | list_releases e o seletor da interface tratam como 'mais recente' o maior rótulo em ordem alfabética, não o latest do catálogo (`marketdata/fundamentals/release.py:88`) | list_releases segue o latest do catálogo e a ordem de registro |

Refutados: Gate pit_no_rewrite diz ter conferido 3.057.411 células, mas pula as 812.453 sem valor (27%); Guia diz que nenhuma célula antiga muda sem valor novo posterior ao corte, mas o gate deixa NA virar valor com data antiga; Fila de curadoria ignora a reapresentação de chave existente; orientação e Ficha dizem o contrário; Trava das lacunas isenta as companhias vistas só pelo corte, cujo lado PIT deveria ficar igual.

Os 19 sem verificação estão em `docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md`, seção 0j; três deles já foram corrigidos (planilha de empresas do release vivo, múltiplos e catálogo no guia de consulta).
