# A linha que só existe em outro acumulado (24/12/2026)

Item A2 da revisão independente do PR 177. O defeito já está na v17, que não muda; a correção entra na rodada nova, na mesma chave da [linha repetida](../linha_repetida_20261224/LEIA_ME.md).

## O mecanismo

A demonstração do fluxo de caixa sai acumulada desde janeiro. O trimestre é um acumulado menos o anterior, e os 12 meses de março, junho e setembro são o ano anterior mais o acumulado de agora, menos o acumulado do ano anterior até o mesmo mês. O motor fazia essa conta código a código. Se a companhia mostra duas linhas de D&A no acumulado de nove meses e uma só, somada, no do ano, a segunda linha não era descontada.

**Exemplo, 023248 em 12/2025, em R$ mil:** a conta por código dá 223.504. A linha do direito de uso, 118.997 em nove meses, ficou sem descontar. A diferença dos acumulados inteiros dá 104.507, que é o valor da DVA.

Descontar sempre também erra. Quando a companhia só parou de mostrar a linha, o trimestre sairia negativo (005770 em 06/2025: 5.641 negativos).

## A correção

Chave `latest_document_lines.lines_only_before` do dicionário, só para a D&A da DFC (`dda_dfc_candidate`). Quando uma linha com valor conta em outro acumulado da janela e não existe no da data, há duas leituras: a soma por código e a diferença dos acumulados inteiros.

1. Se as duas ficam a até 1% uma da outra, nada muda.
2. Se diferem, vale a mais próxima da D&A da DVA, desde que a até 1% dela. É a mesma tolerância do juiz do EBITDA divulgado.
3. Se nenhuma bate, ou não há DVA, a célula fica vazia, com a causa `line_only_in_another_accumulation_without_proof`. Havendo DVA, leva também `known_DVA_DFC_scope_divergence`, e o EBITDA segue bloqueado como já era. Sem isso, a célula vazia deixaria de discordar da DVA e liberaria um EBITDA que ninguém confirmou.

**A célula sem prova segue o mesmo caminho do valor divergente.** A D&A usada no EBITDA consulta, com a soma por código, o que já consultava antes de bloquear: o direito de uso em linha separada, a leitura alternativa da DFC e o EBITDA divulgado como juiz. Se nem a DVA nem a soma por código batem com o divulgado, o juiz tenta a diferença dos acumulados inteiros. Com EBIT 100, DVA 5 e DFC 7, um divulgado de 105 dá D&A 5, da DVA; um de 107,5 dá 7, da DFC. A D&A estimada também considera o direito de uso.

**Os 12 meses levam a causa do trimestre vazio.** Quando não há conta direta, os 12 meses são a soma de quatro trimestres. Se ela falha só por causa de um trimestre sem prova, a célula leva as causas dele. Se falta outro trimestre por outra causa, a soma já não existia e nada muda. É só a causa: o EBITDA de 12 meses que sai da DVA continua como estava, porque essa soma nunca foi comparada com ele.

A chave tem versão própria (`linha_so_no_acumulado_20261224`). A célula em que a DVA decide leva a versão em `calculation_json`, com as duas leituras, a prova e a escolhida.

**Dois reparos na conta do PR 177**, que descontava as linhas do acumulado anterior quando o documento mais recente as juntou:

- o código que no acumulado anterior era de outra conta não entra mais. Ele deixava vazio o trimestre do capex ampliado em 008192 (06/2013), 021482 (09/2015) e 022357 (06/2019);
- a linha que só mudou de número não é mais descontada duas vezes na D&A. Isso deixava vazio o trimestre de 013986 (09/2019) e 025712 (09/2022), que agora batem com a DVA.

## O que muda

Chave como estava no PR 177 contra a chave de agora, célula a célula, em 205 companhias: as 185 daquela prova e mais 20 da lista do revisor. As outras 21 da lista não estão nas tabelas da base.

| | Visão da época | Visão reapresentada |
| --- | --- | --- |
| Células que mudam | 312 | 401 |
| Companhias | 25 | 37 |
| EBITDA do trimestre: vazias que ganham valor | 14 | 16 |
| EBITDA de 12 meses: vazias que ganham valor | 10 | 11 |
| EBITDA medido que se perde | 0 | 0 |

**Esta medição roda com o juiz desligado** (o EBITDA divulgado como juiz e como último recurso), porque o catálogo do divulgado só existe no PC. O zero da última linha vale assim. Com o juiz ligado, as células sem prova que discordam da DVA passam por ele como antes; o que muda se confere na rodada6, no PC. A regra está provada nos testes (`tests/test_disclosed_ebitda_judge.py`).

**D&A da DFC contra a DVA, a 1%:**

| | Trocam de valor | Batiam | Batem | Vazias que ganham valor | Ficam vazias |
| --- | --- | --- | --- | --- | --- |
| Época, trimestre | 16 | 0 | 16 | 0 | 19 |
| Época, 12 meses | 28 | 1 | 27 | 0 | 39 |
| Reapresentada, trimestre | 26 | 0 | 26 | 2 | 21 |
| Reapresentada, 12 meses | 31 | 1 | 30 | 0 | 41 |

A concordância das que trocam é o critério da escolha, então não é prova independente; o que ela mostra é que o valor antigo estava errado e o novo é o de duas fontes. Duas células de 12 meses não batem a 1%, porque são a soma de quatro trimestres e só um deles foi corrigido: 022365 em 03/2015 (1,3%) e 020362 em 06/2021 (9,6%; antes, 4,9%).

**As que ficam vazias** estavam longe da DVA: 34% na mediana da visão da época e 21% na reapresentada. Uma só batia a 1%, a 018821 em 09/2021, na época: 12 meses somados de quatro trimestres, um deles sem prova. Na 005770 e na 018465, a DFC e a DVA divergem por mais do que a linha perdida.

**Um EBITDA estimado se perde**, na época: 023574 em 12/2021. A companhia não tem DVA nessa data, a estimativa vinha só da DFC, e as duas leituras diferem.

## O capex ampliado

O capex ampliado (`capex_extended_items`) também é achado pelo nome e soma linhas. Foi medido em 24/12/2026, nas 67 companhias da base que têm alguma linha dele. Em 40 delas falta, numa data, linha de outro acumulado da mesma janela; as 40 rodaram nas duas visões, com a chave ligada só para registrar as duas leituras.

O defeito é raro. As leituras diferem em dez células de quatro companhias ([capex_ampliado.csv](capex_ampliado.csv)); quatro já estavam vazias por outra causa, e seis têm valor:

- **Irani (002429), 12 meses de 03, 06 e 09/2016 na visão da época e de 06 e 09/2016 na reapresentada: erradas.** A aplicação em propriedade para investimento de 2015 (R$ 10,4 milhões) só aparece na DFP. Os ITRs de 2016 não mostram a linha, e a v17 deixa o valor de fora. A DFP de 2016 e o ITR de 03/2017 mostram a linha com zero em 2016, então os R$ 10,4 milhões entram inteiros. Em 03/2016 o certo é 62,8 milhões, não 52,4.
- **018708, terceiro trimestre de 2025 na reapresentada: certa como está.** A linha mudou de código e de valor num documento seguinte. A diferença dos acumulados inteiros é que erra.

Por isso a chave não se estende ao capex ampliado: sem uma testemunha como a DVA, ela esvaziaria uma célula certa para corrigir as da Irani. Quando a linha some por inteiro da data, o motor já deixa a célula vazia (`absent_in_documents`). As cinco células da Irani ficam em [pendências](../../../docs/pesquisa/pendencias/v17_errata_e_antigos.md).

`celulas.csv` tem cada célula que muda, com o antes, o depois, a DVA e a causa. `comparar.py` a refaz das saídas das rodadas.
