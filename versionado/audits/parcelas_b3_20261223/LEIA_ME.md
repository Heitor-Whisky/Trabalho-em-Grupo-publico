# Registros iguais de provento da B3 (23/12/2026)

Quando um dividendo ou JCP é pago em parcelas de mesmo valor, a B3 grava um registro idêntico para cada parcela. O motor (`b3_total_return.cash_events`) contava o registro repetido uma vez, e o retorno do dia ex perdia as outras parcelas. A repetição também pode ser só duplicata.

**Decisão do pesquisador (cartão de 23/12/2026, 16:30 UTC): "Somar só com confirmação".** Soma se o ajuste do Yahoo ou um documento mostrar as parcelas; conta uma vez se mostrar um só pagamento; sem confirmação, conta uma vez e vai a uma lista, para ler o aviso.

## Arquivos

- `../../live/parcelas_b3/parcelas_iguais.csv`: a tabela que o motor lê. Um registro repetido por linha, com `n` (quantas vezes a B3 o grava), `conta` (quantas vezes vale), `prova` e `evidencia`. `total_data` é tudo o que a classe paga por ação na data com, já com essa contagem. `peso_pct` é o valor das repetições em % do fechamento anterior.
- `classificar.py`: gera a tabela das duas coletas da B3 (02/10 e 26/11/2026) e das duas fotos do Yahoo.
- `documentos.csv`: as leituras feitas à mão, com o protocolo do RAD. O documento manda sobre o Yahoo.
- `medir_v17.py`: gera `janelas_v17.csv`, as janelas da v17 em que faltou parte do provento, e `pendentes_nos_sinais.csv`, a fila de leitura do beta e do momento.

## Resultado

| Prova | Conta | Registros |
|---|---|---|
| documento | soma | 40 |
| documento | uma vez | 8 |
| yahoo | soma | 143 |
| outra_classe (o mesmo ato provado na outra espécie) | soma | 121 |
| yahoo_uma (o Yahoo mostra um só) | uma vez, a ler | 6 |
| pendente | uma vez, a ler | 470 |

São 788 registros. **Nenhuma repetição que cai numa janela da base v17 ficou sem prova:** as que o Yahoo não confirmava foram lidas no RAD.

As séries da B3 também alimentam o beta (61 meses antes da formação) e o momento (13 meses). As repetições sem prova que caem nesses períodos estão em `pendentes_nos_sinais.csv`, da mais pesada à mais leve, com quantas linhas da base cada uma alcança: 31 registros. No período do momento só resta um, a correção monetária de 0,05% da MNDL3 de 27/05/2011 (`RENDIMENTO`): o aviso (RAD 295710) corrige cada parcela por um valor próprio, diferente do que a B3 repete, então ela fica pendente. Os outros 30 só entram no beta.

## O Yahoo que mostra um só pagamento

Dos doze atos em que o Yahoo mostrava um só pagamento e o documento foi lido, três eram mesmo um só (EUCA 04/2012 e 12/2013, HYPE3 02/2024) e nove eram parcelas de que o Yahoo só pôs uma (CMIG3 04/2011, SHUL4 04/2013, PNVL3 12/2013, CLSC4 04/2015, VLID3 12/2016, EALT4 05/2018, 04/2021, 04/2022 e 04/2023). Por isso `yahoo_uma` conta uma vez, como o cartão manda, mas continua na lista de leitura. Quando o Yahoo mostra a soma, os documentos lidos confirmam (CMIG3 04/2014 e 06/2022, EALT4 04/2025).

## A repetição que não é nem uma nem todas

CLSC4 de 26/06/2024: a B3 grava quatro registros de R$ 0,5695342965 e o aviso (RAD 1252771) manda pagar duas parcelas desse valor. `conta` aceita qualquer número de 1 a `n`, sempre com documento.

## Efeito na v17 (errata; a v17 não muda)

Em 18 janelas de três meses da base v17 o retorno deixou de fora parte do provento: nove com preço do Yahoo e nove com a série da B3. A maior é CLSC4 na formação de 31/03/2015: o dividendo foi de R$ 3,93488743 por PN em duas parcelas, o Yahoo pôs uma, e faltam cerca de 9,5 pontos ao retorno. As outras vão de 0,3 a 4,2 pontos. A base nova lê a tabela nas séries da B3; nas nove do Yahoo, a comparação das duas fontes (`return_rules.b3_window_corrections`) só troca o retorno quando a divergência passa de 1 ponto ou o provento de 5%.

## Unir as coletas

`b3_total_return.union_records(antiga, nova)` lê cada ato inteiro da coleta mais nova que o tem e só busca na antiga o que a nova perdeu. Concatenar as duas criaria repetições falsas, e um valor ajustado pela companhia (PNVL3 de 24/09/2026) viraria um segundo pagamento. Para as ações, `act=STOCK_ACT` (recupera os grupamentos da RCSL e da TCSA3).

## A trava contra a série montada sem a tabela

`cadeia_base/retornos.py` lê a tabela pela chave `parcelas` e para se uma série da B3 pagar, na barra que segue a data com, menos que `total_data`. Comparar só com as parcelas deixaria passar 18 dos 290 dias, em que outro provento da mesma data cobre a falta. Coleta nova da B3: regerar a tabela. `b3_total_return.fewer_records` lista os atos em que a coleta nova tem menos registros que a anterior (uma parcela pode ter se perdido); o mercado estendido os põe na fila de leitura.
