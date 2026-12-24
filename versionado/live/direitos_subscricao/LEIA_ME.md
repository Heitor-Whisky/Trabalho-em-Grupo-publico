# Janelas com direito de subscrição (24/12/2026)

Quem tem a ação na véspera do dia ex recebe o direito de comprar ações novas a preço fixo e pode vender esse direito na bolsa. O retorno certo da janela soma o que o direito valia. A série da B3 para no dia ex, porque o preço cai sem que haja provento em dinheiro, e por isso a janela não passa à B3 pela regra da série completa.

`direitos_subscricao.csv` traz as nove janelas que faltavam na tabela herdada da v11 (`versionado/insumos/base/reconstrucoes_subscricoes_e10.csv`): sete a corrigir e duas a suspender. `marketdata.services.return_rules.rights_corrections` a lê, pelo campo opcional `direitos` de `retornos_novos` na configuração da cadeia da base. A v17 não muda.

## Colunas

- `simbolo_b3`: a série da B3 da ação.
- `tipo`: `direito` (de subscrição) ou `acao` (o acionista recebeu ações de outra companhia, por cisão ou redução de capital).
- `decisao`: `corrigir` ou `suspender`.
- `dia_ex`: o dia em que a série da B3 traz a marca do direito.
- `novas_por_acao`: ações novas por ação, lida no aviso.
- `direito`, `preco_do_direito` e `preco_em`: o código do direito, o último fechamento dele até a saída da janela e o dia desse fechamento.
- `documento` e `sha256`: o aviso aos acionistas, pelo protocolo do IPE.
- `motivo`: obrigatório na suspensão; nas outras, uma nota.

## A regra (a do E10)

- **Corrigir.** Vale o retorno da ação na B3, com os proventos, mais a relação vezes o último preço do direito.
- **Suspender.** A janela fica sem retorno, com a causa, quando o Yahoo aplicou um fator teórico e o direito não tem preço que o confirme.

A etapa para, em vez de escolher sozinha, se:

- a janela não existe na formação, ou o símbolo é outro;
- falta o documento, o preço ou o volume na B3 numa das pontas;
- a série tem outra quebra na janela, ou não traz a marca do direito no dia ex;
- a linha a corrigir deixou de cumprir a regra: diferença de até 1 ponto para o Yahoo, ou direito no preço mínimo (R$ 0,01) com um tique acima de 1 ponto;
- a mesma janela está no [registro da saída da bolsa](../deslistagem/LEIA_ME.md), ou já tem correção com outro valor.

Uma janela com dois direitos também para: hoje nenhuma das que mudam tem dois.

## Ações de outra companhia (`tipo` = `acao`)

Numa cisão ou numa redução de capital paga em ações, o preço cai no dia ex porque o acionista passa a ter duas ações. O retorno certo soma a ação recebida, como a v17 já faz em outras janelas (regra E02): relação vezes o fechamento dela no dia da saída. Nesse tipo:

- `novas_por_acao` são as ações recebidas por ação, `direito` é o código da ação recebida e `preco_do_direito`, o fechamento dela na saída;
- a etapa para se esse preço não for o da própria série da B3 da ação recebida, com negócio, no dia da saída;
- a quebra no dia ex pode ser a de cisão ou a de evento registrado sem razão;
- o limite do preço mínimo não se aplica; o de 1 ponto, sim.

## Prova

`python versionado/audits/avisos_ipe_20261224/conferir_regra.py <pasta das séries canônicas>` compara a regra com a [medição independente](../../audits/avisos_ipe_20261224/LEIA_ME.md): nas janelas da v17, os sete retornos são iguais até a quarta casa.
