# A mesma linha somada mais de uma vez (24/12/2026)

Defeito achado na prova das chaves do balanço ([leitura](../chaves_balanco_nuvem_20261224/LEIA_ME.md)). Já está na v17, que não muda; a correção entra na rodada nova.

## O mecanismo

A CVM dá código fixo às contas principais, mas não ao detalhe. O arrendamento fora da dívida pode estar em 2.01.05.02.05 num ITR e em 2.01.05.02.08 no seguinte. O motor acha essas contas pelo nome e soma os códigos que o têm (`sum_disjoint`). Para uma data passada ele lê também os documentos posteriores, que a trazem como comparativo. Quando a companhia mudou a linha de código, os dois códigos têm o nome e a mesma linha entra duas ou três vezes.

São três contas: `lease_outside` (arrendamento fora da dívida), `dda_dfc_candidate` (D&A da DFC) e `capex_extended_items` (capex ampliado).

**Exemplo, 004820 em 12/2021:** o capital investido do ano anterior é R$ 30.600.204 mil na v17 e R$ 27.392.318 mil com a linha contada uma vez. A diferença, R$ 3.207.886 mil, é exatamente um arrendamento.

## A correção

Chave `latest_document_lines` do dicionário. O código antigo sai só quando o documento mais recente conhecido na data:

1. já traz a linha em outro código, com o mesmo nome ou o mesmo valor, no mesmo grupo de contas (2.01 ou 2.02) e na mesma janela; ou
2. traz uma linha com valor que não tem par no documento antigo: é a linha antiga reapresentada.

Nos demais casos o código antigo fica. A primeira versão, que tirava todo código fora do documento mais recente, apagava valor certo: a exaustão da 005770, que o documento novo deixou de abrir, e o arrendamento da 025070, que mudou de nome. Cada caso virou teste.

Dois cuidados: na visão da época, a observação do próprio período lê só o documento dela, como já era. E se o arrendamento de fora sumiu porque passou para dentro da dívida, ele vira zero só quando o documento mais recente mostra arrendamento na dívida e nenhum fora dela.

Quando um código antigo sai, a célula leva em `calculation_json` a versão da chave e os códigos que saíram.

## O que muda

Estado A (sem chaves) contra L (só esta), célula a célula, nas 161 companhias em que a repetição do arrendamento foi achada ou que estão na prova das chaves. Todas as companhias em que o arrendamento se repete estão entre elas; a repetição da D&A fora das 161 não foi medida.

**Visão da época:** 183 células de 60 companhias, em 93 datas. Só duas variáveis, sempre para menos, nenhuma fica vazia.

| Variável | Células | Companhias | Mudança mediana | Acima de 10% |
| --- | --- | --- | --- | --- |
| Capital investido do ano anterior | 93 | 60 | 1,9% | 17 |
| Capital investido médio | 90 | 57 | 0,8% | 10 |

As maiores, em R$ mil: 024112 em 12/2021, de 15.188.573 para 2.667.761; 019569 em 12/2021, de 16.982.645 para 3.131.269; 013986 em 12/2021, de 88.977.483 para 78.593.963.

**Visão reapresentada:** 2.812 células de 98 companhias, em 466 datas.

| Variável | Células | Companhias | O que muda |
| --- | --- | --- | --- |
| Arrendamento fora da dívida | 94 | 61 | cai pela metade na mediana |
| Dívida líquida com arrendamento | 93 | 60 | 3,4% na mediana, 24 acima de 10% |
| D&A da DFC, 12 meses | 110 | 46 | 83 caem mais de 10%; 21 vazias ganham valor |
| D&A da DFC, trimestre | 226 | 59 | cai pela metade na mediana |
| EBITDA de 12 meses | 40 | 26 | 33 vazias ganham valor |
| EBITDA estimado de 12 meses | 107 | 33 | 98 vazias ganham valor, 1 fica vazia |

**Prova por outra fonte.** A DVA publica a D&A por conta própria, com código fixo, e não sofre do defeito. Das 82 células de D&A da DFC em 12 meses que tinham e continuam com valor e têm DVA, 2 concordavam com ela a 5% antes da correção e 72 concordam depois; 81 ficam mais perto. A que se afasta (019313 em 09/2011) está certa: o documento de 2012 traz a depreciação e a amortização numa linha só, e a v17 somava de novo a amortização do documento de 2011. É essa concordância que devolve o EBITDA às células que estavam vazias por divergência entre DVA e DFC.

**Células que ficam vazias: 54**, todas de D&A e EBITDA da visão reapresentada, com causa. Em 45, a soma dobrada deixava a D&A da DFC do trimestre negativa, portanto vazia, e a estimativa usava só a DVA; corrigida, a DFC tem valor, difere da DVA, e vale a regra de sempre para duas fontes que divergem. Nas outras 9, o trimestre sai negativo porque só o acumulado seguinte foi reapresentado, como na 018465 em 12/2020: o ano reapresentado tem R$ 838.201 mil, menos que os R$ 940.510 mil dos nove meses.

`roic` e `roic_proxy` vêm da etapa antiga, com dicionário próprio, e não mudam. A base didática e as regressões não leem nenhuma destas contas.

`celulas.csv` tem cada célula que muda, com o antes, o depois e a causa.
