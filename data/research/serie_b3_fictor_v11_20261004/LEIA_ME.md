# Série de retorno total da B3 do ATOM3 (Atom/Fictor, BR_CVM_015423) para a formação v11 (04/10/2026)

É uma série diária do ATOM3 (símbolo `ATOM3.B3`), montada com a COTAHIST e os proventos da B3. A companhia foi recuperada pela [E12](../../audits/revisao_v11_20261004/evidencias/E12_fictor_atom/LEIA_ME.md). Como o Yahoo não tem o ATOM3, esta série é a fonte de preço do [candidato](../../audits/formacao_v11_20261004/candidatos/fictor/LEIA_ME.md).

## Método

O script [construir.py](construir.py) é uma cópia adaptada do das [32](../serie_b3_v11_20261004/LEIA_ME.md). As regras são as mesmas de `marketdata/services/b3_total_return.py`, com os mesmos limiares:
- salto: |ln| > 0,4;
- junção de linhagem: |ln| > 0,3;
- identidade do emissor: pelo menos 5 registros e 90% de igualdade.

A política de preços é a v1 (BDI 02, 05, 06, 07 e 08).

- **Cotações** (`cotacoes.parquet`): ATOM3 da COTAHIST à vista local, 2.279 pregões de 14/10/2015 a 18/12/2024.
  - BDI 08 até 22/03/2017, BDI 02 depois.
  - Sem pregão duplicado e sem linhagem.
- **Eventos:** os de [eventos_b3_fictor_v11_20261004](../eventos_b3_fictor_v11_20261004/LEIA_ME.md).
  - Os códigos auxiliares FICT e FASA entram no mapa código → companhia.
  - Os 9 registros (3 por código) viram 3 dividendos (`source_repeats` = 3).
- **Identidade:**
  - **Por código:** ATOM tem 3 de 3 iguais; FICT e FASA não têm pregão nas datas.
  - **Por companhia:** o fechamento anterior da B3 em cada registro, contra o ATOM3, dá 9 de 9 iguais ([identidade_companhia.csv](identidade_companhia.csv)).

## Resultado ([manifest.json](manifest.json), com sha256 de insumos e saídas)

- **Proventos ligados:** 2021-04-29, 2022-05-02 e 2023-04-25 (os 3 dividendos).
- **Quebras de segmento** ([quebras.csv](quebras.csv)): 4.

  | Data | Motivo | Marca | Período |
  |---|---|---|---|
  | 2016-06-03 | grupamento sem registro (`unrecorded_stock_event`) | EG | antes (BDI 08) |
  | 2016-07-26 | grupamento sem registro (`unrecorded_stock_event`) | EG | antes (BDI 08) |
  | **2022-05-02** | **bonificação sem registro** (`unrecorded_stock_event`) | EDB | **dentro**: janela da formação de 2022-03-31 |
  | 2024-12-11 | cisão (`spinoff_or_subscription`) | EC | janela de 2024-09-30, fora pelo end |

- **Saltos sem evento** ([saltos_nao_explicados.csv](saltos_nao_explicados.csv)): ficam registrados, como nas 32.
  - **2018-09-03:** de 2,43 para 3,87, antes do período.
  - **2021-03-31:** de 3,82 para 8,84, com 4,3 milhões de ações e 10.241 negócios, contra cerca de 100 negócios por dia antes. Sem marca ex nem mudança de distribuição: é movimento de mercado.
  - **2024-10-18:** de 2,48 para 4,05, na AGE da cisão.
- **Mudanças de distribuição:** 7 no total.
  - **Sem evento ligado (4):** as duas quebras de 2016, a cisão de 2024-12-11 e a de 2018-09-10 (marca ATZ, sem E; ln −0,15, sem quebra, antes do período).
  - **Com o dividendo ligado (3):** 2021-04-29, 2022-05-02 (a bonificação do mesmo dia continua sem registro) e 2023-04-25.
- **Conferência Yahoo × B3** ([validacao_yahoo_trimestral.csv](validacao_yahoo_trimestral.csv)): nenhuma janela comparável, só o cabeçalho. O ATOM3.SA não existe e o FICT3.SA começa em 17/07/2026.
- **Diagnóstico, não usado como fonte** ([series_b3_bonificacao_documental.parquet](series_b3_bonificacao_documental.parquet)): a mesma série recalculada com a bonificação documentada.
  - **Fonte:** FRE 2022 v5 da 015423, quadro 796, item 3.3, guardado na E12 com sha256 no manifesto.
  - **Evento, no formato da B3:** BONIFICACAO, fator 13,90451617%, data com 29/04/2022, ISIN BRATOMACNOR1.
  - **Efeito:** sem a quebra de 2022, o dia 02/05/2022 rende +2,48%. O dividendo de R$ 0,06898 fica por ação antiga, como diz o FRE (as bonificadas não recebem o dividendo da AGO).
  - **Uso:** é a base da proposta de correção documental dos candidatos.

## Limitação

As quebras interrompem as janelas que as atravessam. Não há imputação na série.
