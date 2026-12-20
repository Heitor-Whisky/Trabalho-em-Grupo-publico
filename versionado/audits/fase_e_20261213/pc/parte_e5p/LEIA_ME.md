# Parte E5p: PR 114 (2115ade1) contra a r3

Cópia limpa da r3 (188 de 188 sha256 iguais antes da rodada e a r3 intacta depois), cadeia `--desde e02` com `TESOURARIA_POSICAO_MAIS_RECENTE`, sob a `pesado.lock` (20/12/2026, 550 s, pico 2,99 GB, saída 0). Código: `2115ade1` sem alteração. Pacote: `C:/motor_execucoes/ff3_pacote_v2_25_e5p`. Nada foi baixado nem apagado.

O cartão da tesouraria impossível, que a E5o dava como sem resposta, foi respondido: "Não usar e mandar para leitura". É a regra que já estava no código.

## Resultado

1. **A regra nova faz o que foi pedido.** Mudam exatamente as 33 linhas (28 meses e 5 dezembros) e nenhuma outra. As 33 têm a data da prova e a marca, e nenhuma linha fora delas é marcada.
2. **30 ficam NA** (25 meses e 5 dezembros), com a causa `fre_contraditorio_entre_versoes`, **e 3 usam a DFP** (019836), com o valor exato da r3.
3. **São 9 companhias, não 10.** O `resumo_contradicao_posterior.json` da E5o também traz 9.
4. **O B1 não muda nada.**
5. **Fora da tesouraria não aparece efeito.**

## Por que 30 de 33 viram NA

O pacote não tem ITR nem DFP na data dessas posições, quase sempre 31 de dezembro. Não é só destas companhias: em cada ano de 2011 a 2019, de 25 a 38 companhias têm tesouraria no ITR de setembro e não têm na DFP de dezembro. A partir de 2020 são de 1 a 7. **Corrigido pela E5q:** esse número só conta quem tem tesouraria no ITR de setembro; no total faltam de 162 a 308 DFP por ano (ver `parte_e5q_dfp_faltantes`).

A DFP existe na CVM em dois casos que pude conferir no PC: 020265 (entregue em 29/03/2011) e 020931 (primeira entrega em 04/03/2011). O arquivo de dados abertos de 2010 não traz a composição do capital, então a quantidade só viria do documento completo. **A E5q conferiu as outras:** 006173, 011312, 014460 e 020842 também têm a DFP na CVM, sem a composição nos dados abertos; para 020974 e 021180 (posições de 2008 e 2009) o índice não alcança. Detalhe em `saidas/leitura/dfp_ausente.txt`.

## As 33 linhas

Valores em R$ milhões. "Prova" é a entrega da primeira versão que contradiz além da tolerância do e02. Por isso, no 011312 ela é de 28/04/2015: os FRE desde 24/10/2014 já diferem, mas só em 9 ações ON e 4 PN.

| companhia | linha | espécie | valor r3 | valor E5o | valor E5p | tesouraria r3 | tesouraria E5o (FRE, posição) | ITR/DFP usado | data da prova | marca |
|---|---|---|---|---|---|---|---|---|---|---|
| 006173 | dez 12/2013 | ON e PN | 310,9 | 340,3 | NA | 2.827.206; 9.608.901 | 0; 0 (39217, 31/12/2013) | nenhum: NA | 29/08/2014 | sim |
| 006173 | mês 06/2014 | ON e PN | 136,4 | 149,0 | NA | 2.827.206; 9.608.901 | 0; 0 (39217, 31/12/2013) | nenhum: NA | 29/08/2014 | sim |
| 006173 | mês 07/2014 | ON e PN | 108,1 | 117,8 | NA | 2.827.206; 9.608.901 | 0; 0 (39913, 31/12/2013) | nenhum: NA | 29/08/2014 | sim |
| 011312 | dez 12/2013 | ON e PN | 5.898,0 | 5.898,0 | NA | 84.251.000; 72.808.000 | 84.250.695; 72.808.066 (39528, 31/12/2013) | nenhum: NA | 28/04/2015 | sim |
| 011312 | mês 02/2014 | ON e PN | 6.109,0 | 6.109,0 | NA | 84.251.000; 72.808.000 | 84.250.695; 72.808.066 (34669, 31/12/2013) | nenhum: NA | 28/04/2015 | sim |
| 011312 | mês 03/2014 | ON e PN | 5.173,5 | 5.173,5 | NA | 84.251.000; 72.808.000 | 84.250.695; 72.808.066 (36008, 31/12/2013) | nenhum: NA | 28/04/2015 | sim |
| 011312 | mês 04/2014 | ON e PN | 3.566,3 | 3.566,3 | NA | 84.251.000; 72.808.000 | 84.250.695; 72.808.066 (36467, 31/12/2013) | nenhum: NA | 28/04/2015 | sim |
| 014460 | dez 12/2012 | ON | 7.470,0 | 5.499,8 | NA | 5.453.000 | 115.579.128 (29289, 31/12/2012) | nenhum: NA | 15/01/2014 | sim |
| 014460 | mês 05/2013 | ON | 6.990,5 | 5.118,4 | NA | 5.453.000 | 115.579.128 (28870, 31/12/2012) | nenhum: NA | 15/01/2014 | sim |
| 014460 | mês 06/2013 | ON | 6.307,9 | 4.618,6 | NA | 5.453.000 | 115.579.128 (29289, 31/12/2012) | nenhum: NA | 15/01/2014 | sim |
| 014460 | mês 07/2013 | ON | 6.698,5 | 4.904,6 | NA | 5.453.000 | 115.579.128 (29289, 31/12/2012) | nenhum: NA | 15/01/2014 | sim |
| 019836 | mês 08/2012 | ON | 13.665,6 | 13.665,6 | 13.665,6 | 2.907.000 | 2.907.039 (21076, 31/03/2012) | DFP 18623, 2.907.000 | 05/05/2014 | sim |
| 019836 | mês 09/2012 | ON | 14.971,5 | 14.971,5 | 14.971,5 | 2.907.000 | 2.907.039 (21076, 31/03/2012) | DFP 18623, 2.907.000 | 05/05/2014 | sim |
| 019836 | mês 10/2012 | ON | 15.747,8 | 15.747,8 | 15.747,8 | 2.907.000 | 2.907.039 (21076, 31/03/2012) | DFP 18623, 2.907.000 | 05/05/2014 | sim |
| 020265 | dez 12/2010 | ON | 3.751,3 | 3.755,8 | NA | 4.464.863 | 3.945.472 (9658, 31/12/2010) | nenhum: NA | 21/11/2011 | sim |
| 020265 | mês 06/2011 | ON | 3.300,3 | 3.304,2 | NA | 4.464.863 | 3.945.472 (9658, 31/12/2010) | nenhum: NA | 21/11/2011 | sim |
| 020265 | mês 07/2011 | ON | 2.957,7 | 2.961,2 | NA | 4.464.863 | 3.945.472 (10355, 31/12/2010) | nenhum: NA | 21/11/2011 | sim |
| 020265 | mês 08/2011 | ON | 3.035,7 | 3.039,4 | NA | 4.464.863 | 3.945.472 (10355, 31/12/2010) | nenhum: NA | 21/11/2011 | sim |
| 020265 | mês 09/2011 | ON | 2.393,9 | 2.396,8 | NA | 4.464.863 | 3.945.472 (11855, 31/12/2010) | nenhum: NA | 21/11/2011 | sim |
| 020265 | mês 10/2011 | ON | 2.862,3 | 2.865,7 | NA | 4.464.863 | 3.945.472 (12166, 31/12/2010) | nenhum: NA | 21/11/2011 | sim |
| 020842 | dez 12/2015 | ON | 776,5 | 780,8 | NA | 15.508.800 | 14.022.000 (57747, 31/12/2015) | nenhum: NA | 26/04/2017 | sim |
| 020842 | mês 06/2016 | ON | 723,4 | 727,7 | NA | 3.101.760 | 2.804.400 (57747, 31/12/2015) | nenhum: NA | 26/04/2017 | sim |
| 020842 | mês 07/2016 | ON | 804,6 | 809,4 | NA | 3.101.760 | 2.804.400 (58035, 31/12/2015) | nenhum: NA | 26/04/2017 | sim |
| 020931 | mês 02/2011 | ON | 679,1 | 679,1 | NA | 290.000 | 290.000 (4745, 31/12/2010) | nenhum: NA | 31/05/2011 | sim |
| 020931 | mês 03/2011 | ON | 680,5 | 680,5 | NA | 290.000 | 290.000 (5076, 31/12/2010) | nenhum: NA | 31/05/2011 | sim |
| 020931 | mês 04/2011 | ON | 705,8 | 705,8 | NA | 290.000 | 290.000 (5076, 31/12/2010) | nenhum: NA | 31/05/2011 | sim |
| 020974 | mês 08/2010 | ON | 614,5 | 596,3 | NA | 0 | 2.442.000 (1822, 31/12/2008) | nenhum: NA | 26/11/2010 | sim |
| 020974 | mês 09/2010 | ON | 577,4 | 560,3 | NA | 0 | 2.442.000 (3022, 31/12/2008) | nenhum: NA | 26/11/2010 | sim |
| 020974 | mês 10/2010 | ON | 598,0 | 580,3 | NA | 0 | 2.442.000 (3022, 31/12/2008) | nenhum: NA | 26/11/2010 | sim |
| 021180 | mês 08/2010 | ON | 4,4 | 1,1 | NA | 0 | 511.100 (2259, 31/12/2009) | nenhum: NA | 20/12/2010 | sim |
| 021180 | mês 09/2010 | ON | 5,0 | 1,2 | NA | 0 | 511.100 (2259, 31/12/2009) | nenhum: NA | 20/12/2010 | sim |
| 021180 | mês 10/2010 | ON | 6,3 | 1,5 | NA | 0 | 511.100 (3264, 31/12/2009) | nenhum: NA | 20/12/2010 | sim |
| 021180 | mês 11/2010 | ON | 6,3 | 1,5 | NA | 0 | 511.100 (3623, 31/12/2009) | nenhum: NA | 20/12/2010 | sim |

## 014460: dezembro de 2012 e maio a julho de 2013

As quatro linhas ficam NA, como a regra manda. Os FRE entregues de 31/05/2013 a 03/12/2013 trazem 115.579.128 ações na ON em 31/12/2012; os de 15/01/2014 em diante, 4.552.448. O ITR de 30/09/2012 traz 5.453.000, próximo do segundo número: o errado é o primeiro. A E5o usava o errado e ficava 26% a 27% abaixo da r3. A r3, com os 5.453.000 de setembro, ficava a cerca de 0,2% do valor com 4.552.448.

A PN não é contestada: zero, do ITR 22389.

## Conferência por outro caminho

O `e5p_contradicao_posterior.py` não usa a marca do código: procura as linhas cujo documento escolhido só depois foi contraditado. Na E5o achava as 33, todas com valor. Agora acha 30, **todas sem valor**, e o 019836 saiu, porque usa a DFP. Nenhuma linha com valor usa posição contradita depois.

## O que se perde nas 30 linhas

| companhia | linhas NA | o que os documentos mostram |
|---|---|---|
| 006173 | 3 | O FRE contradito traz zero. Os seguintes repetem exatamente o número da r3: **a r3 estava certa**. |
| 014460 | 4 | Ver acima: **a r3 estava quase certa** e a E5o, errada. |
| 011312 | 4 | O FRE contradito e os ITR de 30/09/2013 e 31/03/2014 concordam, a menos do arredondamento. Quem destoa são os FRE de 28/04/2015 em diante (55.859.940 ON e 102.150.550 PN). **r3 e E5o provavelmente certas**. |
| 020265 | 6 | O 3.945.472 foi trocado por 15.827.575 em 21/11/2011, mas volta nos nove FRE de 28/01/2013 em diante: **a E5o provavelmente certa**. A r3 usava a posição de 2009. |
| 020842 | 3 | O FRE trazia 2.804.400 e os de 26/04/2017 em diante, zero. Não sei qual está certo. |
| 020931 | 3 | 290.000 vira 1.337.200. r3 e E5o usavam 290.000. |
| 020974 | 3 | 2.442.000 vira 783.000. A r3 usava zero. |
| 021180 | 4 | 511.100 vira 3.769.934, acima das emitidas usadas (671.784), que já estavam em dúvida. A r3 usava zero. |

Somam R$ 55,0 bi nos 25 meses e R$ 18,2 bi nos 5 dezembros, a valores da r3 (soma de linhas, não de companhias).

No 019836, que usa a DFP, só uma versão destoa: a 31180, com 5.814.078, o dobro exato das outras 17.

**Limite da regra:** ela trata a primeira versão que discorda como prova, sem dizer qual lado está certo. Em 011312 e 020265, e no 019836, a posição descartada é a que os outros documentos confirmam. A marca `tesouraria_prova_posterior` permite achar essas linhas. Ela também usa informação de depois da data da linha: em análise que exija só o que se sabia na época, as 33 precisam ser tratadas pela marca.

## B1: mesmo saldo na outra espécie

Nenhuma mudança. A lista segue com 502 posições, 101 por essa causa, com as mesmas causas e datas. As linhas afetadas são as mesmas 5: 012653 (05 e 06/2014) e 024112 (05 a 07/2019). O motivo: nas 101 posições, o ITR/DFP da mesma data já tinha sido entregue quando o FRE saiu (nenhum posterior).

## Linhas sem valor por tesouraria_para_leitura

| causa | meses | companhias | tinham valor na r3 | dezembros | companhias | tinham valor na r3 |
|---|---|---|---|---|---|---|
| alcança as emitidas | 113 | 2 | 17 | 9 | 1 | 1 |
| FRE contraditório entre versões | 49 | 8 | 49 | 7 | 6 | 7 |
| mesmo saldo na outra espécie | 5 | 2 | 5 | 0 | 0 | 0 |
| **total** | **167** | **12** | **71** | **16** | **7** | **8** |

Na E5o eram 142 meses (46 com valor na r3) e 11 dezembros (3). Nenhuma linha perde valor sem causa.

## Fora da tesouraria

**Não aparece efeito.** 51 das 56 tabelas comparadas da r3 são idênticas; as outras 5 são quatro de tesouraria e a capitalização. Há duas tabelas novas, `acoes_docs_tesouraria_fre_para_leitura` e `acoes_docs_tesouraria_fre_sem_data`. É o mesmo quadro da E5o, cujo LEIA_ME dizia 57, 6 e uma tabela nova: a contagem certa é esta. Contra a E5o só mudam as 33 linhas. Nelas, estado, emitidas, quantidade e valor da espécie ficam vazios como consequência do NA. Há quatro colunas novas, as duas da data da prova e as duas da marca.

## Comparação

| | linhas | zero | <0,1% | 0,1 a 1% | 1 a 5% | >=5% | sem base ou sem valor | efeito |
|---|---|---|---|---|---|---|---|---|
| mensal, r3 para E5p | 6.308 | 2.612 | 1.917 | 902 | 584 | 84 | 209 | −R$ 116,5 bi |
| dezembro, r3 para E5p | 552 | 236 | 161 | 87 | 38 | 10 | 20 | −R$ 2,8 bi |
| mensal, E5o para E5p | 28 | 0 | 3 | 0 | 0 | 0 | 25 | 0,0 |
| dezembro, E5o para E5p | 5 | 0 | 0 | 0 | 0 | 0 | 5 | 0,0 |

O efeito soma só linhas com valor dos dois lados.

**Conferências iguais às da E5o:** E5d 36 de 36; mesmas linhas travadas na E5g; controles C e D sem mudança; os 83 casos dos dados abertos; 18 meses e 1 dezembro com tesouraria negativa do ITR (022349, 023507).

**Não entra aqui:** a proposta de conversões (`parte_e5o_conversoes`: 002429, 014826, 017892) não está em `2115ade1`, e essas linhas seguem como na E5o.

## Arquivos

`scripts/`: novos, `e5p_prova_posterior.py` (as 33 linhas e o B1), `e5p_docs_da_data.py` (todos os documentos de cada posição), `e5p_dfp_ausente.py` e `e5p_tabela_33.py`; os outros são os da E5o. Nas colunas dos scripts E5i e E5j, "e5i" ou "e5j" quer dizer a rodada nova (E5p) e "definitiva", a r3. As 33 linhas estão em `saidas/leitura/linhas_33.csv` e `docs_da_data_33.csv`. Três scripts só de leitura (`e5p_docs_da_data.py`, `e5p_dfp_ausente.py` e `e5p_tabela_33.py`) rodaram direto, com `python -I`, fora do `conferir`, e não estão no log. `log_rodadas.txt` mostra o `e5p_contra_e5o` com saída 2 na primeira vez (nome de arquivo errado) e 0 na segunda.
