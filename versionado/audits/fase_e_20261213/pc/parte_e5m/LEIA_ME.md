# Parte E5m: PR 114 (3d4549bb) contra a r3

Cópia limpa da r3 (188 de 188 sha256 iguais antes da rodada e a r3 intacta depois), cadeia `--desde e02` com `TESOURARIA_POSICAO_MAIS_RECENTE`, sob a `pesado.lock` (19/12/2026, 488 s, pico 2,93 GB, saída 0). Código: `3d4549bb` sem alteração. Pacote: `C:/motor_execucoes/ff3_pacote_v2_25_e5m`. Nada foi baixado nem apagado.

As regras da tesouraria impossível seguem a opção recomendada do cartão, **ainda sem resposta do pesquisador**.

## Resultado

As três mudanças melhoram a tabela, e toda linha que perde o valor da r3 tem causa registrada. Cada uma ainda deixa um ponto a corrigir, e há uma sugestão nova:

1. **O 004170 (06/2018) volta, mas 1,07% alto (R$ 2,75 bi).** A PN passa para a DFP de 31/12/2017 (zero) e a ON continua no FRE (31.535.402), que ainda separa 59.405.792 ações da PNA já convertida. Esse saldo some das duas espécies. A DFP traz 87.043.000 na ON, o número da r3. Sugestão: quando o ITR ou a DFP substitui uma espécie, as duas passam a vir do mesmo documento. Só muda o 004170; nas outras 10 linhas a outra espécie não tem ação emitida.
2. **Zerar a espécie sem ação perde o saldo quando ela acabou de ser convertida.** No 002429 (12/2020 e 01/2021), 2.352.000 PN viraram ON e o ITR seguinte traz 2.376.000 na ON; a linha usa 24.000 (0,9% alta). No 014826 (03/2020) são 233.000 (0,09%). Na r3 essas linhas não tinham valor. Sugestão: se a conversão é posterior à posição, levar o saldo para a espécie de destino pela razão da conversão; sem razão conhecida, deixar sem valor.
3. **O dezembro de 2011 do 020931 segue com o saldo antigo, o mesmo valor da r3 (2,0% abaixo da E5k).** A posição sem data (3.323.700, FRE 13692, de 09/01/2012) passou para 31/12/2011 e empata com a datada de outro FRE (1.177.800, FRE 19301, de 15/06/2012). A posição datada só vence dentro do mesmo FRE. Entre FRE diferentes, o `escolher` dá preferência ao documento que forneceu as emitidas, aqui o 13692. Sugestão: na mesma referência, uma posição datada já entregue vence a sem data, antes dessa preferência; entre datadas, a entregue por último. O limite: o FRE 17415, de 11/05/2012, traz o mesmo saldo antigo já datado em 31/12/2011, e a sugestão só acerta porque o 19301 foi entregue depois. **Corrige a E5l, em que eu disse que este dezembro ficaria certo:** a consulta supunha que a datada venceria também entre documentos.
4. **`mesmo_saldo_na_outra_especie`: o ITR anterior diz qual documento está certo.** Detalhe na seção seguinte.

## Linhas sem valor por tesouraria_para_leitura

| causa | meses | companhias | tinham valor na r3 | dezembros | companhias | tinham valor na r3 |
|---|---|---|---|---|---|---|
| alcança as emitidas | 113 | 2 | 17 | 9 | 1 | 1 |
| FRE contraditório entre versões | 24 | 3 | 24 | 2 | 2 | 2 |
| mesmo saldo na outra espécie | 5 | 2 | 5 | 0 | 0 | 0 |
| **total** | **142** | **7** | **46** | **11** | **3** | **3** |

Na E5l eram 152 meses e 12 dezembros. Os 96 meses de diferença entre 142 e 46 são os de capitalização zero do 021393. Perdem valor 46 meses (R$ 226,7 bi na r3) e 3 dezembros (R$ 3,4 bi), todos com causa.

### O valor da r3 estava certo?

Documento posterior serve só para julgar, não para a regra.

| companhia | linhas | evidência | r3 |
|---|---|---|---|
| 006173 | 9 meses | 21 versões posteriores do FRE trazem o mesmo | certa |
| 021180 | 3 meses (03 a 05/2011) | 15 versões posteriores trazem o mesmo | certa |
| 024112 | 3 meses (R$ 168,6 bi) | DFP e ITR anterior e seguinte põem o saldo na PN | certa |
| 021180 | 3 meses (12/2010 a 02/2011) | as mesmas versões trazem 3.769.934, não zero | errada |
| 020141 | 5 meses | emitidas de 159.342 contra 1.997.519 em tesouraria: base errada | errada |
| 012653 | 2 meses | o ITR anterior traz 30.113.500 na PN e zero na ON; o de 30/06/2014, já depois das units, traz saldo nas duas | provavelmente errada |
| 020931 | dezembro de 2010 | 25 versões posteriores trazem 1.337.200, não 290.000 | errada |
| 020265 | 9 meses e dezembro de 2011 | o FRE alterna entre 3.945.472 e 15.827.575 | sem prova |
| 021393 | 12 meses e dezembro de 2010 | o FRE só traz 32.774.246, todas as emitidas | sem prova |

**15 dos 46 meses tinham tesouraria certa na r3**; nenhum dos 3 dezembros tem prova.

**Regra possível para `mesmo_saldo_na_outra_especie`:** vale o documento que põe o saldo na mesma espécie do ITR ou DFP anterior, já entregue. No 024112, o ITR de 30/09/2018 traz PN 282.980 e ON zero: vale a DFP, e os 3 meses voltam ao valor da r3. No 012653, o ITR de 30/09/2013 traz PN 30.113.500 e ON zero: vale o FRE, com 30.613.500 na PN. Resolve os 5 meses sem usar documento posterior. Não serve se houve conversão entre as duas datas, porque aí o saldo muda mesmo de espécie (002429, 014826): nesse caso segue sem valor. Por consulta, sem rodar a cadeia.

## ITR ou DFP da mesma data no lugar do FRE

10 meses e 1 dezembro, de 4 companhias:

| companhia | linhas | FRE na lista | ITR/DFP usado | contra a r3 |
|---|---|---|---|---|
| 004170 PN | 06/2018 | 59.405.792 | 0 | 1,07% acima (item 1) |
| 023221 ON | 05 a 07/2019 | 132.951.860 | 4.230.300 | igual |
| 021350 ON | 05 a 07/2013 | −334.029 | 1.326.171 | igual |
| 025275 ON | 12/2020 a 02/2021 | 2.623.226.412 | 22.402 | igual |
| 025275 ON | dezembro de 2020 | 2.623.226.412 | 22.402 | ganha R$ 0,53 bi; na r3 não tinha valor |

O 024112 não entra, pela exceção: 3 meses seguem sem valor. No dezembro do 025275 a linha usa o ITR de 30/09/2020; a DFP de 31/12/2020 traz os mesmos 22.402.

## Os três dezembros

005312/2011 (R$ 0,11 bi), 020788/2018 (R$ 3,39 bi) e 022551/2014 (R$ 2,97 bi) voltam ao valor exato da r3. No 020788, o FRE traz 2.138.475 ações em tesouraria na PN, que não existe, e a ON da linha usa 290.739, de 31/12/2017; o ITR de 30/06/2019 traz 1.689.860 na ON. Pode ser saldo da ON posto na espécie errada, 0,3% das emitidas. Não há prova.

A mesma mudança dá valor a 4 meses que a r3 não tinha: 002429 (2), 014826 (1) e 006211 (12/2013, em que a DFP de 31/12/2013 confirma tesouraria zero nas duas espécies).

## As 58 posições sem data

As 58 mantêm a quantidade; 29 ficam com a data da entrega e 29 com o fim do exercício em curso. São usadas em 70 meses e 5 dezembros (173 e 7 na E5l). Dos 36 meses e 1 dezembro com saldo antigo na E5l, 25 meses foram corrigidos e 11 meses e o dezembro continuam:

| companhia | o que mudou | o que continua com saldo antigo |
|---|---|---|
| 020931 | 05 a 07/2012 usam 1.177.800 | dezembro de 2011 (2,0%) |
| 003980 (PN) | 05 a 07/2012 usam 13.062.834; os 6 meses bons de 2011 ficam | 11/2011 a 04/2012 (até 0,005%) |
| 019909 | 05 a 07/2013 usam 2.572; os 8 meses bons de 2011 ficam com 2.570 | 02/2013 (menos de 0,001%) |
| 019763 | 05 a 09/2012 usam 840.675, com o desdobramento | 09/2011, 03 e 04/2012 (menos de 0,001%) |
| 020036 | os 5 meses corrigidos | nada |
| 021016 | 05 a 10/2013 corrigidos | 04/2013 (0,10%) |

Com a sugestão do item 3, sairiam o dezembro e 6 dos 11 meses, inclusive o 021016. Ficariam 5 meses de até 0,004%. Por consulta, sem rodar a cadeia. Linha a linha: `saidas/leitura/sem_data_restantes.csv`.

## Dados abertos

**Data vazia não há.** Nas 4.983 linhas de ações da tabela de tesouraria não aparece data vazia nem 0001-01-01. Fica uma fragilidade sem efeito hoje: em `tesouraria_fre`, uma data vazia viraria a data da entrega, porque `min_horizontal` ignora nulos.

**O mesmo defeito existe em outra forma, com a data preenchida.** 83 linhas, de 60 companhias, são do exercício do próprio ano do FRE, com a data do fim do exercício. A quantidade pode ser a de antes, como no FRE 17415 do 020931. Comparei com o ITR, a DFP ou outro FRE da mesma referência:

| linhas que usam uma dessas posições | r3 | E5m |
|---|---|---|
| confere com outro documento | 144 meses, 18 dezembros | 54 meses, 4 dezembros |
| difere, e o outro documento já estava entregue | 17 meses | 2 meses |
| difere, e só um documento posterior mostra | 66 meses, 10 dezembros | 13 meses, 1 dezembro |
| sem outro documento para comparar | 27 meses, 4 dezembros | 17 meses |

Na E5m, acima de 0,1% das emitidas ficam o 020494 (6 meses de 2014 e o dezembro de 2013, 160.000 contra 852.800, 0,39%, só mostrado por documento posterior) e o 026034 (04/2022, 8.998.919 no FRE contra 7.891.885 na DFP, 0,13%). A regra da posição mais recente já tirou a maior parte do que havia na r3. Linha a linha: `saidas/leitura/abertos_em_curso_e5m.csv`.

## Fora da tesouraria

**Não aparece efeito.** 51 das 57 tabelas são idênticas às da r3; as 6 diferentes são as de tesouraria e a capitalização. Na capitalização, 183 meses e 15 dezembros mudam em outras colunas, como consequência de a espécie ficar sem valor ou voltar a ter. Contra a E5l, o que muda nelas está só no 002429, 006211, 014826 e 025275, as linhas que ganham valor.

## Comparação

| | linhas | zero | <0,1% | 0,1 a 1% | 1 a 5% | >=5% | sem base ou sem valor | efeito |
|---|---|---|---|---|---|---|---|---|
| mensal, r3 para E5m | 6.320 | 2.617 | 1.929 | 909 | 588 | 93 | 184 | −R$ 119,1 bi |
| dezembro, r3 para E5m | 552 | 237 | 162 | 89 | 37 | 12 | 15 | −R$ 4,7 bi |
| mensal, E5l para E5m | 118 | 78 | 12 | 11 | 3 | 0 | 14 | −R$ 0,07 bi |
| dezembro, E5l para E5m | 6 | 2 | 0 | 0 | 0 | 0 | 4 | 0 |

O efeito soma só linhas com valor dos dois lados. Contra a E5l, 14 meses e 4 dezembros ganham valor e nenhuma linha perde.

**Conferências iguais às da E5l:** lista com 502 posições de 50 companhias; E5d 36 de 36; E5g com 4 meses e 4 dezembros travados; controles C e D sem mudança; 28 meses e 5 dezembros usam posição que só depois se mostra contraditória; 18 meses e 1 dezembro com tesouraria negativa do ITR (022349, 023507). O 021180 (emitidas de 671.784 para 168.877.126) segue anotado na E5l, para depois.

## Arquivos

`scripts/`: novos, `e5m_itr_mesma_data.py`, `e5m_restantes.py`, `e5m_abertos_em_curso.py` e `e5m_sem_data.py`; os outros são os da E5l. Nas colunas dos scripts E5i e E5j, "e5i" ou "e5j" quer dizer a rodada nova (E5m) e "definitiva", a r3. `saidas/tudo.sh` e `saidas/medir.sh` têm a ordem e os argumentos; os quatro novos rodaram depois.
