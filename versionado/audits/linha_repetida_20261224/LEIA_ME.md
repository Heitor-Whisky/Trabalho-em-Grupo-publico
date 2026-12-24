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

3. tem a mesma soma do documento antigo, no mesmo grupo e na mesma janela: juntou duas linhas numa só, com o nome de uma delas (016292 em 12/2024: 2.006.113 mais 1.518.391 viram 3.524.504); ou
4. mostra o mesmo valor em arrendamento dentro da dívida do mesmo prazo: a parcela já conta lá (025470).

Os itens 3 e 4 vieram da revisão independente. Nos demais casos o código antigo fica. A primeira versão, que tirava todo código fora do documento mais recente, apagava valor certo: a exaustão da 005770, que o documento novo deixou de abrir, e o arrendamento da 025070, que mudou de nome. Cada caso virou teste.

Dois cuidados: na visão da época, a observação do próprio período lê só o documento dela, como já era. E se o arrendamento de fora sumiu porque passou para dentro da dívida, ele vira zero só quando o documento mais recente mostra arrendamento na dívida e nenhum fora dela.

Se o documento novo juntou as linhas só no acumulado do ano, o trimestre tira do acumulado anterior todas as linhas, não só a que manteve o nome. Na 020257 em 12/2023, 17.924 menos 10.473 e 2.321 dá 5.130, o valor da DVA; sem isso saía 7.451.

Quando um código antigo sai, a célula leva em `calculation_json` a versão da chave e os códigos que saíram.

## O que muda

Estado A (sem chaves) contra L (só esta), célula a célula, em 185 companhias: as 114 da prova das chaves, 47 em que o arrendamento se repete e 24 em que o documento novo juntou linhas. Todas as companhias da base com arrendamento repetido estão entre elas. A repetição da D&A é mais larga: a revisão independente a achou em 222 companhias dos arquivos abertos da CVM.

**Visão da época:** 187 células de 61 companhias, em 95 datas. Só duas variáveis, sempre para menos, nenhuma fica vazia.

| Variável | Células | Companhias | Mudança mediana | Acima de 10% |
| --- | --- | --- | --- | --- |
| Capital investido do ano anterior | 95 | 61 | 1,9% | 17 |
| Capital investido médio | 92 | 58 | 0,7% | 10 |

As maiores, em R$ mil: 024112 em 12/2021, de 15.188.573 para 2.667.761; 019569 em 12/2021, de 16.982.645 para 3.131.269; 013986 em 12/2021, de 88.977.483 para 78.593.963.

**Visão reapresentada:** 3.661 células de 123 companhias, em 606 datas.

| Variável | Células | Companhias | O que muda |
| --- | --- | --- | --- |
| Arrendamento fora da dívida | 98 | 63 | cai pela metade na mediana |
| Dívida líquida com arrendamento | 97 | 62 | 3,4% na mediana, 25 acima de 10% |
| D&A da DFC, 12 meses | 155 | 65 | 111 caem mais de 10%; 28 vazias ganham valor |
| D&A da DFC, trimestre | 323 | 84 | 187 caem mais de 10%; 102 vazias ganham valor |
| EBITDA de 12 meses | 61 | 40 | 50 vazias ganham valor, 1 fica vazia |
| EBITDA estimado de 12 meses | 160 | 48 | 145 vazias ganham valor, 3 ficam vazias |

**Prova por outra fonte.** A DVA publica a D&A por conta própria, com código fixo, e não sofre do defeito. Concordância a 5% nas células de D&A da DFC que mudaram:

| | Com valor antes e depois | Concordavam | Concordam | Vazias que ganharam valor | Concordam |
| --- | --- | --- | --- | --- | --- |
| 12 meses | 117 | 4 | 104 | 27 | 26 |
| Trimestre | 207 | 11 | 186 | 102 | 85 |

É essa concordância que devolve o EBITDA às células vazias por divergência entre DVA e DFC. Dez células se afastam da DVA. Li os documentos delas, e o valor novo é o da DFC em todas menos uma: na 018970 em 09/2019 sobra R$ 1,3 milhão, porque o acumulado de junho foi reapresentado com outra soma e nada prova a junção.

**Células que ficam vazias: 84**, todas de D&A e EBITDA da visão reapresentada, com causa. Em 9, o trimestre sai negativo porque só o acumulado seguinte foi reapresentado, como na 018465 em 12/2020: o ano reapresentado tem R$ 838.201 mil, menos que os R$ 940.510 mil dos nove meses. Em 8, da 025836 em 12/2024, a soma dobrada (29.566) coincidia com a DVA; a DFC dos dois documentos soma 29.199, e a diferença de R$ 367 mil fica à vista. Nas outras 67, a DFC corrigida passa a ter valor, difere da DVA, e vale a regra de sempre para duas fontes que divergem; antes, a soma dobrada deixava a DFC vazia e a estimativa usava só a DVA.

`roic` e `roic_proxy` vêm da etapa antiga, com dicionário próprio, e não mudam. A base didática e as regressões não leem nenhuma destas contas.

`celulas.csv` tem cada célula que muda, com o antes, o depois e a causa.
