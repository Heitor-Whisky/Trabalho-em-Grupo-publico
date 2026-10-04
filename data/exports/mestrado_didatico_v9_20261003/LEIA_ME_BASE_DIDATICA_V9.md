# Base didática v9: 47 companhias recuperadas, retornos conferidos e informação conhecida na formação (03/10/2026)

A v9 revisa a [v8](../mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md) em sete pontos, que estão no [plano](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md). As regras da v8 continuam valendo:
- datas de formação comuns;
- papel ON > PN > Unit, com liquidez de 95%;
- modelos básico e ampliado;
- winsorização 1/99 por data;
- divisão em construção (até 2019) e teste (de 2020 em diante).

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. A saída do gretlcli está em [saida_gretl.txt](saida_gretl.txt).

| | v8 | v9 | v9 sem as recuperadas |
|---|---:|---:|---:|
| Datas de formação | 54 (03/2013 a 06/2026) | 54 (03/2013 a 06/2026) | 54 |
| Observações | 7.380 | **8.679** | 7.398 |
| Companhias | 230 | **277** | 230 |
| Amostra comum (modelo ampliado) | 7.269 | **8.504** | — |
| Construção / teste | 3.252 / 4.128 | **3.857 / 4.822** | — |
| Linhas com retorno da série B3 | 982 | 1.342 | — |

**As 7.380 linhas da v8 continuam todas na v9.** Fora das colunas winsorizadas, os valores delas só mudam nas janelas com retorno corrigido (ponto 1). A atribuição completa está em [comparacao_v8_v9](../../audits/didatico_v9_20261003/comparacao_v8_v9/resumo.json): nenhuma linha perdida e nenhuma célula sem explicação.

## 1. Retornos conferidos entre o Yahoo e a B3

Cada janela que tem retorno pelas duas fontes foi recalculada pela série de retorno total da B3, nas mesmas datas ([revisao_v9_20261003](../../audits/revisao_v9_20261003/LEIA_ME.md)).
- **Divergências:** 41 janelas diferem em mais de 5 pp.
- **Regra de decisão:** é mecânica. Uma janela só é corrigida para a B3 quando há um dia identificado, apoio independente (um provento que o Yahoo omitiu ou contou errado, ou uma barra inconsistente) e um movimento bruto da COTAHIST compatível com a B3 e incompatível com o Yahoo.
- **Verificação independente:** cada decisão foi verificada de forma independente, e só se corrige quando as duas avaliações concordam.
- **Resultado:**

  | Decisão | 277 | Recuperadas |
  |---|---:|---:|
  | Corrigida para a B3 | 20 | 3 |
  | Yahoo confirmado | 4 | 0 |
  | Inconclusiva | 12 | 2 |

  As inconclusivas mantêm o retorno do Yahoo e ficam marcadas.
- **Na base:** 19 linhas usam o retorno corrigido, 18 das 277 e 1 das recuperadas (AMBP3, 30/09/2023). As outras 4 correções caem em janelas que não entram na amostra principal: 2 das 277, e DEXP3 e LUPA3, das recuperadas.
- **Colunas:** o retorno original fica em `return_original_3m` e a correção em `return_correction_3m`, com a evidência.
- **Limitação:** as 188 janelas com diferença entre 1 e 5 pp ficam marcadas (`divergencia_1_5pp`), mas não foram diagnosticadas uma a uma.

## 2. Winsorização sobre a população conhecida na formação

Os limites de 1% e 99% de cada indicador, por data, passam a ser calculados sobre todas as companhias elegíveis com a informação disponível na formação, maturação incluída, e não mais só sobre as que acabaram com retorno observado.
- **Retornos:** continuam winsorizados sobre a amostra realizada (são conhecidos só na saída).
- **Mudanças:** estão em [mudancas_winsorizacao.csv](mudancas_winsorizacao.csv), por variável e data.

## 3. Tempo do retorno e maturação

- **Maturação** (decisão do pesquisador): ainda pede 4 datas anteriores, mas conta as datas em que a companhia já era elegível com a informação da formação, sem exigir retorno observado. Isso acrescenta 18 linhas das 277. O cenário `maturacao_v8` usa a regra antiga: 8.648 linhas.
- **Colunas novas:**
  - `return_known_date`: a saída da janela;
  - `previous_window_known_at_formation`;
  - `formation_is_trading_day`.

  Em 3.784 linhas, que são todo 31/12 e todo fim de trimestre que cai em fim de semana, a janela da data anterior ainda não terminou na formação. **Numa estimação por janela expansiva, a data t só pode usar linhas com `return_known_date` ≤ data de formação de t.** A divisão fixa construção/teste não tem esse problema.

## 4. Alertas por janela

Colunas de [alertas_janela](../../audits/revisao_v9_20261003/proventos/alertas_janela.parquet), que vão também ao Gretl como 0/1:
- `return_cross_check`: a conferência entre as fontes;
- `restituicao_capital_na_janela`;
- `provento_repetido_na_janela`, com o retorno alternativo em `ret_alt_prov_rep_pct`;
- `marca_x_sem_fator_na_janela`;
- `situacao_especial_na_janela`: pregões em recuperação judicial ou extrajudicial, sancionada, concordatária ou BDI 58;
- `bdi58_na_janela`.

`janela_com_alerta` marca as janelas com dúvida de fonte ou de provento, ou com situação especial: 921 linhas, das quais 460 são de recuperadas por situação especial. O cenário `sem_janelas_com_alerta` tem 7.758 linhas.

## 5. Crescimento da receita

O período comparado fica explícito: `revenue_growth_months`, `revenue_growth_comparative_months` e `revenue_growth_expected_months`. Também há alertas, nenhum deles com exclusão:
- `revenue_growth_period_irregular`: 3 linhas;
- `revenue_growth_prior_base_assets_pct`: a base do ano anterior sobre o ativo, anualizada;
- `revenue_growth_small_base`: base abaixo de 1% do ativo, 213 linhas. Substitui o alerta antigo sobre a receita TTM.
- `revenue_current_zero`;
- `same_statement_as_previous_date`.

O cenário `crescimento_sem_base_pequena` tem 8.437 linhas. Os extremos (acima de 300% ou abaixo de −80%) estão classificados em [crescimento_extremos.csv](crescimento_extremos.csv). As restrições prontas para o Gretl estão em [restricoes_gretl.inp](restricoes_gretl.inp).

## 6. Cobertura por companhia

As duas tabelas são só descritivas:
- **[cobertura_empresas.csv](cobertura_empresas.csv):** uma linha para cada uma das 337 companhias do universo, inclusive as 60 sem linhas, com o motivo. Traz as etapas (demonstração, contabilidade utilizável, papel elegível, elegível na formação, retorno observado, linha final), a primeira e a última data, a sequência mais longa, as perdas por motivo (saída de bolsa, quebra da série B3) e os alertas de série curta (4, 8 e 12 datas).
- **[estado_empresa_data.csv](estado_empresa_data.csv):** uma linha por companhia e data.

## 7. Companhias recuperadas

São 58 companhias excluídas na round5 por limites de intervalo de cotação e recuperadas na [reavaliação da round14](../../research/round14/LEIA_ME.md). Os intervalos excluíam negociações do mesmo papel em situação especial.
- **Fonte contábil:** o painel [v10g](../v10g_20261003/LEIA_ME_V10G.md). As 277 continuam idênticas à v10f.
- **Fontes de mercado:**
  - [COTAHIST](../../research/cotahist_b3_recuperadas_20261003/LEIA_ME.md), com o BDI 58 aceito como o mesmo papel, com alerta;
  - [proventos da B3](../../research/eventos_b3_recuperadas_20261003/LEIA_ME.md);
  - [Yahoo](../../research/precos_yahoo_20261003/LEIA_ME.md);
  - [séries de retorno total da B3](../../research/serie_b3_recuperadas_20261003/LEIA_ME.md).
- **Linhas na base:** 47 das 58 têm linhas, num total de 1.281 (591 na construção e 690 no teste). A estimativa da round14 era de cerca de 1.400.
- **PRIO Forte:** fica restrita a 31/03/2015–06/01/2023, data de formação e janela de retorno; 11 linhas ficam de fora.
- **Coluna e cenário:** `recovered_company` (no Gretl, `recovered`) marca as recuperadas, e o cenário `sem_recuperadas` volta às 230 companhias (7.398 linhas).

**Atenção: as recuperadas mudam a distribuição dos indicadores.** São em boa parte companhias em recuperação judicial, várias com patrimônio negativo:

| Variável winsorizada | v8 (média / desvio-padrão) | v9 (média / desvio-padrão) | Recuperadas (média / desvio-padrão) |
|---|---|---|---|
| Patrimônio/ativo (%) | 42,5 / 20,6 | 31,2 / 52,7 | −29,6 / 103,8 |
| ROA (%) | 4,2 / 8,6 | 2,4 / 13,4 | −7,6 / 23,7 |
| Endividamento/ativo (%) | 28,9 / 17,6 | 31,8 / 23,5 | 48,0 / 39,9 |
| Retorno trimestral (%) | 3,2 / 24,3 | 2,7 / 27,2 | −0,6 / 37,8 |

Isso reduz o viés de sobrevivência, mas aumenta a dispersão. As comparações com e sem as recuperadas estão em [descritivas_v8_v9.csv](../../audits/didatico_v9_20261003/comparacao_v8_v9/descritivas_v8_v9.csv).

**Diferenças de método das recuperadas:**
- não têm mapeamentos contábeis curados, e os controles contábeis delas são os automáticos;
- 3 têm a falência decretada (MMX, Brasil Pharma e Tecnosolo) e entram pela mesma regra das empresas em recuperação judicial, com o alerta de situação especial (decisão do pesquisador).

## Cenários

Os cenários da v8 continuam, e os novos são estes:

| Cenário | Observações | Companhias |
|---|---:|---:|
| `maturacao_v8` | 8.648 | 277 |
| `sem_janelas_com_alerta` | 7.758 | 272 |
| `crescimento_sem_base_pequena` | 8.437 | 273 |
| `sem_recuperadas` | 7.398 | 230 |

Os demais estão em [sensibilidade.csv](sensibilidade.csv).

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# reavaliação das 60 e painel v10g: data/research/round14/LEIA_ME.md e data/audits/v10g_20261003/LEIA_ME.md
# mercado das recuperadas: LEIA_MEs de data/research/*_recuperadas_20261003 e precos_yahoo_20261003
& $py data/audits/formacao_v9_20261003/candidatos/preparar_candidatos_v9.py final
& $py -m marketdata.services.formation_panel data/audits/formacao_v9_20261003/formacao_sem_correcoes.json
& $py data/audits/revisao_v9_20261003/retornos/diagnosticar.py
& $py data/audits/revisao_v9_20261003/proventos/classificar.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v9_20261003/formacao.json
& $py data/audits/didatico_v9_20261003/preparar_metadados.py
& $py data/audits/didatico_v9_20261003/gerar_config_v9.py
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v9.json
```

**Travas.** Com o código desta versão e sem as chaves novas, as configurações antigas reproduzem todas as tabelas Parquet das suas saídas oficiais ([travas](../../audits/didatico_v9_20261003/travas/resultado.json)):
- formações v5 a v8;
- bases v4 a v8.

Na formação v8, só muda o caminho relocado do arquivo suplementar. O arquivo é o mesmo.
