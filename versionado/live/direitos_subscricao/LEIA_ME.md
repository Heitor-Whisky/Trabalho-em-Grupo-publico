# Janelas com direito de subscrição ou ação de outra companhia (24/12/2026)

Quem tem a ação na véspera do dia ex recebe o direito de comprar ações novas a preço fixo e pode vender esse direito na bolsa. O retorno certo da janela soma o que o direito valia. A série da B3 para no dia ex, porque o preço cai sem que haja provento em dinheiro, e por isso a janela não passa à B3 pela regra da série completa.

`direitos_subscricao.csv` traz as nove janelas de direito que faltavam na tabela herdada da v11 (`versionado/insumos/base/reconstrucoes_subscricoes_e10.csv`): sete a corrigir e duas a suspender. Traz também três em que o acionista recebeu ações de outra companhia, todas a corrigir (seção própria, abaixo), e três de direito que só ganham alerta. `marketdata.services.return_rules.rights_corrections` a lê, pelo campo opcional `direitos` de `retornos_novos` na configuração da cadeia da base. A v17 não muda.

## Colunas

- `simbolo_b3`: a série da B3 da ação.
- `tipo`: `direito` (de subscrição) ou `acao` (o acionista recebeu ações de outra companhia, por cisão ou redução de capital).
- `decisao`: `corrigir`, `suspender` ou `alertar`.
- `dia_ex`: o dia em que a série da B3 traz a marca do direito (na IFCM3 09/2024 a B3 não marcou, e vale o primeiro pregão do direito).
- `novas_por_acao`: ações novas por ação, lida no aviso.
- `direito`, `preco_do_direito` e `preco_em`: o código do direito, o último fechamento dele até a saída da janela e o dia desse fechamento.
- `documento` e `sha256`: o aviso aos acionistas, pelo protocolo do IPE. Na IFCM3 09/2024 é o ITR que dá o número de ações.
- `motivo`: obrigatório na suspensão e no alerta; nas outras, uma nota.

## A regra (a do E10)

- **Corrigir.** Vale o retorno da ação na B3, com os proventos, mais a relação vezes o último preço do direito.
- **Suspender.** A janela fica sem retorno, com a causa, quando o Yahoo aplicou um fator teórico e o direito não tem preço que o confirme.
- **Alertar.** O retorno fica como está, e a janela ganha o alerta `subscricao_banda_maior_1pp`, quando o direito fechou no preço mínimo e um tique dele vale mais de 1 ponto. A regra é a mesma com a série da B3 parada ou não no dia ex (seção própria, abaixo).

A etapa para, em vez de escolher sozinha, se:

- a janela não existe na formação, ou o símbolo é outro;
- falta o documento, o preço ou o volume na B3 numa das pontas;
- a série tem outra quebra na janela, ou não traz a marca do direito no dia ex;
- a linha a corrigir deixou de cumprir a regra: diferença de até 1 ponto para o Yahoo, ou direito no preço mínimo (R$ 0,01) com um tique acima de 1 ponto;
- a mesma janela está no [registro da saída da bolsa](../deslistagem/LEIA_ME.md), ou já tem correção com outro valor.

Uma janela com dois direitos também para: hoje nenhuma das que mudam tem dois.

## Direito que não dá para medir (`decisao` = `alertar`)

Um direito que fecha a R$ 0,01 pode valer quase nada ou quase R$ 0,02: a bolsa não mostra preço menor. Quando cada ação recebe muitos direitos, ou a ação vale centavos, esse erro passa de 1 ponto do retorno. A v17 já marca cinco janelas assim. Estas três cumprem a mesma regra e estavam sem o alerta:

| Janela | Ex | Direitos por ação | Ação na véspera | Um tique vale |
|---|---|---|---|---|
| PDGR3 06/2022 | 18/08/2022 | 4,7909 | R$ 1,06 | 4,52 pontos |
| PDGR3 09/2023 | 10/10/2023 | 23,2333 | R$ 3,94 | 5,90 pontos |
| IFCM3 09/2024 | 13/11/2024 | 0,2516 | R$ 0,12 | 2,10 pontos |

`marketdata.services.return_rules.rights_alerts` confere a conta e para se a linha não a cumprir. A linha não tira a janela da regra da série completa. A relação da IFCM3 é calculada: 160.394.980 ações emitidas (IPE 1300404, lido em parte) sobre as 637.483.368 do ITR. O alerta não depende do valor exato: ele valeria com qualquer relação acima de 0,12.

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
