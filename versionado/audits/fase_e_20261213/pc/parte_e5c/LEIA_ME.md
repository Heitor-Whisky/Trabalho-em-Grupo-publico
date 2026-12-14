# E5c: o gerador da E5b com a guarda da posição superada (código dc27b42)

A E5c é a E5b (`../parte_e5b/LEIA_ME.md`) com mais uma trava, a guarda da posição superada. A guarda aplica a regra da T2 como trava do gerador: ela segura a linha, mas não corrige nada sozinha. Os scripts são `scripts/e5c_registro.py` (o gerador), `scripts/e5c_comparar.py` (a comparação com o registro) e `scripts/e5c_olhar_guarda.py` (a tabela por documento).

## A guarda

A guarda olha cada proposta, tanto certa quanto escala_trocada, e cada linha mensal da tabela que usa o documento. Para isso, junta as posições datadas da companhia na mesma classe, vindas de duas fontes:

- a composição dos ITR/DFP: a data da posição é o dt_refer e a entrega é o DT_RECEB do índice da CVM;
- a movimentação da tesouraria no FRE do RAD: a data da posição é a data_posicao e a entrega é a do pacote.

A linha não entra quando existe uma posição que cumpre as três condições abaixo. Nesse caso ela vai para `para_leitura.csv` com a causa `posicao_superada_possivel`, e a posição que a superou fica na coluna `detalhe`.

- **Data posterior à referência do documento:** a referência é a tes_ref no FRE e o dt_refer no ITR/DFP.
- **Entregue até a data a da linha.**
- **Quantidade diferente da verdadeira proposta** por mais de 0,5% (igual_emitidas). A verdadeira é a tesouraria da tabela na certa e tesouraria/1000 na trocada.

A `tesouraria_conferida` vale por documento. Por isso, se algum mês do documento cai na guarda, o documento inteiro vai para leitura, e os meses limpos aparecem listados com a causa `documento_na_trava`. O arquivo `sem_registro/guarda_posicao_superada.csv` traz cada linha verificada e a posição superadora; `comparacao/comparacao_guarda_docs.csv` traz o resumo por documento.

## Resultado (modo sem_registro)

| | E5b | E5c |
|---|---:|---:|
| tesouraria_conferida proposta | 94 | 86 |
| linhas de erro_provado propostas | 15 | 15 |
| itens em para_leitura | 62 | 188 (126 a mais são os meses dos 8 documentos) |
| linhas que param depois das propostas (v15.3 / 2.24) | 318 / 321 | 381 / 384 |

O que a guarda tirou:

1. **Metisa 7355 e Oi 82968 saem para leitura.**
   - Metisa: a posição de 31/12/2010 no FRE (RAD 8318, entregue em 19/05/2011) é de 500 PN, contra 235.517 na tabela.
   - Oi: a posição de 31/12/2018 no FRE (RAD 84733, entregue em 31/05/2019) é de 32.030.599 ON, contra 148.282.004 na tabela.
   - São as 14 linhas por tabela que o registro dá como posição superada.
   - Com isso, a proposta certa e a conferida do registro passam a discordar em 0 documentos.
2. **A guarda tirou 8 das 94 certa e 0 das 15 linhas trocadas.**
   - As 15 trocadas (016390, 019615, 022454) passaram limpas pela guarda e continuam iguais ao registro da T1 (0,00%).
   - As 8 certa somam 63 linhas por tabela. Em 50 delas a guarda dispara; as outras 13 são meses limpos que saem junto com o documento.

| documento | o registro diz | posição superadora (fonte, data, entrega) | quantidade × verdadeira | meses na guarda |
|---|---|---|---|---:|
| Metisa 008753 FRE 7355 PN | posição superada | FRE RAD 8318, 31/12/2010, entregue 19/05/2011 | 500 × 235.517 | 22 de 22 |
| Oi 011312 FRE 82968 ON | posição superada | FRE RAD 84733, 31/12/2018, entregue 31/05/2019 | 32.030.599 × 148.282.004 | 6 de 6 |
| 014460 FRE 46459 ON | certa | FRE RAD 48285, 31/12/2014, entregue 29/05/2015 | 16.807.244 × 10.203.649 | 6 de 6 |
| Contax 019100 FRE 7683 ON | certa | FRE RAD 8138, 31/12/2010, entregue 16/05/2011 | 169.220 × 676.880 | 6 de 6 |
| CSU 020044 FRE 16266 ON | certa | FRE RAD 18534 v2, 31/12/2011, entregue 30/05/2012 | 905.308 × 1.092.800 | 24 de 26 |
| CSU 020044 FRE 37266 ON | certa | FRE RAD 39874 v2, 31/12/2013, entregue 23/07/2014 | 911.208 × 1.962.008 | 18 de 22 |
| CSU 020044 FRE 46279 ON | certa | FRE RAD 48262 v2, 31/12/2014, entregue 29/05/2015 | 553.208 × 911.208 | 12 de 14 |
| 022454 ITR 42113 ON | certa | FRE RAD 49693 v5, 31/12/2014, entregue 12/08/2015 | 1.842.400 × 1.686.000 | 6 de 24 |

A tabela mostra a primeira posição superadora; a lista completa, mês a mês, está no `guarda_posicao_superada.csv`. Os meses contam as duas tabelas juntas.

3. **Alarmes em casos que o registro dá como certa: 6 documentos, 49 linhas por tabela.**
   - Nenhum deles é arredondamento ou unidade em mil. A razão entre a quantidade verdadeira e a superadora fica entre 0,61 e 2,15, e nenhuma posição ×1000 ou ÷1000 coincide (coluna `unidade_mil`, vazia em todos).
   - Em todos, a posição superadora é a do fim do exercício seguinte, no FRE do ano seguinte, já entregue quando a tabela ainda usava o documento velho. As posições são de fato diferentes: a guarda acerta, e o registro conferiu só a escala.
   - Em todos, a última posição entregue até a data da linha continua diferente da verdadeira. Então a correção pela regra da T2 também mudaria esses meses, e o valor mudaria.
   - Contax 7683 merece ser lida à parte. A razão é exatamente 4 (676.880 = 4 × 169.220), e a unit CTAX11 é 1 ON + 4 PN. Não é escala de mil, mas pode ser troca de classe ou de unit no FRE.
4. **O modo registro continua vazio.** São 0 alvos e as quatro saídas saem vazias (pasta `registro/`).

## Como rodar e quanto custou

Cada passo rodou por `python -m marketdata conferir --esperar --teto 4`, um de cada vez, com o worktree em dc27b42 (registro em `log_rodadas.txt`):

- sem_registro: 4,5 s e 0,45 GB, com o cache dos leitores da E5b;
- registro: 2,0 s e 0,28 GB;
- comparação: 0,4 s e 0,04 GB.

O `e5c_olhar_guarda.py` lê o `conferidos.json` do worktree de código.
