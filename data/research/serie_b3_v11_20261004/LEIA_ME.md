# Séries de retorno total da B3 das 32 companhias novas da v11 (04/10/2026)

Há uma série diária por ticker candidato das 32 (símbolo `<ticker>.B3`), montada com a COTAHIST e os proventos da B3. Fase 4 do [plano v11](../../../docs/pesquisa/PLANO_V11.md).

## Para que servem

As séries cobrem todos os 34 tickers candidatos, também os que têm Yahoo, como a v9 fez para as 58. Elas servem para conferir cada janela do Yahoo contra a B3.

A fonte de preço da formação continua pela regra da v8: Yahoo quando o símbolo tem barras; senão, `<ticker>.B3`. Só as 15 séries usadas como fonte vão para `series_b3_sem_yahoo_v11.parquet` ([candidatos](../../audits/formacao_v11_20261004/candidatos/LEIA_ME.md)).

## Método

O script [construir.py](construir.py) é uma cópia adaptada do das [277](../serie_b3_20261002/LEIA_ME.md), com as mesmas regras de `marketdata/services/b3_total_return.py` e os mesmos limiares:
- salto: |ln| > 0,4;
- junção de linhagem: |ln| > 0,3;
- identidade do emissor: pelo menos 5 registros e 90% de igualdade.

A política de preços é a **v1** das 277 (BDI 02, 05, 06, 07 e 08), e não a v2 das 58: não há `bdi_alert`.

## Entradas

- **Cotações** (`cotacoes.parquet`, montadas pelo próprio script): COTAHIST à vista local (`cotahist_vista_v11_20261004`) com o filtro da extração v1, uma linha por ticker e pregão.
  - 37 tickers (os 34 candidatos e os antecessores LVTC3, MEGA3 e TRAD3) e 37.971 pregões de 2010 a 01/10/2026, sem pregão duplicado.
  - Só há BDI 02 e BDI 07 (ONCO3 e RAIZ4 em 2026, recuperação extrajudicial, permitido na v1). Nenhum pregão desses tickers ficou fora pela política.
- **Eventos:** os de [eventos_b3_v11_20261004](../eventos_b3_v11_20261004/LEIA_ME.md).
- **Candidatos:** linhagens LVTC3 > WDCN3, MEGA3 > SRNA3 e TRAD3 > ECOM3.

## Resultado ([manifest.json](manifest.json), com sha256 de insumos e saídas)

- **Séries:** 34 símbolos e 37.971 pregões. Nenhum símbolo coincide com as séries das 277 nem com as das 58.
- **Junções de linhagem:** todas abaixo de 0,3, sem quebra.
  - WDCN3, em 01/10/2025: ln 0,019;
  - SRNA3, em 04/12/2023: ln −0,076;
  - ECOM3, em 07/07/2026: ln −0,036.
- **Identidade do emissor:** os 186 registros com pregão correspondente são todos iguais. São 16 os códigos com 5 ou mais registros, todos com 100%.
  - A conferência extra pela data com ([identidade_emissores_data_com.csv](identidade_emissores_data_com.csv)) dá 163 de 163.
  - Nenhum provento da "SMILES" anterior a 23/10/2017 se liga ao SMLS3.B3.
- **Quebras de segmento** ([quebras.csv](quebras.csv)): 28, em 14 símbolos.

  | Motivo | Todas | Nas 15 séries usadas como fonte |
  |---|---:|---:|
  | Subscrição ou cisão | 19 | 8 |
  | Evento em ações sem registro | 6 | 3 |
  | Provento sem registro | 3 | 3 (BISA3) |
  | **Total** | **28** | **14** |

- **Saltos sem evento:** 11 ([saltos_nao_explicados.csv](saltos_nao_explicados.csv)). Seis estão em séries usadas:
  - BMTO3 e BMTO4 em 12/07/2016;
  - PTPA3 em 02/06/2016: papel com só 4 pregões, preço de R$ 100,01 confirmado pela B3;
  - SMLS3 em 15/10/2018 e em 18/03/2020;
  - VIGR3 em 21/03/2016.

  Ficam registrados, como nas 277.

## Conferência preliminar Yahoo × B3 ([validacao_yahoo_trimestral.csv](validacao_yahoo_trimestral.csv))

São 377 janelas trimestrais de 19 papéis, no calendário da formação v9, com as duas pontas negociadas e a B3 sem quebra.
- A diferença fica até 0,1 pp em 367 janelas, até 1 pp em 371 e até 5 pp em 375.
- A correlação é de 0,9997.
- As maiores diferenças são IFCM3 no 3T22 e FIQE3 no 4T25, cerca de 8 pp cada.

## Limitação

As quebras interrompem as janelas que as atravessam. Não há imputação.
