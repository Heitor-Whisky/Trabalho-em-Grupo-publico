# E5an: eventos UNT em `eventos_composicao` da _e5ak e seus pares em PN

## O que medi

Medi só leitura, pelo `conferir` (`scripts/e5an_unt.py`; log em `logs/log_e5an_unt_2.txt`, saída em `saidas/e5an_eventos_unt.csv`).

- **Fonte:** `dados/eventos_composicao.parquet` da _e5ak, com 622 eventos: ON 433, PN 140, PNA 26, PNB 16, PNC 1 e UNT 6.
- **Par:** um evento numa classe que começa por "PN", da mesma companhia, com data ex a até 10 dias e razão a até 1%.
- **Vizinhos:** em `acoes_docs_emitidas`, sem descartar, com emitidas > 0, pego o último documento PN antes da data ex e o primeiro na data ex ou depois.
  - Veredito: "muda pela razão" (a razão observada fica a até 1% da do evento), "não muda" ou "outra variação".
- **Contexto:** a segunda rodada (`ROT=2`) imprime, para cada evento UNT, os eventos de outras classes a até 30 dias e os documentos ON e PN a até 550 dias.

## Resultado: 6 eventos UNT, 5 com par e 1 sem par

| Companhia | Data ex | Razão | Rótulo | Fonte | Par | PN nos vizinhos |
|---|---|---|---|---|---|---|
| 012653 | 2024-05-07 | 1,1 | BONIFICACAO | CURADO | PN 2024-05-07 | muda pela razão |
| 021490 | 2016-04-22 | 1,065 | BONIFICACAO | CURADO | PN 2016-04-29 | muda pela razão |
| 021490 | 2023-04-18 | 1,04 | BONIFICACAO | CURADO | PN 2023-04-18 | muda pela razão |
| 021490 | 2024-04-22 | 1,04 | BONIFICACAO | CURADO | PN 2024-04-22 | muda pela razão |
| 021636 | 2018-11-22 | 0,1 | GRUPAMENTO | CURADO | PN 2018-11-22 | não muda |
| **080152** | **2020-03-18** | **1/30** | **GRUPAMENTO** | **CURADO** | **nenhum** | outra variação (0,0309) |

### O evento sem par: 080152, grupamento de 1/30 em 18/03/2020

- **Eventos:** não há evento de nenhuma outra classe da companhia a até 30 dias. O evento UNT é o único registro do grupamento.
- **Mapeamento:** o e02 leva UNT para PN, então este evento é o que atua sobre a PN. Por isso não há duplicação a descartar.
- **Documentos FRE:** registram só PN, e ON = 0.
  - PN vai de 91.010.620 (FRE 90506, 20/01/2020) para 2.814.667 (FRE 92013, 30/03/2020).
  - A razão observada é 0,0309. Por 1/30 dariam 3.033.687,3, e o observado fica 219.020 abaixo. Não há documento no pacote que explique a diferença.
- **Documentos ITR:**
  - 31/03 e 30/06/2020: ON 2.814.666 e PN 0. O total bate com o FRE, mas na espécie trocada.
  - De 30/09/2020 em diante: ON 938.223 e PN 1.876.444, que somam 2.814.667. São 938.223 Units de 1 ON + 2 PN.
- **Leitura:** fica para conferência. Não programei regra nem mudei nada.

### O par com "não muda": 021636, grupamento de 1/10 em 22/11/2018

- **Os três eventos são do mesmo dia:** ON 0,0999991 (FRE), PN 0,1000034 (FRE) e UNT 0,1 (CURADO).
  - Pelo par, o UNT repete o PN.
  - No motor de quantidades, um registro de outra classe no mesmo dia entra pela média e não é descartado. A média com o PN dá a mesma razão a 0,0034%.
- **Por que "não muda":** os FRE vizinhos têm emitidas antigas.
  - Do FRE 77949 (27/09/2018) ao FRE 82431 (26/04/2019), inclusive o FRE 79554 (28/11/2018), posterior à data ex, ficam ON 329.805.243 e PN 87.392.001.
  - A queda aparece só no ITR de 31/03/2020: ON 31.352.518 e PN 10.367.206. Isso dá 0,0951 na ON e 0,1186 na PN, não 1/10 exato.
  - O evento existe nos fluxos do FRE. O que fica antigo é o campo de emitidas desses FRE.
- **Leitura:** fica para conferência, assim como o 080152.

## Sem mudança

Não mexi em nenhum insumo, pacote ou código.
