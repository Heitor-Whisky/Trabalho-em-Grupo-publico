# Formação v17 (30/10/2026)

A formação da v16.2 refeita sobre o painel contábil v17 (`data/exports/v17_20261030`), com a capitalização v17, 5 sucessões novas e 7 janelas novas de retorno.

| Passo | Script | Resultado |
|---|---|---|
| Listas | [gerar_listas_formacao_v17.py](gerar_listas_formacao_v17.py) | `correcoes_retorno_v17.parquet` (337), `sucessoes_liquidez_v17.csv` (16) |
| Configuração | [preparar_formacao_v17.py](preparar_formacao_v17.py) | `formacao_v17.json`: chaves novas, 9 pares de sucessão |
| Formação | `python -m marketdata formation data/audits/formacao_v17_20261030/formacao_v17.json` | `resultado/`: 61 datas, 18.629 linhas de 429 companhias |
| Variantes | [gerar_variantes_v17.py](gerar_variantes_v17.py) | `variantes/limiar_3pp`, `limiar_10pp` e `so_chaves` (insumos da v16.2 com só as chaves novas, para medir a causa `regra`) |
| Exceções | [gerar_excecoes_formacao_v17.py](gerar_excecoes_formacao_v17.py) | `excecoes_formacao_v17.csv`: 354 células acima do limite, lidas, com motivo |
| Trava | [trava_formacao_v17.py](trava_formacao_v17.py) | `trava_formacao_v17.json` e `linhas_alteradas_formacao_v17.csv` |
| Medição | [medir_opcoes_formacao_v17.py](medir_opcoes_formacao_v17.py) | `medicao_opcoes_formacao_v17.json` |

Janelas no painel da formação: 12.400 observadas (12.395 na variante `so_chaves`) e 100 suspensas por revisão (95 antes).

## Trava contra a formação v16.2

É a trava-mestra (`marketdata/validation/delivery_lock.py`), com a causa lida por célula, fora das duas entregas. Passou nas 7 tabelas, sem célula sem causa. Calendário igual; candidatos de liquidez iguais fora dos sucessores.

| Causa no painel da formação | Células |
|---|---|
| `contabil` | 84.689, a maior parte colunas de política e rótulos de operando |
| `regra` | 2.573: o preenchimento do Ibovespa em 2012-01-02 (`benchmark_asof_days`) e o fator de janela única |
| `sucessao` | 1.331 |
| `retorno_sinais` | 965 |
| `retorno_janela` | 122 |
| `capitalizacao` | 77 |

**As 354 exceções** são células acima do limite de magnitude, cada uma com motivo: 184 de sucessão (o beta passa a usar os meses da antecessora), 106 de sinais vizinhos a janelas corrigidas, 40 contábeis (IGB e Springer) e 24 das janelas de CTSA3 e OIBR3. A variação relativa de valores perto de zero explica boa parte delas. Nenhum limite foi afrouxado.

**Defeitos do script, corrigidos antes de ler o resultado.** `day()` cortava `company_id` em 10 caracteres, o que anulava a causa `regra` e as listas de demonstração. As colunas de mercado que o painel também carrega (`MARKET_IN_PANEL`) ficavam fora de `sucessao` e `retorno_janela`.

## Limitações

- **IGB, referências 2011-03, 2011-06 e 2011-09.** A escala foi corrigida nos ITR 9734 e 10485, mas a DFP 2010 (documento 6725) continua em unidades, e o TTM dessas três datas mistura as escalas (a receita TTM de 2011-03 fica em −191.732). Antes a série estava errada e coerente. As células ficam assim no painel v17, porque refazer a rodada não se justifica. A IGB não tem linha na base antes de 2013-06-30, e isso foi conferido na base v17.
- **TIET 2017.** Os betas de 2017-06-30 a 2017-12-31 continuam nulos. `signal_previous_selection_gaps` os recupera, mas muda 225 betas existentes em 20 companhias. Fica desligada.
- **`sibling_windows`.** Muda 110 betas em 10 companhias sem resolver caso aberto. Fica desligada.
- **Rótulos `concordante`.** Os 119 rótulos herdados não foram refeitos (`curadoria/retornos/rotulos_reaplicar.csv`). Nenhum valor depende deles.
