# Parte E5k: o PR 114 refeito contra a r3

Cópia limpa da r3, cadeia `--desde e02` com `TESOURARIA_POSICAO_MAIS_RECENTE`, sob a `pesado.lock` (19/12/2026, 502 s, pico 2,98 GB, saída 0). Pacote: `C:/motor_execucoes/ff3_pacote_v2_25_e5k`. A r3 ficou intacta (188 de 188 sha256). Nada foi baixado nem apagado.

**Código.** A 1ª rodada, no `4cd9ff0b`, parou no e02: a janela das emitidas estourava com posição de data 0001-01-01. A 2ª usou a troca de uma linha em `saidas/ajuste_local_overflow.diff`. O `8f93af30` tem a mesma linha e só tira um import sem uso, então esta medição vale para ele. A descrição da config ainda cita o `a3aab291`; é só o rótulo.

As regras da tesouraria impossível seguem a opção recomendada do cartão, **ainda sem resposta do pesquisador**.

## Resultado

**Nenhuma linha tem posição da lista, com a causa já conhecida, e valor seguindo.** Isso vale para a posição usada e para posição da lista mais recente que a usada. Toda linha marcada fica sem valor, e nenhuma linha perde o valor sem marca. O e04 procura a lista pela companhia do documento (`E`), que só difere da companhia da linha no 017450 (usa o 023450, fora da lista); refeita por essa chave, a conferência também dá zero.

Dois pontos a corrigir antes de adotar:

1. **O 021393 voltou a capitalização zero** (107 meses e 9 dezembros; na r3, 96 e 8). A tesouraria de 31/12/2010 (32.774.246) é igual às emitidas do mesmo FRE, mas a regra nova exige também que ela alcance o maior número de emitidas dos 120 dias anteriores. O FRE 2982, de 16/09/2010, trazia 32.780.366, 6.120 ações a mais (0,02%), e a posição saiu da lista. Sugestão: comparar com o documento mais próximo da posição (FRE 4038, de 30/12/2010: 32.774.246) em vez do máximo da janela, ou aceitar uma tolerância de 0,5%.
2. **PN sem ação emitida apaga o valor da companhia.** Em 164 dos 228 meses e 15 dos 21 dezembros sem valor, a marca está numa PN que a r3 registra com emissão zero documentada. O valor não depende dessa posição, mas a companhia inteira vira NA: 005312 (96 meses e 8 dezembros), 020788 (33 e 4), 009393 (9), 004030 (8), 021091 (6 e 1), 021130 (6 e 1), 022551 (6 e 1). Sugestão: com emissão zero documentada na espécie, registrar a causa e não deixar a espécie indeterminada.

Outros três, para decidir:

3. **021180, 08 a 11/2010: as emitidas parecem erradas já na r3.** São 671.784 nesses meses e 168.877.126 em 01/2011, e a capitalização pula de R$ 6 milhões para R$ 1,4 bilhão. A tesouraria nova, 511.100, só expõe o problema: derruba em 76% um valor que já não fazia sentido. É das emitidas, não da regra da tesouraria; não procurei a causa.
4. **Posição que só depois se mostra contraditória.** 70 meses e 9 dezembros usam posição da lista antes da data em que a causa é conhecida. É o que a regra pede (sem informação futura), mas alguns efeitos são grandes: 014460 (−26% a −27%), 006173 em 12/2013 (+9,5%), 020575 (até 9,9%). Lista em `saidas/leitura/usa_posicao_contradita_depois.csv`.
5. **Divergência pequena também apaga a linha.** No 020494 (12/2012, R$ 4,3 bi na r3), as versões dizem 100.200 e 101.000: 800 ações, 0,0005% das emitidas. Com diferença abaixo de 0,5% das emitidas estão 24 dos 48 meses contraditórios com emissão (016101, 019836, 019909, 020494, 024384) e 3 dos 5 dezembros (019836, 019909, 020494). Uma tolerância sobre as emitidas manteria essas linhas; falta escolher qual valor usar. Tabela em `saidas/leitura/materialidade_contradicao.csv`.

## Linhas sem valor por tesouraria_para_leitura

| causa | meses | companhias | dezembros | companhias |
|---|---|---|---|---|
| tesouraria alcança as emitidas | 164 | 8 | 16 | 6 |
| FRE contraditório entre versões | 56 | 9 | 5 | 5 |
| mesmo saldo na outra espécie | 5 | 2 | 0 | 0 |
| tesouraria negativa | 3 | 1 | 0 | 0 |
| **total** | **228** | **20** | **21** | **11** |

Perdem valor que a r3 tinha: os 228 meses e 20 dos 21 dezembros (o 025275/2020 já era nulo). Tirando a PN sem emissão (item 2), sobram 64 meses e 6 dezembros: 019836, 019909 e 020931 (2010), 020265 (2011), 020494 (2012) e 025275 (2020).

A lista tem 707 posições de 65 companhias (na E5j, 1.183 de 79): contraditório 394 de 36, alcança as emitidas 190 de 27, mesmo saldo na outra espécie 101 de 5, negativa 22 de 3. Por companhia e linha: `saidas/leitura/`.

## Casos pedidos

| companhia | E5k |
|---|---|
| 021393 | capitalização zero em 107 meses e 9 dezembros, sem marca (item 1) |
| 009415 | PN 19.548 em vez de 30.625 em 101 meses e 8 dezembros; saiu da lista |
| 018465 | desdobramento reconhecido. 07/2010 a 01/2011: ON 6.617 e PN 2.138.772; 02 a 04/2011: ON 26.468 e PN 8.555.088. De 05 a 07/2011 a ON passa de 105.872 (o fator 4 aplicado duas vezes na r3) para 26.468 |
| 019909 | o evento saiu da lista, mas a posição de 31/12/2010 tem divergência real (1.051.714 e 2.966.350): 05 a 12/2011 e o dezembro de 2010 ficam sem valor |
| 020710 | grupamento reconhecido; fora da lista, diferença de 1 ação contra a r3 |
| 020982 | desdobramento reconhecido; fora da lista. Em 04/2021 a E5g ainda trava (ITR 103135: 7.672.845 contra 7.322.845), como na E5j |
| 020974 | cadeia inversa reconhecida: 2.442.000 em 08 a 10/2010. A contradição da posição de 2008 só é conhecida em 26/11/2010, quando já vale a de 2009 |
| 021040 | os blocos 901.797 + 5.995 seguem somados na posição de 2008, que nenhuma linha usa |
| H (020575, 07/2011) | usa 88.730.600, sem marca (−9,9% sobre a r3): a outra versão, 74.753.200, só chega em 08/02/2012 |
| 014460 | 12/2012 e 05 a 07/2013 usam 115.579.128: a versão de 4.552.448 só chega em 15/01/2014 |

## Cadeia e bloco repetido

Os 70 blocos em cadeia do RAD ficam com o último saldo, inclusive os 2 do 020974 e os 2 do 009415 que vinham dos dados abertos. As 266 linhas sem cadeia não mudam.

## Comparação

| | linhas | zero | <0,1% | 0,1 a 1% | 1 a 5% | >=5% | sem base ou sem valor | efeito |
|---|---|---|---|---|---|---|---|---|
| mensal, r3 para E5k | 6.306 | 2.567 | 1.876 | 892 | 590 | 104 | 277 | −R$ 127,7 bi |
| dezembro, r3 para E5k | 553 | 231 | 159 | 86 | 38 | 13 | 26 | −R$ 5,1 bi |
| mensal, E5j para E5k | 560 | 36 | 40 | 116 | 22 | 118 | 228 | −R$ 57,0 bi |
| dezembro, E5j para E5k | 52 | 3 | 4 | 11 | 2 | 11 | 21 | −R$ 5,0 bi |

O efeito soma só linhas com valor dos dois lados. A capitalização da r3 nas linhas que viram NA soma R$ 718,0 bi nos meses (271,9 da PN sem emissão) e R$ 49,7 bi nos dezembros (24,3). De E5j para E5k, R$ 48,3 bi são o 021393.

**Dezembros com 5% ou mais contra a r3 (13):** 006173/2013 (+9,5%) e 2014 (+6,4%), 011312/2012 (−8,3%), 2015 (−17,3%) e 2018 (+5,0%), 014460/2012 (−26,4%), 016101/2018 (−7,2%), 020028/2010 (+37,8%), 020141/2010 (+6,7%), 020451/2016 (+52,0%), 020656/2010 (+5,5%), 021393/2010 (−100%) e 022365/2012 (−34,5%).

Causa da mudança contra a r3, em linhas:

| causa | meses | efeito | dezembros | efeito |
|---|---|---|---|---|
| estava travada na E5g | 1.515 | −11,8 bi | - | - |
| não havia tesouraria antes | 1.047 | −117,6 bi | 25 | −0,7 bi |
| mesma data, outra quantidade | 987 | +2,1 bi | 44 | −0,2 bi |
| data mais recente | 258 | −0,3 bi | 227 | −4,3 bi |
| data mais antiga | 4 | −0,1 bi | 16 | +0,1 bi |
| só muda o documento ou a data | 2.496 | 0 | 241 | 0 |

**Fora da tesouraria não há efeito novo.** 51 das 57 tabelas são idênticas às da r3; as 6 diferentes são as de tesouraria (a por classe entrou agora, pela correção dos dados abertos) e a capitalização. 276 meses e 24 dezembros mudam também em colunas de fora da tesouraria: as linhas marcadas, que perdem emitidas, estado e quantidade, e as mesmas consequências da E5j (021393, 025399, 004170, 014664, 025003).

**E5g mensal:** 1.518 travadas na r3, 156 na E5j, 4 agora, as mesmas de fora da lista na E5j (023574, três meses de 2026; 020982, 04/2021). **Dezembros** com posição superadora até 31/12: 4, também as mesmas da E5j (002453, 020362, 020494/2014, 022691). **36 da E5d:** 36 de 36. **Casos B, G, I e J:** como na E5i e na E5j.

**Controles:** C (8) e D (7) não mudam. Os 18 de A são o 006173, de 08/2014 a 04/2015: o valor estava certo na r3 (ON 2.827.206), mas as versões do FRE de 2014 trazem 0 e 2.827.206, e as linhas ficam sem valor. Dos 85 de uma só base, 7 mudam: 4 são o 006173 pelo mesmo motivo e 3 são a correção do 018465.

Sobram 18 meses e 1 dezembro com tesouraria negativa vinda do ITR (022349, 023507), a pendência já anotada.

## Datas 0001-01-01

58 posições, de 51 FRE e 11 companhias (003980, 016101, 019763, 019909, 020036, 020435, 020931, 021016, 021482, 022187, 022357); 41 têm saldo. Todas vêm do RAD: o próprio XML do FRE traz `DataFimExercicioSocial` como 0001-01-01, ao lado de exercícios com data normal. Os dados abertos não têm nenhuma. Nenhuma linha da tabela usa essas posições; 7 do 003980 (PN) estão na lista como contraditórias. Documento a documento: `saidas/leitura/posicoes_data_0001.csv`. São o exercício em curso: em 54 das 58 o saldo inicial é igual ao final do último exercício datado do mesmo FRE. O saldo final é, então, uma posição mais nova que a datada, sem o dia.

Há duas saídas, e é decisão de regra: descartar com a causa registrada (a tabela fica como está) ou datar pela entrega do FRE (41 posições com saldo passariam a ser as mais recentes e mudariam linhas; não medi). Bloco a bloco: `saidas/leitura/blocos_data_0001.csv`.

## Arquivos

`scripts/`: `e5k_leitura.py`, `e5k_conferencias.py`, `e5k_contradicao_posterior.py`, `e5k_datas_0001.py`, `e5k_contra_e5j.py` e os da E5i e E5j; nas colunas destes, "e5i" ou "e5j" quer dizer a rodada nova (E5k) e "definitiva" a r3. `saidas/medir.sh` tem os argumentos; `saidas/falha_1/`, o log da rodada que parou.
