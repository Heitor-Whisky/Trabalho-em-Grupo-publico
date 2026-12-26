# Leitura das células sem causa da rodada corrigida (26/12/2026)

2.504 sem causa contra a rodada5; 2.102 são as mesmas de 25/12, já lidas. Das 402 novas, 259 são raízes e 143 derivam delas. Refeitas com as tabelas da v17 e as regras do b80ba911, num script à parte do motor.

- 156 só mudam de situação: valor igual, ou D&A ainda sem valor com motivo mais preciso (002100, 005770, 009989).
- NA para valor nas contas de doze meses: das 102 refeitas, 80 batem direto com os documentos (58 pelo acumulado, 13 pela soma dos trimestres, 9 pela individual); as outras 22 estão explicadas nos itens abaixo. Os trimestres isolados, os crescimentos e as células round7 não têm conta própria no script: seguem as mesmas linhas.
- 003549 e 023426: o ITR traz a divisão do lucro zerada e minoritários nulos; o valor é o lucro total na escala certa. 023426 em 03/2024: 203.021 + 249.735 + 57.668 = 510.424 (R$ mil).
- 021946: a depreciação de 2010 e do 1T11 faltava na DVA da época e foi corrigida (1.091 e 1.032). Doze meses em 03/2012: 5.022 + 2.109 − 1.032 = 6.099 (antes 7.131). Em 03/2011, 2.123: a despesa de 2010 cai toda no 4T10, nos três ITR de 2010 ela é zero.
- 016861 (2T11, janela lida, ITR 11346), 009539 (sinal dos minoritários no ITR da época) e 015423 (diferença de R$ 1 mil, arredondamento): conferidas.
- Valor para NA: 003182 em 09/2013 e 03/2014 (a receita mudou de base; sem documento da base nova, `quebras_excecoes.json`); 009989 no 2T18 na data (o ITR 81044 errou o trimestre isolado, e a prova, no ITR 86886, só chegou em 08/2019); 005770 em 12/2013 e 06/2019 e 009989 em 09/2012, D&A com DVA e DFC divergentes.

## O portão da montagem

O `pit_no_rewrite` aceitou 52.424 células e recusou 60, de 6 companhias. São 24 raízes e 36 que as leem pela fórmula. Leitura em `versionado/live/reescritas_lidas.json`, cada par de valores com a sua conta: 026077, 010880 e 009989 passam da soma dos trimestres para o acumulado; 009989 no 2T18, 005770, 021946 e 016861 vêm de correção de documento. Em 5 das 6 companhias nenhuma indica regra errada. Na 026077 a revisão achou erro: a receita de 03/2026 junta trimestres de apresentações diferentes, e nem 25.554 nem 20.383 mil estão certos. A célula passa a ficar vazia, com mais seis datas da mesma companhia (`versionado/audits/receita_026077_20261226/prova.md`), o que pede outra rodada inteira.

## Valor provado que não entrou: 024392 em 2024

A receita de doze meses da 024392 (Hapvida) em 03, 06 e 09/2024, na visão da data, tem valor provado nos documentos (28.190.677, 28.003.916 e 28.702.187 mil) e saiu vazia do motor. O quarto trimestre de 2023 vem da primeira DFP (135370), trocada pela segunda (137197) em 13/05/2024, e a trava da versão substituída barrava a célula inteira. O valor provado não usa os trimestres: sai da segunda DFP e dos ITRs em vigor na data. Agora a trava só o barra se um dos documentos dele tiver sido substituído até a data da célula.

Conferido no motor só com a 024392, com a lista de versões substituídas dela: antes as três datas ficam vazias; depois recebem os valores provados, e nenhuma outra data da receita muda.

Os outros valores esperados foram conferidos no painel do ensaio e bateram, nas duas visões. A exceção é a 010960 em 03/2016, que fica vazia porque as duas contas discordam (o certo é 43.779 mil).
