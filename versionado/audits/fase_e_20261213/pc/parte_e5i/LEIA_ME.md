# E5i: cadeia FF3 2.25 com a chave `TESOURARIA_POSICAO_MAIS_RECENTE`, comparada com a r3

Rodei a 2.25 outra vez com a chave ligada, de `e02` em diante, e comparei linha a linha com a r3. Nada foi adotado: a saída é uma pasta nova, e a r3 está intacta (188 de 188 sha256 iguais depois da rodada).

**Resultado.** A chave faz o que a E5g pediu: das 1.518 linhas mensais travadas, 1.515 deixam de travar. Ela também muda muito mais do que essas linhas, e cria alguns valores errados que precisam de regra antes da adoção (seção "O que precisa de regra").

## Rodada

| Item | Valor |
|---|---|
| Código | PR 114, commit b037e797 |
| Referência | `C:/motor_execucoes/ff3_pacote_v2_25_r3` (2.25 final, sem a chave) |
| Saída | `C:/motor_execucoes/ff3_pacote_v2_25_e5i_r3`, cópia limpa da r3 antes da rodada |
| Configuração | a da r3 mais a chave (`saidas/v2_25_pacote_pc_e5i_r3.json`) |
| Tempo | 486 s: e02 442, e03 4, e05 2, e04 36 |
| Memória | pico de 2,89 GB (soma dos processos, lida a cada 2 s) |
| Trava | `pesado.lock`, das 20:51:23 às 20:59:29 de 19/12/2026 |

Uma primeira tentativa, às 18:40, com o código anterior (dbf940c7), morreu em 2 s com 0xC0000142 antes de calcular qualquer coisa. A pasta dela (`ff3_pacote_v2_25_e5i`) ficou no disco e não é usada aqui.

**Linhas do RAD geradas pelo `e02`:** 28.666, de 9.472 versões de FRE (a lista do RAD tem 24.908 FRE), 233 companhias, 282 pares companhia-classe e 63 datas de referência. São 27.756 em fim de exercício e 910 dentro do ano.

## O que muda

Das 56 tabelas de `dados/`, 52 são idênticas. Mudam as três de tesouraria e a `capitalizacao_documental`, que tem as mesmas 64.715 linhas nas duas. Ações emitidas, classes, fluxos, `e03` e `e05` não mudam.

| | Mensal | Dezembro (formação) |
|---|---:|---:|
| Linhas com alguma coluna diferente | 6.125 (202 companhias) | 537 (166 companhias) |
| valor igual (só documento ou data) | 2.639 | 233 |
| efeito menor que 0,1% | 1.914 | 162 |
| 0,1% a 1% | 812 | 81 |
| 1% a 5% | 607 | 39 |
| 5% ou mais | 104 (17 companhias) | 13 (10 companhias) |
| sem efeito calculável (valor nulo ou zero na r3, ou nulo na E5i) | 49 | 9 |
| Efeito somado | −R$ 130,3 bi (−0,29% do valor dessas linhas) | −R$ 5,4 bi |

O efeito somado soma meses: a mesma companhia entra uma vez por mês. Não é perda de valor numa data.

Em `acoes_docs_tesouraria`, entram 28.611 chaves novas, todas de FRE, e nenhuma sai. Outras 2.129 linhas mantêm documento e quantidade e mudam só atributos derivados dos documentos vizinhos (corroboração em 2.033; base da quantidade em 72).

## Causa de cada linha mensal

Cada linha recebe a primeira causa que vale, na ordem da tabela (`saidas/causas/linhas_com_causa.csv.gz`).

| Causa | Linhas | Companhias | Efeito (R$ bi) | 5% ou mais |
|---|---:|---:|---:|---:|
| Travada na E5g | 1.515 | 95 | −12,35 | 48 |
| A r3 não tinha documento de tesouraria em alguma classe | 1.047 | 122 | −117,87 | 52 |
| Posição de referência mais recente, fora das travadas | 258 | 32 | −1,34 | 0 |
| Referência mais antiga | 5 | 4 | −0,08 | 0 |
| Mesma referência, outra quantidade | 897 | 98 | +1,36 | 4 |
| Só documento ou data, com a mesma quantidade | 2.403 | 157 | 0,00 | 0 |

**Por que são 6.125 linhas e não 1.518.** A E5g só procurava posições mais recentes que superassem a da tabela. A chave põe na entrada todas as versões do RAD, e isso também preenche a tesouraria que faltava. Das 1.047 linhas sem documento na r3, 834 são de 2010 e 2011 e respondem por −R$ 114,8 bi. A r3 contava zero ação em tesouraria; os primeiros FRE já publicavam o saldo. Só a 004170 soma −R$ 76,0 bi em 10 meses (−2,8% por mês).

**Por que as travadas dão −12,35 e não os −6,92 previstos.** Quase toda a diferença é a 004170 (−4,74) e a 014320 (−0,48). A E5g não tinha preço para algumas classes PN (124 classes) e não contou o efeito delas.

**Referência mais antiga.** O `escolher()` ordena primeiro os documentos preferidos e depois a distância até a data da posição. Com mais FRE na entrada, um de 31/12 passa às vezes à frente de um ITR posterior. São 5 linhas mensais e 18 de dezembro. No máximo 0,63% nas mensais. Nas de dezembro a escolha costuma ficar mais perto da data da formação. As mensais contrariam o texto da decisão ("a última posição entregue até a data").

**Série antiga.** Nas 3.419 linhas mensais com valor diferente e `mktcap_serie_v2` disponível, a E5i se aproxima dela em 2.749 e se afasta em 669. É um indício, não prova: não conferi a independência das duas séries.

## Mudanças fora da tesouraria

São 48 linhas mensais e 8 de dezembro, e todas vêm da tesouraria nova:

| Coluna | Onde | Causa |
|---|---|---|
| `classe_pn_fora_do_conjunto` | 004170, 014664 | a coluna guarda a quantidade em circulação da classe, já sem a tesouraria |
| `tem_documento` | 021393 | a tesouraria iguala as emitidas e a quantidade vai a zero |
| `tem_documento`, `emitidas_PN`, `emitidas_ON`, `recon_status_PN` | 005312, 020788, 022551, 025275, 025399 | o estado da classe passa a `inconsistente`, ou deixa de ser (seção seguinte) |
| `sucessao_docs_ON` | 025003 | o texto cita o novo documento de tesouraria; valor igual |

## O que precisa de regra antes da adoção

1. **Tesouraria igual a todas as ações emitidas (021393).** O FRE informa saldo final em tesouraria de 32.774.246 ações, o total emitido. O valor cai a zero em 11 meses (2011-05 a 2012-03) e na formação de 2010-12, que valia R$ 458,8 mi. O mesmo erro **já existe na r3**: 96 meses (2012-04 a 2020-03) e 8 dezembros com valor zero.
2. **Tesouraria PN sem PN emitida.** Três formações perdem o valor (ficam nulas), porque o FRE traz saldo PN numa companhia sem PN: 005312 em 2011-12 (117.072 ações; R$ 110,5 mi), 022551 em 2014-12 (18.200; R$ 2,97 bi) e 020788 em 2018-12 (2.138.475; R$ 3,39 bi).
3. **O mesmo saldo descontado na ON e na PN (012653, 2014-05 e 2014-06).** A DFP põe 30.613.500 ações na ON; o FRE põe as mesmas na PN. A E5i desconta nas duas e o valor cai 3,1%. Na 024112 (2019-05 a 2019-07) acontece o mesmo, com efeito de 0,03%.
4. **FRE contraditório.** A decisão manda o FRE contraditório para leitura. A chave usa a versão mais recente mesmo assim: as 30 classes travadas com quantidade diferente entre versões mudaram sem leitura. Os maiores efeitos estão na 014460 (−26,8%), na 020575 (até −9,9%, caso H) e na 006173 (até +9,2%).
5. **Posição de composição (ITR/DFP) do IMC (023574).** Continua fora da entrada do `e02`, e por isso 3 linhas seguem travadas.

Para os itens 1 e 2, uma regra igual para todas as companhias seria não usar a posição de tesouraria que alcance as ações emitidas da classe, nem a de classe sem ação emitida, e mandar o documento para leitura. Não testei essa regra.

**Para leitura, sem conclusão minha:**

- 025275 em 2020-12 ganha valor (R$ 529,0 mi) com tesouraria zero, embora o FRE 99402 informe 2,62 bilhões de ações em tesouraria para 22,4 milhões emitidas.
- 021180 (2010-08 a 2010-11, −76%) e 020028 (2010-11 a 2011-04, −31%): as emitidas da tabela (671.784 e 1.500.000) parecem baixas demais, já na r3. O valor da r3 é de R$ 4,4 mi e R$ 29,6 mi, contra mais de R$ 1 bi na série antiga.
- 002429 em 2012-05: o FRE informa 66.902 ações com referência anterior ao desdobramento de 1 para 20, e a tabela as trata como posteriores. O efeito nesse mês é de +0,13%.

A chave também corrige erros claros da r3. Na 025534 (2021-02), o ITR trazia 166.930.000 ações onde o FRE traz 166.930, e o valor sobe de R$ 362 mi para R$ 2,19 bi. Na 021440 (2013-06 e 2013-07), a tesouraria de 25.599.000 vai a zero (+17,5%). A 025399 ganha valor em 2020-12 e 2021-01.

## E5g refeita

Na r3 a medição dá as mesmas 1.518 linhas e 1.656 classes, com as mesmas causas da E5h.

| Causa na E5h (classes) | Deixam de travar | Continuam |
|---|---:|---:|
| Versão posterior com a mesma quantidade | 1.506 | 0 |
| Versão posterior com outra quantidade | 30 | 0 |
| Posição dentro do ano | 114 | 0 |
| 020788 | 3 | 0 |
| Composição do IMC (023574, 2026-05 a 2026-07) | 0 | 3 |

Há **1 linha travada nova**: 020982 em 2021-04 (−0,06%), por causa da "referência mais antiga" descrita acima. O total travado na E5i é de 4 linhas, todas de composição, com efeito de R$ 15,4 mi.

## Casos

| Caso | Linha | Tesouraria r3 | Tesouraria E5i | FRE | Valor r3 → E5i (R$ mi) |
|---|---|---:|---:|---|---|
| B | 020451 2017-06 ON | 16.020.000 | 1.580.963 | 66936 | 158,2 → 240,5 |
| G | 011312 2016-06 ON | 8.425.000 | 148.282.004 | 57877 | 1.484,8 → 1.219,3 |
| H | 020575 2011-07 ON | 43.990.100 | 88.730.600 | 10174 | 2.087,9 → 1.880,3 |
| I | 014320 2011-05 PN | 12.030.178 | 24.060.356 | 8657 | 19.240,0 → 19.028,4 |
| J | 017892 2015-05 ON | 128.337 | 1.227.749 | 47850 | nulo nas duas |

Os cinco usam o documento e a quantidade que a E5g apontou, e nenhum trava mais. Nos casos G e I o valor também reflete a outra classe.

- **E5d:** as 36 linhas batem com a posição do registro.
- **Controles negativos:** os casos A (18), C (8) e D (7) não mudam. Das 85 classes que só travavam numa das hipóteses de base, 82 não mudam e 3 mudam: 018465 ON, 2011-05 a 2011-07, de 105.872 para 26.468. A r3 multiplicava por 4 um saldo que já estava depois do desdobramento; o FRE novo traz 26.468 para 2010, com a base certa.

## Arquivos

- `saidas/comparacao`: tabelas, colunas e linhas que mudam, e as linhas geradas do RAD.
- `saidas/causas`: causa por linha, por companhia e por ano; linhas que ganham ou perdem valor; saldo repetido nas duas classes; tesouraria acima de 30% das emitidas.
- `saidas/casos`, `saidas/e5g_*`, `saidas/e5h_*`: casos, controles e medições nas duas tabelas.
- `scripts/`: `rodar.sh` chama cada medição pelo `conferir` com teto de 4 GB. Nos arquivos, "definitiva" quer dizer a r3.

Não baixei nem apaguei nada.
