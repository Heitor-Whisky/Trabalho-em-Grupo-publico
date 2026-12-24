# "B3 sempre que a série for completa" (24/12/2026)

**Decisão do pesquisador (cartão, 24/12/2026):** o retorno da janela é o da série de retorno total da B3 sempre que ela está completa na janela. O Yahoo fica só onde a B3 não fecha a conta. A regra anterior, de 08/12/2026, só trocava com diferença acima de 1 ponto ou provento acima de 5% do preço.

Série completa: fechamento e volume na B3 nos dois extremos, um só segmento de ajuste e nenhuma quebra no meio (evento em ações sem registro, cisão ou direito de subscrição sem valor).

A v17 não muda. A regra entra na base nova pelo passo `retornos_novos` (`return_rules.b3_window_corrections`).

## O que muda, medido na v17

Das 9.395 janelas do Yahoo, **9.189 passam à B3** e 206 ficam: 204 porque a série quebra na janela e 2 porque falta o fechamento num extremo (`sem_serie_completa.csv`).

| Diferença entre a B3 e o Yahoo, em pontos percentuais | Janelas |
|---|---|
| até 0,01 | 6.867 |
| 0,01 a 0,1 | 1.516 |
| 0,1 a 1 | 691 |
| mais de 1 | 115 |

A diferença média é de −0,002 ponto. As 115 maiores (`maiores.csv`) já trocavam pela regra anterior. O efeito novo está nas 691 do meio.

Das 206 que ficam, 127 levam a marca `retorno_yahoo_sem_serie_b3`, com a mesma definição de antes: a B3 mostra diferença acima de 1 ponto ou provento grande, mas a série não está completa.

A janela sem retorno no Yahoo continua sem retorno: a regra troca a fonte e não preenche falta.

## O que mudou no controle da base

Com milhares de janelas trocadas em vez de cerca de 115, quatro conferências de `cadeia_base/retornos.py` ficariam frouxas, porque aceitavam qualquer mudança ligada a uma janela corrigida:

- **Momento e betas** só podem mudar depois de uma janela cuja correção chega aos sinais: diferença acima de 0,01 em logaritmo, o corte que o motor já usa. São 110 janelas na v17.
- **Limites de winsorização** só podem mudar na variável que mudou, e não em todas as da data.
- **Saídas da bolsa:** trocar um retorno por outro não prova que a ação seguiu negociando. Só um retorno que não existia prova.
- **Cenários de sensibilidade:** o número de linhas só pode mudar pelas linhas com a elegibilidade mudada ou por coluna que o cenário lê.

**O cenário `sem_retornos_b3` mudou de coluna.** Ele tira os papéis sem série no Yahoo e os achava pela fonte do preço. Com a regra nova, a fonte é a B3 em quase toda janela, e ele tiraria a amostra quase inteira. Agora lê o símbolo (`provider_symbol` terminado em `.B3`). As janelas do Yahoo já corrigidas pela B3 voltam a ele.
O símbolo também tira 43 linhas `.B3` com outra fonte: 26 reconstruções documentais, 12 saídas por OPA e 5 sucessões de código.

**O controle `provento_fora_da_janela` passa a ler também as janelas da B3.** Série completa quer dizer sem quebra de preço ou de quantidade. Não prova que todos os proventos estão nela, como a Fras-le mostrou. O controle agora aponta, na janela da B3, o provento que o Yahoo ajusta e a B3 não registra. Na v17 acrescenta três janelas que já estavam na B3: AXIA3 09/2013 (17,2%), BRKM3 12/2013 (4,5%) e CMIG3 09/2012 (3,6%).

## Falta ler

Avisos de que depende saber se o Yahoo contou o provento duas vezes ou se falta uma parcela na B3 (achado da revisão). O RAD recusa a nuvem. Até a leitura, a regra não muda.

| Papel | Dia ex | Yahoo | B3 | B3 menos Yahoo no retorno |
|---|---|---|---|---|
| ROMI3 | 14/03/2018 | 1,22% | R$ 0,0623 | -0,74 ponto |
| RANI3 | 29/04/2020 | 0,70% | R$ 0,0108 | -0,58 |
| WLMM4 | 02/05/2022 | 1,77% | R$ 0,27815 | -0,44 |
| CLSC4 | 02/05/2024 | 0,40% | R$ 0,0337 (duas parcelas) | -0,41 |
| PTBL3 | 24/03/2022 | 0,52% | R$ 0,0247 | -0,31 |

As três janelas do controle já têm causa em [proventos_errados_no_yahoo.csv](../causas_estresse_20261223/proventos_errados_no_yahoo.csv): nenhuma tem dia ex no pregão que o Yahoo ajusta. Na BRKM3 é o dividendo de abril com a data errada. O retorno da v17, que já é o da B3, está certo nas três.

## Os rótulos da janela trocada

`return_cross_check`, `janela_com_alerta` e `provento_repetido_estado` vêm de duas tabelas de alerta da base de origem. Sem refazê-las, a janela que passou à B3 seguiria como divergência aberta. O passo `conferir-formacao-retornos` grava as duas de novo e a configuração da base passa a lê-las:

- **`return_cross_check`:** a janela trocada vira `corrigido_para_b3`, e a paga pela oferta pública vira `saida_opa_dinheiro`. A que já só tinha a B3 segue `somente_b3`. A que fica no Yahoo não muda.
- **`janela_com_alerta`:** a base recalcula do rótulo novo.
- **`provento_repetido_estado`:** o teste valia para a série do Yahoo. A janela que saiu dela passa a `nao_testado`.

O recibo do passo (`formacao.json`) conta as janelas com rótulo novo em `janelas_com_rotulo_novo`.

## Refazer

`python medir.py <series_b3.parquet>`, com as séries canônicas da rodada (as de 24/12/2026 têm os 30 proventos da Fras-le).
