# Parte E5l: PR 114 (ebcbd4ee) contra a r3

Cópia limpa da r3 (188 de 188 sha256 iguais antes da rodada), cadeia `--desde e02` com `TESOURARIA_POSICAO_MAIS_RECENTE`, sob a `pesado.lock` (19/12/2026, 536 s, pico 2,95 GB, saída 0). Código: `ebcbd4ee` sem alteração. Pacote: `C:/motor_execucoes/ff3_pacote_v2_25_e5l`. A r3 ficou intacta. Nada foi baixado nem apagado.

As regras da tesouraria impossível seguem a opção recomendada do cartão, **ainda sem resposta do pesquisador**.

## Resultado

As mudanças 1 a 3 fazem o que se queria, com falhas pontuais. A mudança 4, datar pela entrega o exercício sem data, acerta 14 meses e piora outros. Pontos a corrigir:

1. **PN sem ação emitida ainda apaga 3 dezembros:** 005312/2011, 020788/2018 e 022551/2014 (R$ 6,5 bi na r3), sem causa em `tesouraria_para_leitura`. A causa nova não deixa mais a espécie indeterminada, mas o teste seguinte do e04 compara a tesouraria (positiva) com as emitidas (zero) e devolve `estado_PN = inconsistente`. Nas outras linhas a posição é descartada como superada, porque o documento das emitidas é mais de 90 dias posterior à posição; nessas três não é. Sugestão: com a causa `tesouraria_em_especie_sem_acoes`, o e04 ignora a tesouraria da espécie antes desse teste.
2. **004170, 06/2018, perde R$ 257,7 bi, e o valor estava certo.** O FRE de 25/06/2018 traz 59.405.792 ações da PNA, classe já convertida, contra 12 PN emitidas. Até a E5k, a reclassificação de classe extinta do e04 resolvia. Agora a posição entra na lista e a espécie fica indeterminada antes disso. Vem da mudança 1: o documento mais próximo é a DFP de 31/12/2017, com zero PN, e o maior da janela, usado na E5k, tinha 307.140.096. O mesmo motivo pôs o 023221 na lista.
3. **Em 13 dos 56 meses que perdem valor, o ITR ou a DFP da mesma data já trazia uma tesouraria possível, a que a r3 usava** (seção seguinte).
4. **Datar pela entrega faz saldo velho passar por novo.** Uma reentrega do FRE repete o saldo da primeira versão, e ele vence posições datadas mais recentes. Isso ocorre em 36 dos 50 meses que mudam contra a E5k e no único dezembro. Datar pelo fim do exercício em curso resolveria quase todos (seção das 58 posições).

## Linhas sem valor por tesouraria_para_leitura

| causa | meses | companhias | tinham valor na r3 | dezembros | companhias | tinham valor na r3 |
|---|---|---|---|---|---|---|
| alcança as emitidas | 120 | 5 | 24 | 10 | 2 | 1 |
| FRE contraditório entre versões | 24 | 3 | 24 | 2 | 2 | 2 |
| mesmo saldo na outra espécie | 5 | 2 | 5 | 0 | 0 | 0 |
| tesouraria negativa | 3 | 1 | 3 | 0 | 0 | 0 |
| **total** | **152** | **11** | **56** | **12** | **4** | **3** |

Na E5k eram 228 meses e 21 dezembros. A diferença entre 152 e 56 são os 96 meses de capitalização zero do 021393. Com os 3 dezembros do item 1, perdem valor 56 meses (R$ 501,0 bi na r3) e 6 dezembros (R$ 9,9 bi).

### O valor da r3 estava certo?

Julgado com os documentos da mesma data e com os entregues depois (`saidas/leitura/evidencia_r3.csv`). Documento posterior serve só para julgar, não para a regra.

| companhia | linhas | tesouraria na r3 | evidência | r3 |
|---|---|---|---|---|
| 004170 PN | 1 mês | 0 | DFP da mesma data: 0 | certa |
| 024112 ON | 3 meses | 0 | DFP: 0; o FRE pôs na ON os 332.980 da PN, e os FRE entregues desde 05/2020 trazem o saldo na PN | certa |
| 023221 ON | 3 meses | 4.230.300 | DFP: 4.230.300, e 7 versões posteriores do FRE | certa |
| 021350 ON | 3 meses | 1.326.171 | DFP: 1.326.171, e 9 versões posteriores | certa |
| 025275 ON | 3 meses | 22.402 | ITR: 22.402; o FRE traz 2.623.226.412 | certa |
| 006173 | 9 meses | 2.827.206 ON e 9.608.901 PN | 21 versões posteriores trazem o mesmo; as duas primeiras, zero | certa |
| 021180 ON | 3 meses (03 a 05/2011) | 3.769.934 | 15 versões posteriores trazem o mesmo | certa |
| 021180 ON | 3 meses (12/2010 a 02/2011) | 0 | as mesmas versões trazem 3.769.934; em 12/2010 as emitidas também estão erradas | errada |
| 020141 ON | 5 meses | 0 | emitidas de 159.342 contra 1.997.519 em tesouraria: base das emitidas errada | errada |
| 020931 ON | 2010 | 290.000 | 25 versões posteriores trazem 1.337.200 | errada |
| 012653 PN | 2 meses | 0 | DFP: 0 na PN e 30.613.500 na ON; ITR anteriores e FRE põem o saldo na PN | provavelmente errada |
| 020265 ON | 9 meses e 2011 | 4.464.863 ou 15.827.575 | o FRE alterna entre 3.945.472 e 15.827.575 | sem prova |
| 021393 ON | 12 meses e 2010 | 0 | o FRE só traz 32.774.246, todas as emitidas | sem prova |

São 25 dos 56 meses com tesouraria certa na r3 (13 pelo ITR ou DFP da mesma data, 12 por versões posteriores), e os 3 dezembros do item 1. Nenhum dos 3 dezembros marcados tinha valor provado.

**Sugestão para o item 3 (decisão de regra):** quando a posição do FRE está na lista e o ITR ou a DFP da mesma data, já entregue, traz uma tesouraria possível para a espécie, usar a do ITR ou DFP em vez de deixar sem valor. Recupera os 13 meses (R$ 443,8 bi), inclusive o 004170. O custo é o 012653, que volta com o saldo na espécie provavelmente trocada (30,6 milhões de ações em 4,7 bilhões).

## Casos pedidos

| companhia | E5l |
|---|---|
| 021393 | voltou à lista: 108 meses e 9 dezembros sem valor, nenhuma linha com capitalização zero (na r3, 96 meses e 8 dezembros) |
| 005312 | os 96 meses e 7 dos 8 dezembros voltam ao valor da r3; falta 2011 (item 1) |
| 020788 | os 33 meses e 3 dos 4 dezembros voltam; falta 2018 (item 1) |
| 022551 | os 6 meses voltam; falta o dezembro de 2014 (item 1) |
| 019909 | nenhuma linha sem valor. 1.051.714 contra 2.966.350 é 0,47% das emitidas. Dezembro de 2010 usa 2.966.350; de maio de 2011 em diante, 2.570, do exercício em curso, o mesmo saldo do FRE com referência em 30/09/2011 |
| 006173 | igual à E5k: 08/2014 a 04/2015 sem valor, com a r3 certa. 06 e 07/2014 e o dezembro de 2013 usam tesouraria zero, da primeira versão do FRE (+9,0% a +9,5% sobre a r3) |
| 014460 | igual à E5k: 115.579.128 em 12/2012 e 05 a 07/2013 (−26% a −27%); a versão que contradiz só chega em 15/01/2014 |
| H (020575, 07/2011) | igual à E5k: 88.730.600 (−9,9%). A contradição do FRE de 2010 passou a ser imaterial e saiu da lista: 13.977.400 ações são 0,46% das emitidas na versão de 02/2012 (3.061.444.191), a maior das duas, que é a que o código usa; sobre a versão de 05/2011 seriam 0,54% |
| 020494 | nenhuma linha sem valor. 12/2012 usa 202.000, com R$ 4,312 bi contra R$ 4,315 bi na r3 |

## As 58 posições que não tinham data

Todas têm agora a entrega do FRE como referência, com a mesma quantidade; não resta nenhuma em 0001-01-01. Nenhuma coincide com outro bloco do mesmo FRE, nenhuma está na lista, e as 58 são usadas por alguma linha: 173 meses e 7 dezembros.

Contra a E5k, mudam 50 meses e 1 dezembro, com efeito de até 2,1%. Critério: o saldo é antigo quando a mesma quantidade já constava de posição anterior à que a E5k usava. São 36 meses e o dezembro:

| companhia | linhas | o que acontece |
|---|---|---|
| 020931 | 3 meses e o dezembro de 2011 | o FRE de 09/01/2012 repete 3.323.700, que já era o saldo de 31/03/2011, e vence 1.177.800, de 31/12/2011 (2,1%) |
| 020036 | 5 meses | os FRE de 09 e 10/2022 repetem 3.185.087, de 2021, e vencem a DFP de 30/06/2022 (3.533.499) e o ITR de 30/09/2022 (3.571.179) (0,39%) |
| 019763 | 8 meses | o FRE de 18/04/2012 repete 280.225, de 31/03/2011. Como a entrega é posterior ao desdobramento de 3 para 1 (11/04/2012), o saldo não é ajustado; o certo é 840.675 (0,12%) |
| 021016 | 7 meses | o FRE de 19/04/2013 repete 290.000, de 30/09/2012, e vence a DFP de 31/12/2012 (385.000) (0,10%) |
| 019909 | 4 meses de 2013 | 2.570 no lugar de 3.000 e 2.572 (desprezível) |
| 003980 (PN) | 9 meses, 11/2011 a 07/2012 | as reentregas repetem 13.149.138, de 29/08/2011, e vencem o ITR de 30/09/2011 e a DFP de 31/12/2011 (0,01%) |

Seis desses meses são diferença desprezível (019909 e dois do 019763). Nos outros 14 a posição sem data é de fato a mais nova: 003980, de 05 a 10/2011 (até 0,13%), e 019909, de 05 a 12/2011, que na E5k estava sem valor.

Três opções, comparadas por consulta, **sem rodar a cadeia**:

| opção | acerta | erra |
|---|---|---|
| datar pela entrega (E5l) | os 14 meses novos | 36 meses e 1 dezembro com saldo antigo, até 2,1% |
| descartar com a causa registrada | os 36 meses e o dezembro | os 14 meses novos. No 019909 voltaria 2.966.350 no lugar de 2.570, 0,73% das emitidas, cerca de R$ 0,47 bi somados em 8 meses |
| datar pelo fim do exercício em curso | os 14 meses novos, 31 dos 36 e o dezembro | 5 meses, com efeito de no máximo 0,01% (003980, 019763, 019909) |

**Sugestão: a terceira.** A referência seria a menor entre a entrega e o último exercício datado do mesmo FRE mais um ano, e no empate venceria a posição datada. Um saldo do exercício de 2011 nunca passaria à frente de uma posição de 31/12/2011, por mais tarde que o FRE fosse reentregue.

O comentário do código diz que `tesouraria_fre` (dados abertos) já data assim pela entrega; o mesmo efeito pode existir lá, e não medi. Opções linha a linha: `saidas/leitura/sem_data_opcoes.csv`. Linha a linha: `saidas/leitura/sem_data_ordem.csv`.

A soma é −R$ 0,08 bi nos meses e −R$ 0,01 bi no dezembro. É toda a diferença entre a E5k e a E5l nas linhas com valor dos dois lados.

## Comparação

| | linhas | zero | <0,1% | 0,1 a 1% | 1 a 5% | >=5% | sem base ou sem valor | efeito |
|---|---|---|---|---|---|---|---|---|
| mensal, r3 para E5l | 6.380 | 2.677 | 1.916 | 920 | 584 | 93 | 190 | −R$ 121,8 bi |
| dezembro, r3 para E5l | 553 | 235 | 162 | 89 | 37 | 12 | 18 | −R$ 4,7 bi |
| mensal, E5k para E5l | 462 | 120 | 25 | 14 | 3 | 0 | 300 | −R$ 0,08 bi |
| dezembro, E5k para E5l | 31 | 6 | 0 | 0 | 1 | 0 | 24 | −R$ 0,01 bi |

O efeito soma só linhas com valor dos dois lados. Dezembros com 5% ou mais contra a r3: os mesmos da E5k, menos o 021393/2010, que agora fica sem valor.

**Fora da tesouraria não aparece efeito.** 51 das 57 tabelas são idênticas às da r3; as 6 diferentes são as de tesouraria e a capitalização. Na capitalização, 189 meses e 17 dezembros mudam também em outras colunas: são as linhas marcadas, os 3 dezembros do item 1 e as consequências já vistas na E5j e na E5k. Nas colunas como `classe_pn_fora_do_conjunto` e `motivo_incerteza_tesouraria`, E5k e E5l só diferem nas linhas marcadas do 004170 e do 023221.

**Posição da lista com valor seguindo:** só a causa nova, que é só registrada (166 meses e 12 dezembros com valor). Nas outras causas, nenhuma.

**A lista** tem 502 posições de 50 companhias (707 de 65 na E5k): contraditório 144 de 13, em espécie sem ações 179 de 26, mesmo saldo na outra espécie 101 de 5, alcança as emitidas 55 de 6, negativa 23 de 4. Quatro posições ON do 020575 (2008 e 2009) saem como espécie sem ações, embora a companhia tenha ON emitida; nenhuma linha as usa.

**Posição que só depois se mostra contraditória:** 28 meses e 5 dezembros (70 e 9 na E5k), em `saidas/leitura/usa_posicao_contradita_depois.csv`.

**E5g:** 4 meses e 4 dezembros travados, os mesmos da E5k. **36 da E5d:** 36 de 36. **Controles:** C e D não mudam; os 18 de A e 4 dos 85 de uma só base são o 006173, e 3 são a correção do 018465, como na E5k. Seguem 18 meses e 1 dezembro com tesouraria negativa do ITR (022349, 023507), a pendência já anotada.

## À parte, para depois: 021180

Os FRE 2259, 3264 e 3623 (31/08 a 26/11/2010) trazem 671.784 ações como "Capital Subscrito"; o FRE 3899, de 20/12/2010, traz 168.877.126 como "Capital Integralizado". A r3 usa 671.784 de agosto a dezembro de 2010, e a capitalização pula de R$ 6 milhões para R$ 1,4 bilhão em janeiro. É das emitidas, não da tesouraria. Documentos em `saidas/leitura/emitidas_021180.csv`.

## Arquivos

`scripts/`: novos, `e5l_sem_data.py`, `e5l_sem_data_ordem.py`, `e5l_sem_data_opcoes.py` e `e5l_evidencia_r3.py`; os outros são os da E5k. Nas colunas dos scripts E5i e E5j, "e5i" ou "e5j" quer dizer a rodada nova (E5l) e "definitiva", a r3. `saidas/tudo.sh` e `saidas/medir.sh` têm a ordem e os argumentos.
