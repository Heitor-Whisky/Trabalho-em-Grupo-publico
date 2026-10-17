# Base v12 (17/10/2026)

A base v12 é a base de estimação construída sobre o [painel v12](../v12_20261017/LEIA_ME_V12.md) e a [formação v12](../../audits/formacao_v12_20261017/LEIA_ME.md), com a configuração [prepare_didactic_panel_v12.json](../../../examples/prepare_didactic_panel_v12.json). Essa configuração herda da v11.4 (`extends`) e foi gerada por [gerar_config_v12.py](../../audits/didatico_v12_20261017/gerar_config_v12.py).

**9.293 observações de 320 companhias.** A v11.4 tinha 9.211 de 307.

| Amostra | Linhas |
|---|---:|
| Modelo básico | 9.293 |
| Modelo ampliado (amostra comum) | 9.108 |
| Opcional | 9.101 |
| Mercado | 8.755 |
| Construção / teste | 4.122 / 5.171 |

O portão de qualidade é exigido e passou sem falha ([qualidade](qualidade/qualidade.json)).

## Novidades

- **Universo novo:** 13 das 59 companhias novas têm linhas na base, 78 ao todo (`new_v12`, cenário `sem_novas_v12`). As outras não passam na liquidez, na maturação ou no período.
- **Regressoras de mercado**, conhecidas na formação e sem linhagem contábil (`market_columns`). São opcionais e não tiram linhas da amostra principal:
  - `ln_me`: log do valor de mercado no mês da formação, da capitalização documental do FF3;
  - `bm`: book-to-market, o patrimônio líquido da demonstração sobre o valor de mercado;
  - `mom_pct`: momento 12-1;
  - `beta_capm`: CAPM com 24 a 60 meses até o mês anterior.

  O conjunto `mercado` é o ampliado mais essas quatro.
- **Dependentes alternativas:** `ret_capm_pct` e `ret_ff3_pct`, os retornos da janela ajustados por CAPM e Fama-French 3 com os fatores do NEFIN, winsorizados.
  - Ficam nulos sem beta ou quando a janela termina depois de 03/07/2026, o fim do NEFIN.
  - Há 9.012 linhas com valor.
- **Marcas e cenários das correções da v12** ([marcas_v12.csv](../../audits/didatico_v12_20261017/marcas_v12.csv)): uma marca por hipótese ou correção, lida da trilha das regressoras. Cada cenário tira as linhas pela presença da marca, o critério mais conservador (D3 do plano).

  | Cenário | Linhas | Companhias |
  |---|---:|---:|
  | Principal | 9.293 | 320 |
  | `sem_controladores` | 8.515 | 296 |
  | `sem_tolerancia` | 9.024 | 320 |
  | `sem_rota_fiscal` | 9.136 | 317 |
  | `sem_escala` | 9.279 | 320 |
  | `sem_datacao_e2` | 9.274 | 320 |
  | `sem_escopo_operando` | 9.291 | 320 |
  | `sem_camil` / `sem_cemig` / `sem_mills` | 9.289 / 9.292 / 9.293 | 320 |

  O [resumo das marcas](../../audits/didatico_v12_20261017/resumo_marcas_v12.json) conta, para cada marca, as linhas marcadas cujas regressoras não mudaram de valor contra a v11.2.
- **Pendências de retorno fechadas:**
  - **Eletropaulo 30/06/2018:** corrigida pelo preço observado do direito de subscrição. É uma linha nova.
  - **Fictor:** a marca `ir_diferido_revertido` tem cenário próprio (9.292 linhas).
  - **E14, regra completa da COTAHIST:** cenário `regra_completa_cotahist` (9.337 linhas).
  - **Direito no preço mínimo:** cenário `sem_direito_no_preco_minimo` (9.281 linhas).
  - **Azul 30/09/2025:** entra só no cenário `incluir_azul_20250930`, a −92,623%, em `cenarios_linhas_adicionais`. É a decisão registrada no E09.
  - **Teste de provento repetido:** feito nas janelas que a v11.4 não testara, 507 delas. O estado (`provento_repetido_estado`) passa a considerar testadas só as janelas da série B3 da v9.

- **Curadoria dos 56 saltos de ativo** ([curadoria_saltos](../../audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/LEIA_ME.md)): são os saltos sem curadoria que alcançavam linhas da base. A decisão de cada um tem documento.
  - 8 são quebras de comparabilidade documentadas e entram nos alertas de comparabilidade, que passam de 262 para 280 linhas da base.
  - 47 são crescimento real sem quebra.
  - 1 fica sem evidência (OSX 3T21).

## Trava v11.4 → v12 ([trava_v12.json](../../audits/didatico_v12_20261017/trava_v12.json))

Toda diferença tem causa classificada.

**Linhas novas (88):**
- 78 de companhias novas;
- a Eletropaulo 30/06/2018;
- 9 por mudança documentada do painel, em 5 companhias.

**Linhas que saem (6):** Ambev S.A. em 2015 e IMC em 2016. Pelo D1 (identidade do emissor), o ABEV3 e o MEAL3 só começam no próprio ISIN. As formações anteriores ficam sem papel, e a maturação de quatro formações utilizáveis não fecha.

**Contax 31/12/2019:** a correção está na formação (a saída no ATMP3 mais o direito), mas a linha fica fora da base. A regra exige a janela dentro da ocorrência do papel e só aceita o código sucessor para correções de sucessão ou de OPA.

**Células alteradas nas linhas comuns:**

| Causa | Células |
|---|---:|
| Insumos da v12 (arquivos de preço, mesmo retorno) | 6.380 |
| Curadoria dos saltos de ativo (alertas de comparabilidade novos) | 211 |
| Winsorização, porque os limites por data mudam com a população | 4.843 |
| Painel v12 | 643 |
| Contagens por companhia | 606 |
| Teste de provento | 154 |
| D1 | 152 |
| Correções | 3 |

## Estimação ([data/audits/estimacao_v12_20261017](../../audits/estimacao_v12_20261017))

Os modelos, a janela expansiva e as medidas são os da v11 (`estimar_v12.py`, `comparar_mesma_amostra_v12.py`).

**Dentro da amostra:**
- o ROA segue positivo e significativo no MQO com efeito de data e no Fama-MacBeth;
- no conjunto mercado, o momento é positivo (t de cerca de 3,5 no MQO) e o tamanho de mercado é negativo, forte nos efeitos fixos.

**Fora da amostra:**
- nenhum modelo supera a média histórica, nem com o retorno nem com o excesso sobre o Ibovespa, o CAPM ou o FF3;
- na mesma amostra, as regressoras de mercado pioram a previsão do ampliado (Diebold-Mariano p ≈ 0,03 no MQO agrupado).

**Universo novo:** o efeito sobre os resultados é pequeno, pela amostra `sem_novas_v12`.

## Arquivos

Os mesmos da v11.4:
- `base_principal`, `base_gretl.csv`, `abrir_no_gretl.inp`, que roda sem erro ([saida_gretl.txt](saida_gretl.txt));
- `restricoes_gretl.inp`, `sensibilidade.csv`, `cenarios_linhas_adicionais.csv`, `dicionario` e `qualidade/`.

Planilha de leitura: [BASE_ESTUDO_MESTRADO_v12.xlsx](../../../BASE_ESTUDO_MESTRADO_v12.xlsx).

## Limitações

- **Fim dos fatores:** os fatores do NEFIN acabam em 03/07/2026. As janelas da formação de 30/06/2026 não têm retorno ajustado.
- **Hipóteses contábeis:** as hipóteses da v12 estão marcadas e têm cenário. A principal as usa.
- **EUCA4 30/09/2011:** fica `inconclusivo` no teste de provento, como os 13 casos da v9. A janela tem alerta e o retorno não muda.
