# Parte P4c: a regra "referência do mês anterior" nas linhas b2 da trava

Data: 10/12/2026. É só proposta e validação: não gravei nada em `data/live` nem no repositório público, e não baixei nada.

## A regra

É a que o pesquisador escolheu no cartão "Referência do mês anterior", em 10/12/2026 às 22:54 UTC.

O critério b2 da prova passa a aceitar a referência cuja última negociação é do mês anterior ao da linha, com uma condição: não pode haver evento entre a data dessa negociação e o fim do mês da linha. Conta como evento:

- marcador EG, EB, EX ou EC no ESPECI (o EX só com salto de mais de 20%, como no master);
- grupamento, desdobramento, bonificação ou conversão no 17.3 do FRE;
- evento da B3.

Os outros critérios são os da conferência N/O:

- **a.** Fator de cotação 1 nas séries de ação e unit do emissor, nos 12 meses até o mês da linha.
- **b1.** A referência é a série da classe mais líquida medida.
- **c.** O tipo do ISIN casa com a classe (`tipo_da_classe` do master).
- **d.** Nenhuma unit negocia na janela.
- **e.** A quantidade confere com o documento.
- **f.** Nenhum marcador aparece entre a entrega do FRE e o fim do mês.
- **h.** O direito das classes é sem múltiplo: pelo FRE ou, na 013854, pelo estatuto de 2009 lido na O4.

Medi de novo a, c, d e f nos zips da COTAHIST. Os sha256 estão em `validacao_p4c.json`. Os demais critérios e os eventos do FRE e da B3 vêm da parte P4, com o sha256 de cada zip do FRE conferido de novo.

## Resultado (`quadro_p4c.csv`)

**Saem 8 das 17 linhas b2** (`proposta_liquidez_conferida_p4c.json`, no formato de `liquidez_conferida.json`):

| linha | troca | referência (último negócio) | valor hoje → com a troca |
|---|---:|---|---|
| 000094 2017-05 | +21,1% | PN 15,90 em 20/04 | 229,0 mi → 277,5 mi |
| 003182 2014-02 | −53,2% | PN 5,01 em 03/01 | 12,40 mi → 5,81 mi |
| 003182 2014-04 | −53,3% | PN 5,00 em 31/03 | 12,40 mi → 5,80 mi |
| 007544 2026-07 | −60,4% | PN 1,65 em 02/06 | 17,73 mi → 7,03 mi |
| 012262 2010-11 | +24,6% | PN 1,85 em 06/10 | 807,4 mi → 1.006,0 mi |
| 013854 2022-11 | −56,9% | PNA 10,21 em 10/10 | 21,78 mi → 9,38 mi |
| 013854 2023-04 | −62,8% | PNA 6,82 em 31/03 | 16,82 mi → 6,27 mi |
| 014362 2012-11 | +20,1% | PNA 30,21 em 19/10 | 1.877 mi → 2.254 mi |

Na 013854 o campo `sha256` é o do PDF do estatuto (IPE 342447, `3f8aa360…`), que prova o direito, como na O4. Nas outras linhas é o do zip do FRE.

**Ficam 9:**

| linha | por quê |
|---|---|
| 008605 2016-05 | O 17.3 do FRE 62235 v4 traz um grupamento de 30 para 1 aprovado em 27/04/2016, no mesmo dia do último negócio da PN. Sem pregão, o ESPECI não marca o evento, mas o FRE marca. |
| 014605 2017-06 e 2017-07 | O FRE 74949 v13 desmente a quantidade. As duas linhas entram no erro provado da P4b (PR 42), que as decide; a liquidez não se aplica a elas. |
| 007544 2026-08, 008605 2016-06, 013854 2023-05, 013854 2023-08, 014451 2016-05, 020648 2012-08 | A referência é de 2 meses antes, e a regra só aceita o mês anterior. |

Com o erro provado da P4b, as duas da 014605 também saem da trava. Das 17, saem 10 e ficam 7.

**Diferença do cartão.** O cartão dizia "libera 9, ficam 8". Por esta regra são 8 entradas de liberação. A nona e a décima linha a sair são as duas da 014605, que saem pelo erro provado, não pela liquidez.

## Validação com o master b0479c48 (`validacao_p4c.json`)

`ler_conferidas` lê a proposta sozinha (8 entradas) e junto das 150 do master (158), sem linha repetida.

Medi a trava com `decisoes` sobre as classes medidas na P4:

| | v15.3 | FF3 2.24 bruta |
|---|---|---|
| hoje (150 conferidas) | 71 (alta 44, queda 27) | 73 (alta 44, queda 29) |
| com a P4c | 63 (alta 41, queda 22) | 65 (alta 41, queda 24) |
| com a P4c e a P4b | 61 (alta 39, queda 22) | 63 (alta 39, queda 24) |

- Saem exatamente as 8 linhas propostas.
- Nenhuma linha entra na trava.
- Fora das 8, nenhuma correção muda.

Rodou por `python -m marketdata conferir --esperar --teto 4`, com pico de 0,14 GB.

## Arquivos

- `proposta_liquidez_conferida_p4c.json`: as 8 entradas, com `documento`, `sha256`, `motivo`, os zips da COTAHIST com sha256 e o link do FRE.
- `quadro_p4c.csv`: as 17 linhas b2, com cada critério, a referência, os marcadores, o evento do FRE e o motivo de cada uma que fica.
- `validacao_p4c.json`: a leitura e a trava nos três estados, nas duas tabelas.
- Script: `../scripts/p4c_1_proposta.py.txt`.
