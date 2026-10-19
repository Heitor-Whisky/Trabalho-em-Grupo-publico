# Variantes point-in-time e reapresentada

O painel traz, para as mesmas 277 companhias e 14.106 observações, duas leituras dos mesmos documentos da CVM. Elas respondem a perguntas diferentes.

| | Point-in-time (PIT) | Reapresentada (*as-restated*) |
|---|---|---|
| Colunas | principais (`revenue_ttm`, `ebit_ttm`…) | `<var>_restated`; painel completo em `painel_reapresentado.parquet` |
| Pergunta | O que se sabia sobre a companhia na data da observação? | Qual é a melhor série comparável que a companhia publicou depois? |
| Corte | recebimento do documento da observação (DT_RECEB) | fixo: 24/08/2026 |
| Janela de uma data | vem do documento da própria observação | vem do demonstrativo mais recente que a publica |
| Uso | regressões de retorno; qualquer sinal que precisa ter sido conhecido na data | níveis comparáveis entre anos (tamanho, margens, alavancagem) |
| Não usar para | — | prever retornos: o valor pode ter sido publicado anos depois (`result_available_from`) |

## Uma versão por documento

Os dados abertos da CVM guardam só a última versão de cada documento (DFP/ITR). Cerca de 17% dos documentos sobreviveram apenas como versão 2 ou posterior.

- **No PIT:** "o que se sabia" é a versão sobrevivente, datada pelo seu recebimento, e não necessariamente a primeira divulgação. Valores recuperados num recebimento posterior ao corte aparecem marcados (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`).
- **No reapresentado:** "o mais recente" é o mais recente sobrevivente. Uma reapresentação dentro do mesmo documento (versão 2 sobre versão 1) não aparece como diferença.

## Como o reapresentado escolhe a fonte

Para cada janela exata (início, fim, conta), vence o demonstrativo mais recente, pela data de referência. No empate, vence o arquivado por último.

- **Efeito prático:** o comparativo publicado no DFP do ano seguinte prevalece sobre o documento original.
- **Reapresentação tardia de documento antigo:** um documento antigo reapresentado depois do demonstrativo seguinte não desloca o comparativo deste. Exemplo: o DFP 2011 da São Paulo Turismo, reapresentado em 2014, não prevalece sobre o comparativo do DFP 2012.
- **Trade-off:** a reapresentação tardia pode trazer correções que o demonstrativo seguinte não incorporou. A regra prioriza a base do demonstrativo mais recente, coerente com o uso para comparar níveis.
- **Controles:** são os mesmos do PIT. Se a versão mais nova de uma janela está restrita, o valor fica nulo; ele não volta para a versão anterior.

## Crescimento: por que não dividir duas colunas `*_restated`

Cada documento traz o ano corrente e um único ano comparativo. Quando uma companhia reapresenta o ano t numa base nova, o ano t−1 nunca é publicado nessa base.

- **Exemplo, CEMIG 2012:** a receita de 2012 reapresentada no DFP 2013 era R$ 14,1 bi. O 2011, na base antiga, era R$ 15,7 bi, o que dá −10,2%. No próprio DFP 2012, na mesma base, o crescimento é de +17,2%.

Por isso o painel oferece crescimentos que nunca misturam bases:

| Coluna | Definição |
|---|---|
| `<var>_ttm_yoy` | No corte, com base contábil verificada entre os documentos usados (receita, EBIT, lucro total, FCO). |
| `<var>_ttm_yoy_single_basis` | Reapresentado com base verificada; senão, o crescimento no corte do PIT. `__basis` diz qual foi usado; `__fallback_reason` diz por que não o reapresentado. |
| `<var>_quarter_yoy_same_doc`, `<var>_ytd_yoy_same_doc` | Trimestre e acumulado no ano contra o comparativo do mesmo documento. Ficam nulos no reapresentado. |
| `<var>_ttm_yoy_panel` | TTM publicado em t dividido pelo publicado em t−4, entre observações. **Pode misturar bases:** confira `__prior_restated` e `__prior_restatement_pct` no PIT e `_restated__basis_alert` no reapresentado. |

`growth_standard_adoption_alert` marca os crescimentos que atravessam a adoção do IFRS 9 e IFRS 15 (2018) ou do IFRS 16 (2019). Nesses anos, os comparativos podem não ter sido reapresentados (transição retrospectiva modificada), inclusive dentro do mesmo documento.

## Onde está cada coisa

- **Painel PIT com colunas reapresentadas:** o painel vigente, `data/exports/v12_20261017/painel_fundamentos.parquet`, e a aba Painel do Excel v12 (removido na [limpeza de 19/10/2026](../../data/maintenance/limpeza_20261019/LEIA_ME.md)). Desde a v10d, as colunas `*_restated` são as mesmas; o painel reapresentado completo fica em `painel_reapresentado.parquet`, só em Parquet desde a v12.
- **Painel reapresentado completo:** `painel_reapresentado.parquet`, com 2010 e trimestres publicados só como comparativos.
- **Comparação célula a célula:** `pit_vs_reapresentado.parquet`, com `restated_available_from` e os documentos de origem; o resumo está na aba PIT x reapresentado.
- **Implementação:** `vintage_mode = latest_known` em `marketdata/analytics/knowledge_quarters.py`, com `candidate_rank`, `pins` e `same_document`. A dispensa por reapresentação está em `comparability_policy.py`; as observações reapresentadas, em `services/quarterly_research.py` (`restated_observations`).
- **Histórico de decisões:** [LEIA_ME da v10c](../historico/entregas_removidas/v10c_20261001/LEIA_ME_V10C.md) e [LEIA_ME da v10d](../historico/entregas_removidas/v10d_20261001/LEIA_ME_V10D.md).
