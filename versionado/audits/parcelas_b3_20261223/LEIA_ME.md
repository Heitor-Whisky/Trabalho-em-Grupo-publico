# Registros iguais de provento da B3 (23/12/2026)

Quando um dividendo ou JCP é pago em parcelas de mesmo valor, a B3 grava um registro idêntico para cada parcela. O motor (`b3_total_return.cash_events`) contava o registro repetido uma vez, e o retorno do dia ex perdia as outras parcelas. A repetição também pode ser só duplicata.

**Decisão do pesquisador (cartão de 23/12/2026, 16:30 UTC): "Somar só com confirmação".** Soma se o ajuste do Yahoo ou um documento mostrar as parcelas; conta uma vez se mostrar um só pagamento; sem confirmação, conta uma vez e vai a uma lista, para ler o aviso.

## Arquivos

- `../../live/parcelas_b3/parcelas_iguais.csv`: a tabela que o motor lê. Um registro repetido por linha, com `n` (quantas vezes a B3 o grava), `conta` (quantas vezes vale), `prova` e `evidencia`. `peso_pct` é o valor das repetições em % do fechamento anterior.
- `classificar.py`: gera a tabela das duas coletas da B3 (02/10 e 26/11/2026) e das duas fotos do Yahoo.
- `documentos.csv`: as leituras feitas à mão, com o protocolo do RAD. O documento manda sobre o Yahoo.
- `medir_v17.py` e `janelas_v17.csv`: as janelas da v17 em que faltou parte do provento.

## Resultado

| Prova | Conta | Registros |
|---|---|---|
| documento | soma | 35 |
| documento | uma vez | 8 |
| yahoo | soma | 143 |
| outra_classe (o mesmo ato provado na outra espécie) | soma | 116 |
| yahoo_uma (o Yahoo mostra um só) | uma vez, a ler | 10 |
| pendente | uma vez, a ler | 476 |

São 788 registros. **Nenhuma repetição que cai numa janela da base v17 ficou sem prova:** as que o Yahoo não confirmava foram lidas no RAD. As pendentes são de datas ou papéis fora das janelas da base; as mais pesadas entram na leitura quando um papel desses entrar numa série.

## O Yahoo que mostra um só pagamento

Dos oito atos em que o Yahoo mostrava um só pagamento e o documento foi lido, três eram mesmo um só (EUCA 04/2012 e 12/2013, HYPE3 02/2024) e cinco eram parcelas de que o Yahoo só pôs a primeira (CLSC4 04/2015, VLID3 12/2016, EALT4 04/2021, 04/2022 e 04/2023). Por isso `yahoo_uma` conta uma vez, como o cartão manda, mas continua na lista de leitura. Quando o Yahoo mostra a soma, os documentos lidos confirmam (CMIG3 04/2014 e 06/2022, EALT4 04/2025).

## A repetição que não é nem uma nem todas

CLSC4 de 26/06/2024: a B3 grava quatro registros de R$ 0,5695342965 e o aviso (RAD 1252771) manda pagar duas parcelas desse valor. `conta` aceita qualquer número de 1 a `n`, sempre com documento.

## Efeito na v17 (errata; a v17 não muda)

Em 18 janelas de três meses da base v17 o retorno deixou de fora parte do provento: nove com preço do Yahoo e nove com a série da B3. A maior é CLSC4 na formação de 31/03/2015: o dividendo foi de R$ 3,93488743 por PN em duas parcelas, o Yahoo pôs uma, e faltam cerca de 9,5 pontos ao retorno. As outras vão de 0,3 a 4,2 pontos. A base nova lê a tabela nas séries da B3; nas nove do Yahoo, a comparação das duas fontes (`return_rules.b3_window_corrections`) só troca o retorno quando a divergência passa de 1 ponto ou o provento de 5%.

## Unir as coletas

`b3_total_return.union_records(antiga, nova)` lê cada ato inteiro da coleta mais nova que o tem e só busca na antiga o que a nova perdeu. Concatenar as duas criaria repetições falsas, e um valor ajustado pela companhia (PNVL3 de 24/09/2026) viraria um segundo pagamento. Para as ações, `act=STOCK_ACT` (recupera os grupamentos da RCSL e da TCSA3).
