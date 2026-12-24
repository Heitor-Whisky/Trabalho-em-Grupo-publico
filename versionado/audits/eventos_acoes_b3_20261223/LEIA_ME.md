# Desdobramentos, grupamentos e bonificações que a B3 não devolve mais (23/12/2026)

A consulta de eventos da B3 só devolve o último evento de cada tipo de cada ação. A COTAHIST marca o dia ex de todos, mas não a razão. Por isso a série canônica quebrava em 293 dias (`unrecorded_stock_event`), e as janelas que passavam por eles ficavam com o Yahoo, sem conferência. Aqui a razão vem de documento da companhia.

```
python versionado/audits/eventos_acoes_b3_20261223/montar.py <pasta das séries canônicas> <pasta dos zips do FRE> --gravar
python versionado/audits/eventos_acoes_b3_20261223/medir.py <pasta das séries canônicas>
python versionado/audits/eventos_acoes_b3_20261223/proventos.py <pasta das séries canônicas> <pasta dos zips do FRE>
```

Os zips são os do FRE nos dados abertos da CVM (`fre_cia_aberta_2010.zip` a `2026.zip`). Rode sobre séries feitas **sem** estas linhas: com elas a série já não quebra, e nada é proposto.

## Regra, igual para todas as companhias

1. O dia ex é o da marca da COTAHIST.
2. A razão é a do documento já lido no projeto para a FF3, com protocolo do RAD e sha256.
3. Sem documento lido, vale o quadro 17.3 do FRE (quantidade antes e depois): a aprovação mais recente, de 120 dias antes a 3 dias depois do dia ex, se o preço a comporta e se todos os FREs concordam. A razão tem de ser redonda com até 2 ações de diferença. Mais do que isso, houve também cancelamento ou aumento, e a quantidade não mede a razão.
4. A bonificação que distribui um total de ações não dá razão redonda. Ela só entra quando a ON e a PN mostram a mesma.
5. Marca que sobra de um evento anterior entra com valor 0, se o documento lido diz que a quantidade não muda naquele dia (11 casos).
6. Ação resgatável distribuída e resgatada no ato entra como dinheiro. É o caso da Oi em 30/03/2012, 20/08/2012 e 22/03/2013.
7. Quem recebe outro papel (PN para o dono de ON, direito, bônus), a janela que a v17 suspendeu e o preço no mínimo da bolsa ficam de fora, e a série segue quebrada.

## Resultado

- `eventos.csv`: 273 linhas, 134 com documento lido e 139 pelo FRE. Já estão em [eventos_documentados.csv](../../live/eventos_documentados/eventos_documentados.csv).
- `sem_documento.csv`: 20 dias que continuam quebrados, com a causa. Seis pedem só a leitura de um aviso: GFSA3 (2017 e 2022), EZTC3 (2016 e 2019), SAUD3 (04/2022) e SLCE3 (05/2023). Outros três não têm evento no FRE: AmBev (12/2010) e DMMO3 (06/2019). **Os avisos e as atas foram lidos em 24/12/2026:** os 11 dias têm razão agora, em 12 linhas ([avisos_ipe_20261224](../avisos_ipe_20261224/LEIA_ME.md)).
- Seis dias com razão continuam quebrados porque a marca também traz direito de subscrição.
- `janelas.csv`: 91 janelas da base da v17 passam por um destes dias. O retorno da B3 bate com o da v17 a menos de 0,1 ponto em 71, e a menos de 1 ponto em 87.

As quatro que diferem mais de 1 ponto são erro do Yahoo na v17:

| Janela | v17 | Certo | Por quê |
| --- | ---: | ---: | --- |
| OIBR3 2012-06 | 1,73% | 8,60% | faltam o dividendo de R$ 0,3096 e o resgate de R$ 0,3002 de 20/08/2012 |
| TEKA4 2015-12 | −50,91% | −46,00% | o preço do Yahoo parou um dia antes do fim da janela |
| OIBR3 2012-12 | −18,30% | −16,36% | o ajuste do Yahoo em 22/03/2013 não traz todo o dinheiro do dia: dividendo de R$ 0,5107 e resgate de R$ 0,0991 |
| CMIG3 2012-03 | 4,82% | 6,67% | o ajuste do Yahoo em 30/04/2012 é menor que o dividendo de R$ 1,8971 por ação antiga, no mesmo dia da bonificação de 25%. A origem não foi provada |

## Controles

- **Evento contado duas vezes.** Uma coleta nova que traga o mesmo evento com a mesma data, tipo e razão não duplica. Com data, tipo ou razão diferente, as razões se multiplicariam. Por isso a montagem das séries para (`counted_twice`, em `marketdata/live/market.py`) quando um evento documentado e outro da mesma ação caem a até 30 dias um do outro. Nas coletas de hoje não há nenhum caso; o par verdadeiro mais próximo fica a 53 dias (dois grupamentos de 2016 da companhia 015423).
- Onde o documento lido e o FRE existem juntos, a razão é a mesma. As diferenças são da PATI4, da CMIG4 de 12/2013, da CNFB4 e da TKNO4, em que a quantidade mudou também por cancelamento ou por ação dada a outra espécie. Nesses casos vale o documento.
- **Teste do preço.** Numa bonificação pequena, o corte de 0,25 não prova a razão: ela passaria com ou sem o evento. Ali a prova é a marca do dia mais a aprovação no FRE.
- **Dias fora do normal.** BLUT3 e BLUT4 (05/2013) e LUXM3 (04/2015) têm razão com documento, mas retorno muito baixo no dia. O preço anterior da BLUT é de centavos, e o da LUXM3 é de janeiro de 2013. Nenhum entra nas quatro janelas acima.
- **Provento no mesmo dia (49 linhas, `proventos_no_dia.csv`).** O motor lê o provento por ação antiga, a de antes do evento. O montante pago, do quadro 3.5 do FRE, confirma isso em 23 linhas, entre elas as mais pesadas (CTAX, CRUZ3, ARTR3, ENBR3), e não desmente nenhuma. Nas outras 26 o FRE não dá um montante que case. As que mais pesam são SPRI5 (04/2011) e SGAS3 (09/2015): por ação nova, o provento passaria de 40% do preço, o que exclui essa leitura. MNDL, SLCE3 e LUXM3 pesam de 4 a 7 pontos e ficam sem prova nossa; a revisão conferiu MNDL e SLCE3 pelo montante.
