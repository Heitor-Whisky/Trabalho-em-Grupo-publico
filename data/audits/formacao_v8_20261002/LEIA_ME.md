# Formação v8: ITR 2026, retorno total da B3 para papéis sem Yahoo e CDI (02 e 03/10/2026)

Mesmas regras da [formação v6/v7](../formacao_v6_20261002/) (ON > PN > Unit, liquidez medida na data de formação, Ibovespa, retorno do papel mais negociado), com três mudanças.

## 1. Painel com o ITR 2026

O painel contábil é o v10f ([LEIA_ME](../../exports/v10f_20261002/LEIA_ME_V10F.md)), que tem as referências de 2026.

**Em 30/06/2026.** São 236 linhas:
- 230 usam o ITR do 1º trimestre de 2026;
- 6 ainda usam uma demonstração de 2025: companhias que não haviam entregue o ITR até a data, ou com ano fiscal fora de dezembro.

Entre as 172 linhas com retorno observado, 170 usam o ITR 2026.

**Marca de horizonte.** `beyond_panel_reference_horizon` deixa de valer em todas as datas.

## 2. Série de retorno total da B3 para papéis sem série no Yahoo

São 173 candidatos (132 papéis de 93 companhias), quase todos de empresas que saíram da bolsa ou mudaram de código. Antes ficavam sem retorno (`no_yahoo_series`); agora usam a série `<ticker>.B3`. A regra e a validação estão em [../../research/serie_b3_20261002](../../research/serie_b3_20261002/LEIA_ME.md).

- **Candidatos:** [candidatos/preparar_candidatos_v8.py](candidatos/preparar_candidatos_v8.py) troca só o símbolo desses candidatos e grava `price_source`. O `instrument_id` e as datas de validade não mudam.
- **Calendário:** continua sendo o do Yahoo. A série B3 é encaixada nele com volume zero nos dias sem negócio, como o Yahoo faz. Pregões da B3 em dias ausentes do calendário são descartados; os eventos desses dias já estão no ajuste dos pregões seguintes.
- **Liquidez e retorno:** são medidos como nos demais papéis. Quando a janela atravessa uma quebra da série (evento sem valor ou fator conhecido), o retorno fica indisponível (`adjustment_break_in_window`).
- **Fonte por linha:** `entry_price_source_3m` vale `yahoo_chart_adjusted_close` ou `b3_cotahist_total_return`.

**Uso efetivo.** Dos 132 papéis com série da B3, 65 chegam a ser escolhidos em alguma data, e 64 (de 55 companhias) têm algum retorno observado.

## 3. CDI

O insumo `risk_free` é o CDI diário do Banco Central ([../../research/cdi_bcb_20261002](../../research/cdi_bcb_20261002/LEIA_ME.md)). Ele gera duas colunas:
- `risk_free_return_3m`: CDI acumulado da entrada até a véspera da saída;
- `excess_rf_return_3m`: retorno menos CDI.

## Resultado

São 61 datas, de 30/06/2011 a 30/06/2026, com 13.950 linhas companhia-data ([resultado/manifest.json](resultado/manifest.json)).

| | v7 | v8 |
|---|---:|---:|
| Retornos observados | 7.616 | **8.932** |
| … pelo Yahoo | 7.616 | 7.616 (idênticos, mesmo papel) |
| … pela série B3 | — | **1.316** |
| `no_yahoo_series` | 2.296 | 1 |
| Janelas com quebra de ajuste | — | 61 |
| Extremo sem preço (saída da bolsa na janela) | 1 | 50 |

- **Retornos do Yahoo inalterados.** Os 7.616 da v7 continuam idênticos, com o mesmo papel em todas as linhas. A recuperação só acrescenta linhas que estavam sem instrumento.
- **Linhas B3 por ano:** caem com o tempo, porque são sobretudo empresas que saíram da bolsa: 88 em 2011, 115 em 2012, 119 em 2013, 96 em 2020, 45 em 2024, 23 em 2025 e 1 em 2026.
- **Extremos sem preço:** nas 50 linhas, a série do papel termina antes da data de saída, porque a companhia deixou de negociar durante a janela (saída da bolsa ou incorporação). São 49 séries da B3 e 1 do Yahoo, a mesma da v7. O retorno de deslistagem não é imputado.
- **Linha restante em `no_yahoo_series`:** é a RSUL4 em 31/03/2017. Nessa data começa o segundo intervalo de validade do papel na planilha de referência, então não há janela de liquidez calculável. O nome do motivo vem da v6 e quer dizer "nenhum candidato com liquidez calculável".

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
& $py data/research/eventos_b3_20261002/coletar_eventos.py
& $py data/research/serie_b3_20261002/construir.py
& $py data/audits/formacao_v8_20261002/candidatos/preparar_candidatos_v8.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v8_20261002/formacao.json
```
