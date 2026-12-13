# Variantes point-in-time e reapresentada

O painel traz, para as mesmas companhias e observações, duas leituras dos mesmos documentos da CVM. Elas respondem a perguntas diferentes.

| | Point-in-time (PIT) | Reapresentada (*as-restated*) |
|---|---|---|
| Colunas | principais (`revenue_ttm`, `ebit_ttm`…) | `<var>_restated`; painel completo em `painel_reapresentado.parquet` |
| Pergunta | O que se sabia sobre a companhia na data da observação? | Qual é a melhor série comparável que a companhia publicou depois? |
| Corte | recebimento do documento da observação (DT_RECEB) | fixo: 24/08/2026 |
| Janela de uma data | vem do documento da própria observação | vem do demonstrativo mais recente que a publica |
| Uso | regressões de retorno; qualquer sinal que precisa ter sido conhecido na data | níveis comparáveis entre anos (tamanho, margens, alavancagem) |
| Não usar para | — | prever retornos: o valor pode ter sido publicado anos depois (`result_available_from`) |

## Uma versão por documento

Os dados abertos da CVM guardam só a última versão de cada documento (DFP/ITR). Parte dos documentos sobreviveu apenas como versão 2 ou posterior.

- **No PIT:** "o que se sabia" é a versão sobrevivente, datada pelo seu recebimento, e não necessariamente a primeira divulgação. Valores recuperados num recebimento posterior ao corte aparecem marcados (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`).
- **No reapresentado:** "o mais recente" é o mais recente sobrevivente. Uma reapresentação dentro do mesmo documento (versão 2 sobre versão 1) não aparece como diferença.
- **Versões anteriores do RAD (v15):** a v15 acrescenta ao PIT as versões anteriores dos documentos reapresentados, baixadas do RAD da CVM (`versionado/research/rad_versoes_20261024`). Em cada corte, o PIT passa a usar a versão conhecida naquela data. A montagem só entra quando a versão sobrevivente baixada reproduz 100% dos dados abertos.
- **Escolha das versões (v15.1):** sai a versão substituída até a primeira formação depois da sua entrega, que nenhuma formação viu como a mais recente, e a de trimestre que não fecha com o próprio acumulado, corrigida pela seguinte com o mesmo acumulado ([regra](../../marketdata/sources/cvm/version_selection.py)). A versão revisada depois da sua primeira formação fica: o valor segue a convenção do primeiro divulgado. O reapresentado não muda.
- **Primeiro divulgado e última versão disponível (v15.2; descrição corrigida na v15.4):** o painel tem uma observação por companhia e referência, com a versão entregue primeiro entre as que ficam ([quarterly_research.py](../../marketdata/services/quarterly_research.py), `observations`), e esse valor vale em todas as formações seguintes. Na formação em que a referência aparece pela primeira vez, o documento da observação é a versão mais recente entregue até a data. Quando a companhia não entrega o período seguinte a tempo e a mesma referência volta a ser a observação, a versão continua a da primeira formação, mesmo com uma revisão entregue entre as duas (4 linhas da base: Tecnosolo 30/06/2012, Blue Tech 31/03/2018, Marisa 30/06/2024 e Grupo Toky 30/06/2026; [lista](../../versionado/audits/didatico_v15_4_20261028/documento_observacao_versao_anterior_v15_4.csv)). Os trimestres anteriores do TTM seguem a mesma regra, mesmo quando uma versão posterior já tinha sido entregue antes da formação. Ao todo são 347 linhas da base com a marca `revisao_conhecida_nao_usada`: 343 pelos trimestres anteriores e 4 pelo documento da observação. Trocar esse valor pela última versão disponível em cada formação também só usaria informação conhecida na data: é outra convenção, não a correção de uma antecipação. O que é erro comprovado sai do painel: a versão substituída antes da primeira formação, o trimestre que não fecha com o próprio acumulado e a escala trocada. Os 226 pares apontados pela auditoria da v15.1 são reapresentações do acumulado, sem essa prova ([classificação](../../versionado/audits/didatico_v15_2_20261026/classificacao_226_pares_v15_2.csv)); o efeito da convenção é medido pelo cenário `sem_revisao_conhecida_nao_usada`.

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

Os arquivos ficam na pasta do painel vigente, `versionado/exports/v17_20261030`:

- **Painel PIT com colunas reapresentadas:** `painel_fundamentos.parquet` e a aba Painel de `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx`, na raiz.
- **Painel reapresentado completo:** `painel_reapresentado.parquet`, só em Parquet, com 2010 e trimestres publicados só como comparativos.
- **Comparação célula a célula:** `pit_vs_reapresentado.parquet`, com `restated_available_from` e os documentos de origem; o resumo está em `pit_vs_reapresentado_resumo.parquet` e na aba PIT x reapresentado do Excel.
- **Corte do reapresentado:** `snapshot_cutoff` da configuração da rodada reapresentada (`data/audits/v17_20261030/configs/run_restated_v16_2.json`), 24/08/2026, o mesmo das rodadas reapresentadas da v16.1, da v16, da v15 e da v14.1.
- **Implementação:** `vintage_mode = latest_known` em `marketdata/analytics/knowledge_quarters.py`, com `candidate_rank`, `pins` e `same_document`. A dispensa por reapresentação está em `marketdata/analytics/comparability_policy.py`; as observações reapresentadas, em `marketdata/services/quarterly_research.py` (`restated_observations`).