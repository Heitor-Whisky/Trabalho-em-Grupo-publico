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

## Refazer

`python medir.py <series_b3.parquet>`, com as séries canônicas da rodada (as de 24/12/2026 têm os 30 proventos da Fras-le).
