# Janelas com direito de subscrição ou ação de outra companhia (24/12/2026)

Quem tem a ação na véspera do dia ex recebe o direito de comprar ações novas a preço fixo e pode vender esse direito na bolsa. O retorno certo da janela soma o que o direito valia. A série da B3 para no dia ex, porque o preço cai sem que haja provento em dinheiro, e por isso a janela não passa à B3 pela regra da série completa.

`direitos_subscricao.csv` traz as doze janelas de direito que faltavam na tabela herdada da v11 (`versionado/insumos/base/reconstrucoes_subscricoes_e10.csv`): sete a corrigir e cinco a suspender. Traz também três em que o acionista recebeu ações de outra companhia, todas a corrigir (seção própria, abaixo). `marketdata.services.return_rules.rights_corrections` a lê, pelo campo opcional `direitos` de `retornos_novos` na configuração da cadeia da base. A v17 não muda.

## Colunas

- `simbolo_b3`: a série da B3 da ação.
- `tipo`: `direito` (de subscrição) ou `acao` (o acionista recebeu ações de outra companhia, por cisão ou redução de capital).
- `decisao`: `corrigir` ou `suspender`.
- `dia_ex`: o dia em que a série da B3 traz a marca do direito (na IFCM3 09/2024 a B3 não marcou, e vale o primeiro pregão do direito).
- `novas_por_acao`: ações novas por ação, lida no aviso.
- `direito`, `preco_do_direito` e `preco_em`: o código do direito, o último fechamento dele até a saída da janela e o dia desse fechamento.
- `documento` e `sha256`: o aviso aos acionistas, pelo protocolo do IPE. Na IFCM3 09/2024 é o ITR que dá o número de ações.
- `motivo`: obrigatório na suspensão; nas outras, uma nota.

## A regra (a do E10)

- **Corrigir.** Vale o retorno da ação na B3, com os proventos, mais a relação vezes o último preço do direito.
- **Suspender.** A janela fica sem retorno, com a causa, quando o direito fechou no preço mínimo e um tique dele vale mais de 1 ponto (seção própria, abaixo), ou quando não tem preço e o Yahoo aplicou um fator teórico.

A etapa para, em vez de escolher sozinha, se:

- a janela não existe na formação, ou o símbolo é outro;
- falta o documento, o preço ou o volume na B3 numa das pontas;
- a série tem outra quebra na janela, ou não traz a marca do direito no dia ex;
- a linha a corrigir deixou de cumprir a regra: diferença de até 1 ponto para o Yahoo, ou direito no preço mínimo (R$ 0,01) com um tique acima de 1 ponto;
- a mesma janela está no [registro da saída da bolsa](../deslistagem/LEIA_ME.md), ou já tem correção com outro valor.

Uma janela pode ter mais de um direito, com uma linha para cada: a etapa soma todos. As linhas têm de ter o mesmo tipo, decisão, dia ex e símbolo. Se um deles não tem preço, a janela toda é `suspender`, nunca uma soma pela metade.

**Preço por lote.** `preco_do_direito` é o fechamento como a B3 publica. A coluna opcional `fator_cotacao` diz a quantos direitos ele se refere (vazia, 1). Os direitos da Raízen são cotados por 100: R$ 0,29 valem R$ 0,0029 por direito, e o preço mínimo de R$ 0,01 vale R$ 0,0001. `return_rules.rights_quotes` confere com a COTAHIST o preço, o fator e se aquele é mesmo o último fechamento até a saída da janela: rode a cada linha nova, porque sem o Yahoo nenhuma outra conta acusa um preço errado.

Na Raízen (RAIZ4, 09/2026), quem tinha a ação em 06/11/2026 recebeu três direitos, um de cada: o ofício da B3 credita os três sobre a mesma posição. Os três fecharam pela última vez em 03/12/2026, a R$ 0,01 por 100. O aviso da companhia de 06/11/2026 (IPE 1585731) traz os mesmos percentuais, datas e preços. Juntos valem R$ 0,00096 por ação, 0,30 ponto sobre a entrada de R$ 0,32. O tique que a etapa compara com o limite é medido sobre a véspera do dia ex (R$ 0,28) e vale 0,34 ponto. No dia ex os três ainda valiam R$ 0,0197 por ação, 6,15 pontos: a regra do E10 usa o último fechamento até a saída, igual para todas as companhias, e não o do dia ex.

**Dia ex sem a letra da B3.** Quando a B3 só muda o número de distribuição naquele dia, como na RAIZ55 em 09/11/2026, a linha com documento basta, desde que nenhum provento ou desdobramento do mesmo dia explique a mudança. Fora disso, a etapa para.

Dois casos de dezembro de 2026, iguais para todas as companhias:

- **O Yahoo não tem retorno, porque deixou de ter o papel** (a RAIZ4, que virou RAIZ55 em 03/11/2026). Não há diferença a medir, e a exigência de 1 ponto não vale. Todas as outras valem: documento, volume na B3 nas duas pontas, nenhuma outra quebra e o limite do preço mínimo.
- **A janela ainda não fechou no último pregão.** A linha espera, vai à lista `janelas_abertas` do recibo e não para a etapa. Vale também para o registro da saída da bolsa.

## Direito que não dá para medir

Um direito que fecha a R$ 0,01 pode valer quase nada ou quase R$ 0,02: a bolsa não mostra preço menor. Quando cada ação recebe muitos direitos, ou a ação vale centavos, esse erro passa de 1 ponto do retorno, e a janela fica sem retorno. É o que a v17 fez nas 35 janelas assim da tabela do E10, também nas 22 em que o Yahoo não ajustou: a coluna `decisao` de lá ainda diz `manter`, mas a verificação seguinte as suspendeu (`correcoes_retorno_v17.parquet`). Nesta tabela são quatro: a PDGR3 03/2015 e as três abaixo, que a v17 deixou com o retorno do Yahoo.

| Janela | Ex | Direitos por ação | Ação na véspera | Um tique vale | v17 |
|---|---|---|---|---|---|
| PDGR3 06/2022 | 18/08/2022 | 4,7909 | R$ 1,06 | 4,52 pontos | −22,22% |
| PDGR3 09/2023 | 10/10/2023 | 23,2333 | R$ 3,94 | 5,90 pontos | −89,38% |
| IFCM3 09/2024 | 13/11/2024 | 0,2516 | R$ 0,12 | 2,10 pontos | −64,71% |

A relação da IFCM3 é calculada: 160.394.980 ações emitidas (IPE 1300404, lido em parte) sobre as 637.483.368 do ITR. A decisão não depende do valor exato: seria a mesma com qualquer relação acima de 0,12.

A B3 não marcou o dia ex da IFCM3, e a série dela é completa. Por isso o momento e os betas também não tiram da série os meses dessa janela (`market_signals.b3_contradicted`), e a conferência dos sinais a aceita, porque ela está nesta tabela com o documento (`cadeia_base.sinais.suspended`).

## Ações de outra companhia (`tipo` = `acao`)

Numa cisão ou numa redução de capital paga em ações, o preço cai no dia ex porque o acionista passa a ter duas ações. O retorno certo soma a ação recebida, como a v17 já faz em outras janelas (regra E02): relação vezes o fechamento dela no dia da saída. Nesse tipo:

- `novas_por_acao` são as ações recebidas por ação, `direito` é o código da ação recebida e `preco_do_direito`, o fechamento dela na saída;
- a etapa para se esse preço não for o da própria série da B3 da ação recebida, com negócio, no dia da saída;
- a quebra no dia ex pode ser a de cisão ou a de evento registrado sem razão;
- o limite do preço mínimo não se aplica; o de 1 ponto, sim.

| Janela | Recebeu, por ação | Ex | v17 | Com a ação |
|---|---|---|---|---|
| ENEV3 03/2012 (então MPXE3) | 1 CCXC3 | 25/05/2012 | −16,16% | −24,05% |
| CSAN3 09/2014 | 1 RLOG3 | 06/10/2014 | −15,98% | −17,52% |
| BRAP3 09/2021 | 0,332373453 VALE3 | 17/12/2021 | 11,42% | 9,65% |

A ENEV3 ficou também com um direito de subscrição no mesmo dia (MPXE1), que fechou a R$ 0,01: vale 0,003 ponto e não entra na conta. A tabela do E10 mantinha a janela com alerta, porque a proporção da cisão não tinha sido lida. A MRVE3 09/2018 (Log) difere 0,79 ponto e fica como está.

## Prova

`python versionado/audits/avisos_ipe_20261224/conferir_regra.py <pasta das séries canônicas>` compara a regra com a [medição independente](../../audits/avisos_ipe_20261224/LEIA_ME.md): nas janelas da v17, os dez retornos são iguais até a quarta casa.
