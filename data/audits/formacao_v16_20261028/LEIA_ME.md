# Formação v16: insumos da Rumo Logística (Fase 4, 28/10/2026)

O script [preparar_insumos_formacao_v16.py](preparar_insumos_formacao_v16.py) acrescenta o papel RUMO3 da Rumo Logística (BR_CVM_023450)
aos insumos da formação. A configuração e a rodada da formação v16 ficam para a Fase 5.

| Saída | Conteúdo |
|---|---|
| `candidatos_v16.csv` | os 741 candidatos da v14 mais a RUMO3 (BRRUMOACNOR3, de 01/04/2015 a 10/03/2017, `RUMO3.B3`, `b3_cotahist_total_return`, `instrument_id` pela regra v6) |
| `series_b3_formacao_v16.parquet` | os preços suplementares da v15 mais a RUMO3.B3, com 481 pregões, os segmentos 2, 3 e 4 e as quebras de 03/08/2015 (G) e 28/12/2015 (S) |
| `volumes_liquidez_v16.parquet` | os volumes da v14 mais a RUMO3.B3, no lote padrão (BDI 02) |
| `insumos_formacao_v16.json` | recibo com as conferências e os sha256 |

Os dois parquet ficam só na máquina, como os da v15. O script os refaz.

## De onde vem a série

O trecho RUMO3 está dentro da série RAIL3.B3 da B3, que é encadeada ALLL3 → RUMO3 → RAIL3 e atribuída à Rumo S.A. Os candidatos da Rumo
S.A. usam só a ALLL3 (até 31/03/2015) e a RAIL3 (a partir de 13/03/2017). Por isso o trecho RUMO3 hoje não pertence a nenhuma companhia.

O precedente é a ALLL3: as linhas ALLL3.B3 dos preços suplementares e dos volumes são as do trecho ALLL3 da RAIL3.B3, só com o símbolo
trocado. A função `stretch` reproduz a ALLL3.B3 nos dois arquivos, em todas as colunas, inclusive o segmento de ajuste e a origem do
preço. Só depois ela é aplicada à RUMO3. A série não é reajustada.

## Conversão RUMO3 → RAIL3 (documentada em 28/10/2026)

Os documentos da CVM baixados para esta entrega estão em [sucessao_rumo3_rail3.json](sucessao_rumo3_rail3.json), com os sha256.

**O que eles provam:**

- **Relação de troca:** 1 ação da Rumo S.A. para cada ação da Rumo Logística.
- **Eficácia da incorporação:** 31/12/2016.
- **Negociação depois da incorporação:** as ações da Rumo Logística continuaram a ser negociadas como RUMO3 até 10/03/2017. A RAIL3
  começou em 13/03/2017.

A janela da RUMO3 fica com a Rumo Logística até 10/03/2017.

**Como a emenda entra.** O beta da RAIL3 passa a usar os meses da RUMO3 pela correção 5 da Fase 1 (antecessora de outra companhia),
como um par Rumo S.A. ← Rumo Logística. Não entra pela sucessão de liquidez, porque ela exige um antecessor da mesma companhia.

## Alertas de comparabilidade (para a base da Fase 5)

A Rumo Logística é a adquirente direta das ações da ALL. É o mesmo evento (EVT023) que a curadoria registrou para a controladora Cosan
Logística (BR_CVM_023485), com o mesmo calendário trimestral.

**Espelho.** A função `mirror_alerts` copia literalmente as 7 linhas da Cosan Logística: as formações de 30/09/2015 a 31/03/2017, com
crescimento em todas e nível nas quatro primeiras. A cópia vale só nas formações em que a Rumo Logística tiver linha. Um alerta sem
linha no painel é erro na base, e por isso ele só pode ser gerado sobre a formação v16.

**Regra de conferência.** A regra do verificador original (E13) não está escrita. A função `event_breaks` é uma regra escrita que
reproduz, em `tests/test_rumo_v16.py`, as 7 linhas e também a ausência de alerta nas outras 20 formações da Cosan Logística:

- **nível:** quando o balanço de 12 meses antes da referência R é anterior ao evento E, ou seja, R − 12 meses < E ≤ R;
- **crescimento:** quando a janela TTM comparativa do ano anterior começa antes do evento, ou seja, (R − 24 meses) + 1 dia < E ≤ R.

Na Fase 5, o espelho e a regra têm de coincidir nas linhas da Rumo Logística.
