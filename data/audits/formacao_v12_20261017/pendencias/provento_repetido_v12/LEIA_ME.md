# Provento repetido nas janelas B3 da formação v12 ainda não testadas (pendência da v12)

Executar da raiz: `MKL_THREADING_LAYER=sequential PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/provento_repetido_v12/testar_v12.py`.
A execução é leve: lê só os pregões dos papéis das janelas.
A pasta fica em `data/`, ignorada pelo git (`.gitignore`: `/data/`). Para versionar, use `git add -f`.

## O que é

O teste de provento repetido da v9 roda aqui **sem mudar regra nenhuma** nas janelas da série B3 da formação v12 final que ainda não tinham sido testadas.
- **Regras:** as de `data/audits/revisao_v9_20261003/proventos/classificar.py` e `comum.py`. A tolerância relativa é 1e-8. O ruído vem dos 250 pregões até o dia ex, com mínimo de 20. Há o teste do movimento bruto. A gravidade é parcelas > inconclusivo > repeticao > codigo_duplo.
- **Script:** [testar_v12.py](testar_v12.py) é uma cópia adaptada de [../provento_repetido_nao_testado/testar.py](../provento_repetido_nao_testado/LEIA_ME.md), o teste das 149 janelas da v11.4. As funções são as mesmas.

**Janelas:** as de `resultado/retornos_formacao.parquet` (3 meses, com retorno) cujo retorno usa a série B3, pela regra de `marketdata/services/return_crosscheck.py`.
- `somente_b3`: provider_symbol `.B3` sem correção.
- `corrigido_para_b3`: correção `b3_series`.
- Isso dá 2.204 janelas, conferidas uma a uma contra `alertas/alertas_janela_v12.parquet`.
- Ficam fora 164 janelas B3 sem retorno e 45 janelas `.B3` com correção documental ou de OPA.

| grupo | definição | janelas |
|---|---|---:|
| `nova_v12` | todas as janelas B3 das 59 companhias novas (`universo_v12.parquet`, `new_v12`); 26 delas têm janela B3 | 192 |
| `antiga_nao_testada` | as demais janelas B3 sem janela idêntica (companhia, formação, provider_symbol, entrada e saída) entre as da série B3 testadas na v9 (1.788) ou entre as 149 | 166 |

Já testadas e por isso fora: 1.697 idênticas às da v9 e as 149.

**Sétima construção, `v12`** ([serie_b3_v12_20261017](../../../../research/serie_b3_v12_20261017/LEIA_ME.md)), montada como no seu `construir.py`:
- **Eventos:** os de `eventos_b3_v12_20261017` mais os dos códigos AMBV, GETI e IMCH da coleta das 277, juntados com `diagonal_relaxed`.
- **Mapa código -> companhia:** `candidatos_novas_base.csv` (com o antecessor BRIT) mais AMBV3, GETI4 e IMCH3 de `janelas_ticker_v12.csv`. Isso dá AMBV -> 018112, GETI -> 018350 e IMCH -> 022438.
- **AMBV4.B3 e GETI3.B3** ficam na construção das 277, como na formação. A série guarda a companhia antiga do símbolo (023264 e 018970), e o teste usa a companhia da série.
- **Conferência:** os eventos vinculados refeitos com `total_return` são iguais, célula a célula, a `eventos_vinculados.parquet` (289 eventos).

## Conferências (todas passaram)

- **Reprodução da v9:** as funções refizeram as 1.788 janelas B3 dos alertas da v9 de duas formas:
  - (A) com os insumos da v9;
  - (B) com o Ibovespa e o calendário da v12 e as sete construções.

  Nos dois casos as classes são iguais (24 `codigo_duplo`, 13 `inconclusivo`), o `ret_alt_prov_rep_pct` é igual e os 45 eventos são iguais, com diferença 0.
- **As 149, refeitas com as sete construções:**
  - com os insumos da rodada anterior, `resultado_teste.parquet` sai idêntico célula a célula;
  - com os insumos da v12, também sai idêntico (1 `codigo_duplo`, 148 `sem_repeticao`).
- **Construção dos símbolos:** os símbolos das novas estão na construção esperada (v12, ou 277 para AMBV4.B3 e GETI3.B3).
- **Retorno usado:** é igual ao da série B3 nas pontas nas 358 janelas, com diferença máxima de 2e-16.
- **Pregões:** os das construções são iguais aos de `candidatos/series_b3_formacao_v12.parquet` nos 43 símbolos que estão lá (47.976 pregões, nenhuma diferença). Os outros 51 são papéis `.SA` corrigidos para a B3, que não entram nesse arquivo.
- **Proventos repetidos da construção v12:** dos 10 de `proventos_repetidos.csv`, os 2 com data ex dentro de uma janela testada (BRST3, 2023 e 2024) são exatamente os 2 eventos encontrados aqui.

## Resultado

| grupo | sem_repeticao | codigo_duplo | inconclusivo | total |
|---|---:|---:|---:|---:|
| `nova_v12` | 190 | 2 | 0 | 192 |
| `antiga_nao_testada` | 158 | 6 | 2 | 166 |

Nenhuma janela deu `parcelas` ou `repeticao`.

**`codigo_duplo` (k = 1):** o mesmo provento aparece uma vez em cada código e a série soma uma vez. Não há retorno alternativo.
- BRST3 em 2023-03-31 e 2024-03-31: BRIT/BRST, a linhagem da Brisanet.
- AXIA3 em 2012-03-31: AXIA/ELET.
- ATOM3 em 2021-03-31: ATOM/FASA/FICT.
- SAUD3 em 2014-03-31 e 2025-03-31: ODPV/SAUD.
- TAEE11 em 2014-06-30 e 2015-09-30: TAEE/TRNA.

**`inconclusivo`:** os dois casos estão abaixo.

| janela | provento | o que o teste viu | retorno usado | alternativo |
|---|---|---|---:|---:|
| EUCA4 (BR_CVM_005770), 2011-09-30 | JCP de 26/12/2011, k = 2, contado uma vez pela série | os dois resíduos (0,069 e 0,113) passam do p99 (0,045) | 6,57% | 11,29% (+4,72 pp) |
| CLSC4 (BR_CVM_002461), 2021-12-31 | JCP de 31/03/2022, k = 2 com valores dentro da tolerância, contado duas vezes pela série | os dois resíduos ficam abaixo do p95 | −8,95% | −8,95% |

- **EUCA4:** é a **única janela com alternativo a mais de 1 pp do usado**.
- **CLSC4:** pela regra da v9, o alternativo (k vezes) é igual ao usado. A hipótese contrária é contar uma vez, o que dá −9,64% (−0,69 pp).

**Por que as 166 antigas não tinham sido testadas** (`motivo_nao_testada`):
- **77 idênticas a uma janela da v9 fora da série B3:** são `concordante`, `divergencia_1_5pp` ou `divergente_inconclusivo` na v9, depois corrigidas para a B3.
  - 54 delas estão na base v11.4 como `sem_repeticao` **sem nunca terem sido testadas**. O estado de `quality_flags.dividend_test_state` olha todos os alertas da v9, não só os da série B3.
  - Entre essas 54, o teste achou 5 janelas com repetição: CLSC4 `inconclusivo`, SAUD3 ×2 e TAEE11 ×2 `codigo_duplo`.
- **80 com chave fora dos alertas da v9:**
  - 59 das 32 da v11 e 8 da v11.2;
  - 9 de companhias antigas que estavam `no_instrument` na formação v9 e ganharam papel depois: EUCA4, SHUL4, PCAR4 ×3, GFSA3, GRND3, LIGT3 e LUPA3;
  - 4 da Fictor (ATOM3, 2020-06 a 2021-03), sem linha na formação v9.
- **9 com a chave na v9 e outra janela:** GOLL54 e AZUL3, pela sucessão.

As 166 existem idênticas na formação v11.2.

## Saídas

- **`resultado_teste_v12.parquet`:** uma linha por janela, com as colunas:
  - company_id, formation_date (Date), ticker, provider_symbol, b3_symbol, construcao_serie, entry, exit;
  - return_cross_check, `grupo`, `motivo_nao_testada`, `estado_na_base_v11_4`;
  - retorno usado em %, `provento_repetido_na_janela` (nulo sem repetição), `ret_alt_prov_rep_pct`, `ret_uma_vez_pct`, `dif_alt_menos_usado_pp`, `provento_repetido_estado_novo`.

  `alertas/montar_alertas_janela_v12.py` lê este arquivo (TESTS) na mesma janela.
- **`proventos_repetidos_janelas_v12.csv`:** os eventos, no formato da v9 mais a coluna `grupo`.
- **`resultado.json`:** as contagens por grupo, classe, construção e motivo, as conferências, e o sha256 de insumos, código e saídas.
