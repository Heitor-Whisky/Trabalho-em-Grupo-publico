# Revisão v9: divergências Yahoo × B3 e alertas por janela (03/10/2026)

Pontos 1 e 4 do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md). O insumo é a formação v9 sem correções, em [../formacao_v9_20261003/resultado_sem_correcoes](../formacao_v9_20261003/resultado_sem_correcoes): 335 companhias, ou seja, as 277 mais as 58 recuperadas na round14. As saídas alimentam a segunda passada da formação (`inputs.return_corrections`) e a preparação (`inputs.window_alerts`).

**Execução**, da raiz, nesta ordem (o script B lê as saídas do A):

```powershell
$env:MKL_THREADING_LAYER='sequential'; $env:PYTHONIOENCODING='utf-8'
python data/audits/revisao_v9_20261003/retornos/diagnosticar.py
python data/audits/revisao_v9_20261003/proventos/classificar.py
```

As regras comuns estão em [comum.py](comum.py): leitura dos insumos, repetições de proventos por código, ruído do papel e teste do movimento bruto. O script A lê também [retornos/verificacao_independente.csv](retornos/verificacao_independente.csv), o rejulgamento independente das 41 janelas acima de 5 pp. Cada pasta tem `manifest.json` com o sha256 dos insumos, do código e das saídas. Nada fora desta pasta foi alterado.

## 1. Retornos: divergências Yahoo × B3 ([retornos/diagnosticar.py](retornos/diagnosticar.py))

### Método

- **Janelas.** Entram as janelas da formação com retorno do Yahoo calculável cujo papel tem série de retorno total da B3 (`<ticker>.B3`). Há série B3 para todas: 8.856 janelas, sendo 7.650 das 277 e 1.206 das recuperadas.
- **Retorno B3.** Segue a convenção da formação, nas datas de entrada e de saída da própria janela: `saída / entrada − 1` sobre o fechamento ajustado.
  - A série é preenchida no calendário da formação (`fill_calendar`, `outside="drop"`), como a formação faz com as séries suplementares.
  - As duas pontas precisam estar no mesmo segmento de ajuste.
- **Decomposição diária**, exata. Em cada pregão de (entrada, saída], a diferença em log entre as fontes separa-se em duas partes:
  - **ações/barra:** razão de ações da B3 contra o fator de ações implícito do Yahoo, que é o movimento do fechamento do Yahoo menos o da COTAHIST;
  - **provento:** `−ln(1 − D/P)` da B3 contra o fator implícito do Yahoo, `ln(ajustado/fechamento)`.

  A soma dos dias reproduz a diferença da janela em log, ln(1+B3) − ln(1+Yahoo), em todas as 41 janelas (erro < 1e−9).
- **Regra de decisão**, mecânica, para |B3 − Yahoo| > 5 pp. Nenhuma fonte é presumida correta.
  - **(a) Dias identificados.** É o menor conjunto de até 4 termos (dia × componente) que deixa resíduo ≤ max(1 pp; 20% da diferença). Uma barra ruim do Yahoo seguida da sua volta se anula e não entra.
  - **(b) Apoio independente.**
    - *À B3:* um evento da B3 que o Yahoo omite ou conta com outro valor; um fator de provento do Yahoo sem evento na B3 nem marca ex com mudança de distribuição; ou um fechamento do Yahoo diferente do da COTAHIST sem evento em ações.
    - *Ao Yahoo:* um provento repetido na fonte da B3 cuja contagem alternativa bate com o Yahoo (±5%): as k repetições do mesmo código, ou uma vez só quando a série somou registros quase iguais mais de uma vez; ou uma marca B, G ou X com mudança de distribuição, sem fator na B3, com fator de ações no Yahoo.
  - **(c) Movimento bruto da COTAHIST.**
    - *Dia com evento:* compara o retorno anormal (série menos Ibovespa, desde o pregão negociado anterior) com o tratamento de cada fonte. O movimento apoia uma fonte quando o resíduo dela fica dentro do p99 do papel e o da outra o excede em mais que o p95. Os percentis são de |retorno anormal|, em 250 pregões até a saída, sem dias com evento. Com resíduos de Laplace, isso corresponde a uma razão de verossimilhança acima de 20.
    - *Barra sem evento:* a COTAHIST é o fechamento oficial. O Yahoo é incompatível se o seu movimento difere do oficial mais que o p95 da diferença diária nos demais dias (mínimo de 0,5%).
  - **Decisão mecânica** (`decisao`). `corrigir_para_b3` quando (a) vale e todos os termos têm (b) e (c) a favor da B3. `yahoo_confirmado` no caso análogo a favor do Yahoo. `divergente_inconclusivo` nos demais casos.
  - **Sensibilidade.** A leitura estrita de (c) (resíduo de uma fonte ≤ p95 < resíduo da outra) fica em `decisao_leitura_estrita`. Ela não é a principal porque chama de incompatível qualquer dia além do p95, o que acontece em 5% dos dias comuns, sem comparar as duas fontes. Exemplo: na restituição de 44% da SYNE3, o resíduo da B3 (−5,3%) passa um pouco do p95 (4,7%), enquanto o do Yahoo é de −65%. As duas leituras diferem em 9 janelas.
- **Decisão final, por consenso** (`decisao_final`). A verificação independente rejulgou as 41 janelas (`decisao_verificacao`). A janela só é `corrigir_para_b3` quando a decisão mecânica e a verificação dizem `corrigir_para_b3`; só é `yahoo_confirmado` quando as duas dizem `yahoo_confirmado`; nos demais casos é `divergente_inconclusivo` e a base mantém o Yahoo. O script falha se faltar alguma das 41 janelas na verificação ou se a decisão mecânica que ela julgou não for a desta execução.
- **Correções.** `correcoes.parquet` tem as colunas de `load_return_corrections`, mais `return` e `provider_symbol`, que a formação também confere.
  - Só entram as janelas com `decisao_final = corrigir_para_b3` que passam as conferências da formação: retorno original do provedor (`technical_available` e fonte `yahoo_chart_adjusted_close`), segmento B3 único, volume B3 positivo nas duas pontas e preços positivos. O volume do Yahoo nas pontas não é exigido: a formação marca a janela corrigida como negociada pelo volume B3 e com `return_status = observed`. Uma janela que falhe ficaria em `motivo_nao_aplicavel`, com a conferência reprovada; nesta execução não há nenhuma.
  - A tabela foi conferida com as funções da própria formação (`load_return_corrections` e `apply_return_corrections` sobre `retornos_formacao.parquet`): 23 linhas corrigidas, iguais ao retorno B3, com o original igual ao Yahoo, `return_status = observed` e negociadas nas duas pontas; as demais linhas ficaram inalteradas.

### Resultados

| | 277 | Recuperadas |
|---|---:|---:|
| Janelas Yahoo com retorno | 7.650 | 1.206 |
| Comparáveis com a B3 | 7.377 | 1.095 |
| Com quebra de segmento B3 na janela | 268 | 111 |
| Série B3 sem as duas pontas | 5 | 0 |
| \|dif.\| ≤ 1 pp | 7.167 | 1.076 |
| 1 a 5 pp | 174 | 14 |
| > 5 pp | 36 | 5 |
| Decisão mecânica: corrigir / Yahoo / inconclusiva | 21 / 4 / 11 | 3 / 0 / 2 |
| Verificação independente: corrigir / Yahoo / inconclusiva | 25 / 4 / 7 | 3 / 0 / 2 |
| **Decisão final: corrigir / Yahoo / inconclusiva** | **20 / 4 / 12** | **3 / 0 / 2** |
| **Correções gravadas** | **20** | **3** |

**As 6 discordâncias** entre a decisão mecânica e a verificação ficam inconclusivas (lista em `resumo.json`, `divergencias_diagnostico_verificacao`):

| Janela | Mecânica | Verificação |
|---|---|---|
| CVCB3 31/03/2023 | corrigir_para_b3 | divergente_inconclusivo |
| AXIA3 31/03/2012 | divergente_inconclusivo | corrigir_para_b3 |
| BRAP3 30/09/2020 | divergente_inconclusivo | corrigir_para_b3 |
| CLSC4 30/09/2013 | divergente_inconclusivo | corrigir_para_b3 |
| CPFE3 31/03/2025 | divergente_inconclusivo | corrigir_para_b3 |
| TAEE11 30/06/2014 | divergente_inconclusivo | corrigir_para_b3 |

Em relação à decisão mecânica, só a CVCB3 sai das correções. As outras 35 janelas têm as duas decisões iguais: 23 correções, 4 confirmações do Yahoo e 8 inconclusivas. A lista das 23 correções, com o retorno do Yahoo e o da B3, está em `resumo.json` (`correcoes_janelas`).

- **Recuperadas.** As 3 correções são aplicáveis: AMBP3 (30/09/2023), por barra do Yahoo fora do nível da COTAHIST, DEXP3 (30/06/2014) e LUPA3 (30/09/2011). DEXP3 e LUPA3 estavam como `observed_without_volume_at_endpoint` (volume zero do Yahoo numa ponta), mas têm os dois preços do Yahoo e volume B3 nas duas pontas. JFEN3 (30/06/2026) e TPIS3 (31/03/2023) ficam inconclusivas.
  - JFEN3: o Yahoo ignora um grupamento de 5 para 1, mas o resíduo da B3 no dia é de −38%, fora da faixa do papel.
- **Leitura estrita.** Nas 277 seriam 22 correções mecânicas, 4 confirmações do Yahoo e 10 inconclusivas.
- **Faixa de 1 a 5 pp**, por ano (277 + recuperadas; 179 observadas). Não é diagnosticada e fica como alerta `divergencia_1_5pp`.

  | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
  |---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
  | 6+1 | 13 | 17+2 | 21+4 | 26+1 | 8+2 | 6 | 6+1 | 9 | 5+1 | 11 | 6+1 | 10 | 9 | 17 | 4+1 |

**As 29 janelas da v8.** São as janelas da base v8 acima de 5 pp; os retornos do Yahoo são idênticos aos da formação v8. Pela regra mecânica, 22 das 29 concordam com a atribuição do diagnóstico anterior (20 na leitura estrita). A decisão final é igual à mecânica nas 29: a verificação corrigiria também CPFE3 2025, TAEE11 e BRAP3 2020, mas sem consenso elas ficam inconclusivas. Os 7 "erros prováveis do Yahoo" não têm nome no plano e foram inferidos por exclusão.

| Atribuição anterior | Decisão final |
|---|---|
| 15 erros claros do Yahoo | 12 `corrigir_para_b3`; 3 inconclusivas (CPFE3 31/03/2025, MEAL3 31/12/2018, TAEE11 30/06/2014) |
| 7 erros prováveis do Yahoo | 5 `corrigir_para_b3` (AXIA3 2013, BRKM5, EALT4, EZTC3, HBRE3); 2 inconclusivas (BRAP3 2014 e 2020) |
| 3 prováveis erros da B3 | 3 `yahoo_confirmado` (MDNE3, GRND3: parcelas repetidas na fonte; DXCO3: bonificação de 10% na marca X) |
| 4 inconclusivas | CSNA3 e VLID3 31/12/2024 inconclusivas; MILS3 → `corrigir_para_b3`; VLID3 30/09/2025 → `yahoo_confirmado` |

**As 7 divergências**, em que o movimento bruto não confirma o atribuído antes ou confirma outra fonte (detalhe em `resumo.json`, `v8_29`):
- **CPFE3, 30/04/2025.** O Yahoo omite um dividendo de R$ 2,79 (7,1%), mas o papel caiu só 2,3%: o resíduo da B3 é de +5,1%, acima do p99 de 3,8%.
- **MEAL3, 29/01/2019.** Restituição de 8,9%. Resíduo da B3 de +5,5% e do Yahoo de −3,8% (p95 de 4,3%): o teste não separa.
- **TAEE11, 29/09/2014.** A diferença é o dividendo omitido pelo Yahoo, de 5,6%. A barra ruim do Yahoo em 26/09 se anula no dia 29. Resíduos de +2,4% (B3) e −3,4% (Yahoo), com p95 de 2,9%. A leitura estrita corrigiria.
- **BRAP3, 2014 e 2020.** O Yahoo aplica cerca de 2 vezes o provento da B3.
  - Em 2014, o movimento favorece o Yahoo (resíduos de −4,3% e +0,3%), sem apoio independente.
  - Em 2020, a diferença entre os resíduos (4,3 pp) fica abaixo do p95 (4,4%).
- **MILS3, 22/04/2026.** Registro único na B3; o Yahoo aplica 2,1 vezes. Resíduos de −1,3% (B3) e +4,2% (Yahoo), com p95 de 2,5%: correção.
- **VLID3, 01/12/2025.** O JCP de R$ 0,3765 aparece 4 vezes no mesmo código; o Yahoo soma as 4 parcelas. A queda de 8,1% (Ibovespa −0,3%) é compatível com as parcelas: `yahoo_confirmado`.

**Fora da v8.** Nas 277 há 7 janelas acima de 5 pp fora da base v8:
- ABEV3 31/12/2014 e SBSP3 31/12/2011 são corrigidas;
- CVCB3 31/03/2023 fica inconclusiva por falta de consenso (a regra mecânica corrigiria);
- AXIA3 31/03/2012, CLSC4 30/09/2013, CMIG3 30/09/2012 e TIMS3 31/03/2023 ficam inconclusivas.

**Arquivos:**
- `janelas_comparadas.parquet`: todas as janelas do Yahoo com o retorno B3;
- `divergencias_yahoo_b3.csv`: uma linha por janela acima de 5 pp, com:
  - dias atribuídos e eventos B3;
  - fatores implícitos do Yahoo e movimento da COTAHIST (fechamento bruto, fator de cotação, marcas, distribuição, BDI);
  - ruídos, testes, `decisao`, `decisao_leitura_estrita`, `decisao_verificacao`, `decisao_final` e evidência;
- `divergencias_termos.csv`: um termo atribuído por linha, em números;
- `verificacao_independente.csv`: insumo, com a evidência da verificação. Os scripts dos verificadores, que ficavam no rascunho da sessão, foram copiados em 04/10/2026 para `verificacao_independente_scripts/` (só o código; as tabelas intermediárias não foram guardadas);
- `correcoes.parquet`;
- `resumo.json`.

## 2. Alertas de proventos e de fontes por janela ([proventos/classificar.py](proventos/classificar.py))

`alertas_janela.parquet` tem uma linha por janela com retorno calculável: 10.621 janelas, das quais 10.534 observadas. São 8.977 das 277 e 1.644 das recuperadas. A chave é (`company_id`, `formation_date`), com `formation_date` do tipo Date, como no painel de formação. O script confere que cada chave aparece uma vez e existe no painel de formação, que os booleanos não têm nulos e que todo nome de coluna tem até 31 caracteres (limite do Gretl). O formato é o de `join_window_alerts`, conferido com a própria função: booleanos reconhecidos e nenhuma coluna em conflito com o painel. Os alertas descrevem a janela e podem usar a própria janela de retorno: não são preditores.

| Alerta | 277 | Recuperadas |
|---|---:|---:|
| `return_cross_check` = concordante | 7.167 | 1.076 |
| divergencia_1_5pp | 174 | 14 |
| corrigido_para_b3 | 20 | 3 |
| corrigir_nao_aplicado¹ | 0 | 0 |
| yahoo_confirmado | 4 | 0 |
| divergente_inconclusivo | 12 | 2 |
| sem_comparacao_b3_quebra | 268 | 111 |
| somente_b3 | 1.327 | 438 |
| somente_yahoo² | 5 | 0 |
| `restituicao_capital_na_janela` | 24 | 0 |
| `provento_repetido_na_janela` (codigo_duplo / inconclusivo) | 19 / 12 | 5 / 1 |
| `marca_x_sem_fator_na_janela` | 3 | 0 |
| `situacao_especial_na_janela` (janelas / pregões somados nas janelas) | 10 / 428 | 534 / 31.008 |
| `bdi58_na_janela` | 0³ | 23 |

¹ Decisão final `corrigir_para_b3` que falha uma conferência da formação.
² Série B3 que não cobre as duas pontas.
³ A extração da COTAHIST das 277 aceitou só os BDI 02 e 05 a 08. Nelas o BDI 58 não aparece por construção, e `situacao_especial` só pode vir dos BDI 05 a 08.

**Definições:**
- **`return_cross_check`** acima de 5 pp segue a **decisão final** de `retornos/`: `corrigido_para_b3` (janela em `correcoes.parquet`), `corrigir_nao_aplicado`, `yahoo_confirmado` ou `divergente_inconclusivo`.
- **Restituição de capital:** REST CAP DIN com data ex em (entrada, saída].
- **Situação especial:** pregões com BDI 05, 06, 07, 08 ou 58 em [entrada, saída], pelas duas extrações da COTAHIST. Pregões por código, somados nas janelas (um pregão de saída que é também a entrada da janela seguinte conta duas vezes): 05 = 189; 06 = 127; 07 = 2.221; 08 = 28.204; 58 = 695.
- **BDI 58:** vem do `bdi_alert` das séries das recuperadas. Todas as 23 janelas caem nos trechos de [alertas_bdi58.parquet](../../research/serie_b3_recuperadas_20261003/alertas_bdi58.parquet).

**Proventos repetidos.** O alerta só vale nas janelas cujo retorno usa a série B3 (`somente_b3` e `corrigido_para_b3`).
- **Mesmo pagamento.** Registros com a mesma ação, data com e valor por ação igual com tolerância relativa de 1e−8 são o mesmo pagamento. Antes valia o valor exato, e registros quase iguais (BRPR3: 0,04924122303 e 0,04924122305) eram pagamentos diferentes. A tolerância junta tudo o que o arredondamento a 8 algarismos juntaria e mais 2 pares que ficam dos dois lados de um limite de arredondamento. Na fonte há 16.476 pagamentos: 2.548 com mais de um registro, 795 repetidos no mesmo código e 1.753 em código duplo.
- **Contagem da série.** `contagens_serie` registra quantas vezes a série B3 somou o pagamento, conferida contra os eventos vinculados. A série soma uma vez cada registro distinto e, por isso, somou 2 ou 3 vezes os registros quase iguais de 38 pagamentos.
- **Contagem por código.** Quando cada código da companhia lista o provento uma vez, o caso é `codigo_duplo` e não há ambiguidade. Exemplos: TIMP/TCSL, IGTI/JPSA/MLFT, MBRF/MRFG.
- **Teste do movimento bruto no dia ex.** Nos demais casos, k é o maior número de registros num mesmo código. O teste compara o provento contado uma vez com o contado k vezes, qualquer que tenha sido a contagem da série: `parcelas`, `repeticao` ou `inconclusivo`.
- **Resultado:** 45 proventos nas janelas, antes 42: 32 `codigo_duplo` e 13 `inconclusivo`. As janelas com repetição verdadeira passam de 10 para 13. As 3 novas (BRML3 31/03/2015, IGTA3 31/03/2017 e 31/03/2021) têm registros quase iguais que a série somou 2 vezes. Na BRPR3 (2021 e 2022), k passa de 2 para 3; a série somou 2 vezes, e o resíduo "uma vez" agora é o do provento contado uma vez. Todas as 13 ficaram `inconclusivo`: os proventos são pequenos frente ao ruído e os resíduos diferem menos que o p95.
- **Retorno alternativo.** `ret_alt_prov_rep_pct` conta k vezes os proventos repetidos no mesmo código, calculado com `b3_total_return.total_return`. O cálculo com os proventos originais reproduz o retorno da janela (erro máximo de 2e−15). A maior diferença é a de TCNO4 em 2015: 164,7% contra 172,8%. Quando a série já somou k vezes (BRML3 2015, IGTA3 2017 e 2021), o alternativo é igual ao retorno usado. O retorno com cada provento contado uma vez está em `resumo.json` (`retornos_alternativos`, `uma_vez_pct`); por exemplo, BRML3 2015: −14,6% usado contra −15,8% uma vez.

**Marca X sem fator.** É o pregão com mudança de distribuição e marca ex sem fator registrado em que a série seguiu sem quebra. Na prática é a marca X, que a série não trata.
- A marca X costuma continuar nos pregões seguintes ao dia ex, por isso só conta o pregão da mudança.
- **Marca X explicada.** A marca X fica explicada quando há provento em dinheiro vinculado ao pregão e os pregões seguintes com o mesmo número de distribuição (e o mesmo código) só têm marcas D, J ou R, com pelo menos uma. As 8 explicadas são JCP ou dividendos: CLSC4, BRFS3, VIVT3, SAPR4, RENT3 e CREM3 em 02/01/2014, STBP11 em 10/02/2014 e STBP3 em 29/10/2024.
- **Seguem marcadas 3 janelas** (antes 11):
  - CGAS5 30/09/2019 (corrigida para a B3): a marca X continua nos pregões seguintes;
  - DXCO3 30/09/2021: a bonificação escondida, também com X nos pregões seguintes;
  - TERI3 31/03/2012 (retorno B3): sem provento vinculado, com marcas X e S depois.

**Configuração sugerida para a preparação:**

```json
"window_alerts": {"neutral_values": ["concordante", "corrigido_para_b3", "yahoo_confirmado", "somente_b3", "somente_yahoo", "repeticao", "codigo_duplo"]}
```

- **Padrão:** só "concordante" é neutro, e 2.747 das 16.985 linhas do painel de formação ficam com `janela_com_alerta`.
- **Sugestão:** marca só as dúvidas (divergente_inconclusivo, corrigir_nao_aplicado, divergencia_1_5pp, sem_comparacao_b3_quebra, parcelas, inconclusivo e os booleanos). Números não marcam.
- **Contagem pela regra de `join_window_alerts`.** A regra foi replicada à mão e conferida com a função. Com a sugestão, 1.098 linhas ficam com `janela_com_alerta`, antes 1.100: 498 das 13.950 linhas das 277 e 600 das 3.035 das recuperadas. Uma linha pode ter mais de um alerta.

  | Alerta (linhas do painel) | 277 | Recuperadas |
  |---|---:|---:|
  | `return_cross_check` | 454 | 127 |
  | ‒ divergencia_1_5pp | 174 | 14 |
  | ‒ divergente_inconclusivo | 12 | 2 |
  | ‒ sem_comparacao_b3_quebra | 268 | 111 |
  | `provento_repetido_na_janela` = inconclusivo | 12 | 1 |
  | `restituicao_capital_na_janela` | 24 | 0 |
  | `marca_x_sem_fator_na_janela` | 3 | 0 |
  | `situacao_especial_na_janela` | 10 | 534 |
  | `bdi58_na_janela` | 0 | 23 |

- **"repeticao" neutro** pressupõe que a série somou o provento uma vez. Hoje não há janela com `repeticao` nem `parcelas`, e as 5 janelas em que a série somou 2 vezes (BRML3 2015, BRPR3 2021 e 2022, IGTA3 2017 e 2021) ficam `inconclusivo`, portanto marcadas.

**Outros arquivos:** `proventos_repetidos_janelas.csv` (cada provento repetido, com registros, k, `contagens_serie`, classe e resíduos), `marcas_sem_fator_janelas.csv` e `resumo.json`, com contagens por grupo, por fonte e só das observadas, as marcas X explicadas e as linhas do painel com alerta por grupo e por alerta.

## Limitações

- **Poder do teste.** O teste do movimento bruto só decide quando o evento é grande frente ao ruído do papel. Dividendos pequenos e papéis voláteis ou pouco líquidos ficam inconclusivos: é o caso das 13 repetições verdadeiras e da maioria das janelas inconclusivas acima de 5 pp. As exceções têm outro motivo: na BRAP3 2014 o movimento favorece o Yahoo, mas sem apoio independente; na JFEN3 o próprio resíduo da B3 (−38%) fica fora da faixa do papel. Nas inconclusivas, a base mantém o Yahoo e guarda os dois retornos aqui.
- **Consenso.** A decisão final exige as duas decisões. AXIA3 2012, BRAP3 2020, CLSC4, CPFE3 2025 e TAEE11, que a verificação corrigiria, mantêm o Yahoo. A CVCB3, que a regra mecânica corrigiria, também.
- **Ruído do papel.** É medido na série B3, que no dia comum coincide com o Yahoo, nos 250 pregões até a saída, portanto com informação posterior à janela. É um diagnóstico descritivo, não uma variável da base.
- **Fatores do Yahoo.** São inferidos das razões ajustado/fechamento e do fechamento contra a COTAHIST; o histórico de proventos do Yahoo não foi lido.
- **Ambiguidade da fonte.** Os proventos repetidos da B3 não trazem a data de pagamento, e parcelas e repetições só se separam pelo movimento do preço. Registros com valores a menos de 1e−8 (relativo) são tratados como o mesmo pagamento.
- **Faixa de 1 a 5 pp.** As 188 janelas (179 observadas) não são diagnosticadas.
- **Janelas sem comparação.** As 379 janelas do Yahoo com quebra na série B3 e as 5 sem as duas pontas não têm comparação.
- **Atribuição da v8.** Os 7 "prováveis" foram inferidos por exclusão. A regra estrita e a principal diferem em 6 janelas da v8 (BRAP3 2020, CASH3 30/06/2024, CSNA3, MBRF3, SYNE3 e TAEE11) e em 3 fora dela (CMIG3, SBSP3 e TIMS3). As duas leituras estão em `divergencias_yahoo_b3.csv`.
