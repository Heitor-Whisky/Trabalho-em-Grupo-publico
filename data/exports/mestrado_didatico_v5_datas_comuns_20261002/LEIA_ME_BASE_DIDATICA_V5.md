# Base didática v5: datas de formação comuns (02/10/2026)

**Substituída em 02/10/2026 pela [v6](../mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md)** (papel ON primeiro, liquidez na formação, Ibovespa). Foi adotada no mesmo dia segundo a [avaliação de adequação](../../../docs/pesquisa/ADEQUACAO_BASE_MESTRADO.md). A anterior é a [v4](../mestrado_didatico_v4_sobre_v10d_20261002/LEIA_ME_BASE_DIDATICA_V4.md), com datas de evento.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. O script foi testado no gretlcli: 5.344 linhas, painel montado, 5.264 linhas na amostra comum.

## Em uma página

| | |
|---|---|
| Unidade | Companhia × data de formação (fim de trimestre civil) |
| Observações | **5.344**, de **175 companhias**, em **53 datas**: 31/03/2013 a 31/03/2026 |
| Variável dependente | Retorno de 3 meses: do 1º pregão após a formação ao 1º pregão no fim do trimestre seguinte, com o fechamento ajustado do Yahoo |
| Modelo básico | ROA, patrimônio líquido/ativo, log do ativo |
| Modelo ampliado | Básico + FCO/ativo médio, crescimento da receita, dívida/ativo |
| Opcional | Caixa/ativo e giro do ativo |
| Amostra comum | `complete_expanded = 1`: **5.264** linhas (98,5%); com as opcionais, 5.261 |
| Divisão temporal | `split`: construção até 2019 (2.135 obs., 103 companhias) e teste de 2020 a 2026 (3.209 obs., 173 companhias); `formation_date` permite a janela crescente |
| Controles | Log do ativo, setor CVM (`sector`) e data (`time_id`) |

## 1. Como cada observação é formada

**Datas.** Último dia de março, junho, setembro e dezembro. A primeira data utilizável é 31/03/2013 e a última, 31/03/2026. O painel de formação começa em 30/06/2011, mas 2011 não tem liquidez calculável (exige um ano de negociação) e a regra de maturação consome as quatro primeiras datas de cada companhia.

**Informação.** Em cada data, a demonstração mais recente que a CVM já tinha recebido: maior data de referência e, em empate, a entrega mais recente. A idade máxima é de 200 dias desde a referência contábil; na amostra, a mediana é de 92 dias e o máximo, 184. A defasagem entre o fim do trimestre contábil e o uso da informação fica entre 6 e 10 semanas, coerente com os prazos da CVM. Em 583 casos do painel de formação uma mesma demonstração serve a duas datas, porque a seguinte ainda não tinha sido entregue.

**Instrumento e liquidez.** São os da própria observação. Quando a demonstração usada não tem instrumento associado (as recebidas em 2026, depois do fim da cobertura da B3), entram os da observação anterior mais recente da companhia, marcada em `instrument_carried_from` (160 linhas da amostra). A liquidez é sempre medida antes da entrega: presença de 95% e cobertura completa no ano anterior. Para as datas de 2026, a janela de liquidez termina em dezembro de 2025, ou seja, ela está até três meses defasada, mas continua anterior à formação.

**Retorno.** O calendário de pregões vem da própria série de preços: dias em que pelo menos 20 símbolos têm volume positivo (4.146 dias; dois pregões da B3, 26/04/2013 e 26/07/2013, não existem no Yahoo para quase todos os símbolos). Entrada no primeiro pregão depois da formação e saída no primeiro pregão na data da formação seguinte ou depois. Os dois extremos precisam ter fechamento ajustado e volume positivo. As janelas são contíguas: quando o fim do trimestre cai num fim de semana, a saída de uma janela é o mesmo pregão da entrada da seguinte (2.215 casos), e o retorno de t−1 se realiza no preço de entrada de t.

**Preços.** Fechamento ajustado diário do Yahoo, coletado em 02/10/2026 ([registro](../../research/precos_yahoo_20261002/LEIA_ME.md)). O Yahoo cobre 220 dos 349 instrumentos da seleção; os 129 restantes também não tinham dados na coleta de 16/09 e nenhuma linha da v4 os usava. Recalculados nas datas da v4, os retornos coincidem em todas as 5.336 observações (diferença máxima de 1,3 × 10⁻⁶).

## 2. Variáveis

| Gretl | Origem | Definição |
|---|---|---|
| `ret3m_pct`, `ret3m_w` | `return_future_pct` | Retorno futuro de 3 meses, em %, original e winsorizado por data |
| `roa_pct`, `roa_w` | `net_income_total_ttm / assets_average` | Lucro líquido total TTM sobre ativo médio |
| `eq_assets_pct`, `eq_assets_w` | `equity_total / assets` | Patrimônio líquido total sobre ativo total (117 valores negativos preservados) |
| `ln_assets` | `ln(assets)` | Tamanho |
| `cfo_assets_pct`, `cfo_assets_w` | `cfo_ttm / assets_average` | FCO TTM sobre ativo médio (798 negativos) |
| `growth_pct`, `growth_w` | `revenue_ytd_yoy_same_doc` | Crescimento da receita acumulada no ano, comparativo do mesmo documento |
| `debt_assets_pct`, `debt_assets_w` | `financial_debt_identified / assets` | Dívida financeira sobre ativo (214 zeros reportados) |
| `cash_assets_pct`, `cash_assets_w` | `cash / assets` | Caixa e equivalentes sobre ativo |
| `turnover`, `turnover_w` | `asset_turnover_ttm` | Receita TTM sobre ativo médio (vezes) |
| `complete_basic`, `complete_expanded`, `complete_optional` | | 1 quando a linha é completa para o conjunto |
| `split` | | `construction` ou `test` |
| `time_id`, `formation_date`, `filing_date`, `ref_date` | | Trimestre da formação (ano × 4 + trimestre − 1), data de formação, data de recebimento e referência contábil |
| `*_known` | | 1 quando a variável opcional era conhecida na data de formação |

O dicionário completo está em [dicionario.csv](dicionario.csv). Prejuízos, FCO negativo e patrimônio negativo são preservados; os zeros de dívida são valores reportados; ausência de informação fica nula.

**Crescimento da receita.** A definição principal é a acumulada no ano dentro do mesmo documento, que compara período atual e comparativo do mesmo arquivo e por isso nunca mistura bases contábeis. Está presente em 5.273 das 5.344 linhas. O cenário `crescimento_ttm_no_corte` usa o TTM no corte, que só existe com base comprovada (4.390 linhas). A distribuição tem cauda pesada: 32 linhas com |crescimento| acima de 200% e 8 acima de 1.000%, em geral receitas muito pequenas no ano anterior.

**Winsorização.** Feita dentro de cada data de formação, nos percentis 1 e 99 daquela data, para a dependente e as regressoras contínuas. Com 53 a 161 companhias por data, isso corta cerca de uma observação em cada extremo; por isso um crescimento de milhares por cento pode sobreviver (o máximo de `growth_w` é 5.759%). Os percentis estão em [config_used.json](config_used.json) e podem ser estreitados; os limites por data estão em [limites_winsorizacao.csv](limites_winsorizacao.csv). As colunas originais ficam na base.

## 3. Tamanho da amostra

| Ano da formação | Observações | Companhias |
|---|---:|---:|
| 2013 | 240 | 66 |
| 2014 | 287 | 78 |
| 2015 | 304 | 82 |
| 2016 | 302 | 80 |
| 2017 | 309 | 83 |
| 2018 | 324 | 89 |
| 2019 | 369 | 97 |
| 2020 | 384 | 103 |
| 2021 | 420 | 113 |
| 2022 | 474 | 133 |
| 2023 | 540 | 154 |
| 2024 | 604 | 159 |
| 2025 | 626 | 163 |
| 2026 (só março) | 161 | 161 |

Por data: de 53 companhias (março de 2013) a 161 (março de 2026), mediana 93. Por companhia: mediana de 29 observações; 12 companhias têm menos de 8. O retorno médio é de 3,1% ao trimestre (mediana 0,7%), entre −90% e +330%; 31 observações têm |retorno| acima de 100% e estão marcadas em `extreme_flag`.

**Filtros**, do painel de formação (13.714 companhia-datas) à amostra, em [filtros_perdas.csv](filtros_perdas.csv):

| Passo | Removidas | Restantes |
|---|---:|---:|
| Sem janela de liquidez calculável (sem instrumento na data) | 1.568 | 12.145 |
| Liquidez abaixo de 95% ou desconhecida | 3.198 | 8.947 |
| Instrumento ou retorno indisponível (sobretudo os 129 símbolos fora do Yahoo) | 2.645 | 6.302 |
| Sem volume num dos extremos | 34 | 6.268 |
| Lacuna interna do lucro TTM | 30 | 6.238 |
| Regressora obrigatória ausente ou inválida | 50 | 6.188 |
| Regressora não conhecida na formação | 130 | 6.058 |
| Escopo misto | 2 | 6.056 |
| Maturação: menos de 4 datas anteriores utilizáveis | 712 | **5.344** |

As posições faltantes dentro do período de cada companhia (367, em 80 companhias) têm motivo em [lacunas_amostra.csv](lacunas_amostra.csv).

**Cenários** ([sensibilidade.csv](sensibilidade.csv)):

| Cenário | Observações | Companhias |
|---|---:|---:|
| main | 5.344 | 175 |
| crescimento_ttm_no_corte | 5.344 | 175 |
| sem_maturacao | 6.056 | 181 |
| ampliado_obrigatorio | 5.253 | 174 |
| sem_exigencia_negociacao_nos_extremos | 5.377 | 176 |
| idade_maxima_120_dias | 5.108 | 174 |
| referencias_2012_2024 | 4.654 | 170 |

## 4. Auditoria de informação futura

**Só usam o passado:** a escolha da demonstração (recebida até a data); a disponibilidade de cada regressora (`result_available_from` ≤ data de formação, conferida variável a variável); a liquidez (janela encerrada antes da entrega); a winsorização (corte transversal da própria data); a maturação (conta só datas anteriores); o instrumento herdado (observação anterior).

**Usam o período inteiro, e ficam como limitações:** o universo das 277 companhias (cinco exercícios de ITR e DFP entre 2011 e 2025); a exigência de janela completa, que exclui o último trimestre de quem sai de bolsa; os ajustes do Yahoo por proventos, que refletem o histórico conhecido em 02/10/2026 (os níveis mudam, as razões entre datas não).

**Para a comparação preditiva:** estime os dois modelos sobre `complete_expanded = 1`; na janela crescente, use as datas até t−1 para prever t (o retorno de t−1 se realiza no preço de entrada de t); na divisão fixa, construção até 2019 e teste de 2020 em diante. Avalie a previsão na dependente original (`ret3m_pct`), não na winsorizada.

## 5. Outras limitações

- Os dados abertos da CVM guardam só a versão sobrevivente de cada documento; a data de recebimento é a dessa versão ([variantes](../../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)).
- 329 linhas usam escopo individual herdado por continuidade (`scope_inherited`).
- Duas linhas têm receita TTM negativa, e com ela giro negativo.
- A última data (31/03/2026) usa o DFP 2025 ou o ITR do 3º trimestre de 2025; o painel não tem referências de 2026.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# 1. preços (rede): ver data/research/precos_yahoo_20261002/LEIA_ME.md
# 2. painel de formação e retornos
& $py -m marketdata.services.formation_panel data/audits/formacao_v5_20261002/formacao.json
# 3. metadados de linhagem (lê a linhagem PIT da v10d, removida na limpeza de 03/10/2026:
#    use o metadados_v10d.parquet guardado em data/audits/didatico_v5_20261002/ e pule este passo)
& $py data/audits/didatico_v5_20261002/preparar_metadados.py
# 4. base
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v5_common_dates.json
```

Uma saída nova precisa ir para uma pasta nova. Com o mesmo código, a configuração da v4 continua reproduzindo a v4 célula a célula ([trava](../../audits/didatico_v5_20261002/trava_v4/resultado.json)).
