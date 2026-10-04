"""E03b: proventos e eventos em ações de cada janela pendente, lidos nos documentos do RAD/CVM (textos/), e a decisão.

Cada item: chave (company_id, formation_date), id do item, pendência do E03, decisão e os eventos da janela (entrada, saída]:
  proventos: (data ex, valor por ação em R$, descrição, protocolos IPE dos documentos que dão o valor e a data ex);
  acoes:     (data ex, ações recebidas por ação possuída, ticker das ações recebidas, descrição, protocolos) — bonificação
             ou desdobramento; "mesmo" = mesma classe do papel da janela.
Decisões: b3_series (a série B3 confere com o aviso), documental (nenhuma das duas fontes confere e o aviso dá o valor),
manter (o Yahoo está certo), remetida_E10 (a janela tem subscrição: o valor do provento fica conferido para o E10, que
reconstrói a janela; ver pendências).

Os valores são os do aviso (bruto, por ação ou por unit da classe da janela). Datas ex são o primeiro pregão em que o papel
negocia ex, pelo documento (quando o documento dá a data com, o ex é o pregão seguinte, conferido com a marca da COTAHIST).
"""

ITENS = [
    # ---------------- E03-16b: omissões totais em que a série B3 não fechava ----------------
    dict(chave=("BR_CVM_005770", "2011-09-30"), id="E03b-01", pendencia="E03-16b", decisao="b3_series",
         proventos=[("2011-12-26", 0.251415, "JCP de R$ 0,251415 por ação PN (R$ 0,228559 por ON), posição de 23/12/2011, ex em 26/12/2011",
                     ["315341", "315335"])],
         achado="Aviso e ata do CA de 22/12/2011: um único JCP de R$ 0,251415 por PN. Os dois registros iguais da B3 (mesmo código, valor e data com) "
                "são duplicata, não parcelas; a série B3 somou o valor uma vez, como o aviso. O Yahoo omitiu o JCP (fator constante)."),
    dict(chave=("BR_CVM_009512", "2013-03-31"), id="E03b-02", pendencia="E03-16b", decisao="b3_series",
         proventos=[("2013-04-30", 0.276068, "JCP (dividendo de 2012) de R$ 0,27 por ON, atualizado pela Selic até 29/04/2013 = R$ 0,276068, "
                     "valor usado pela B3 para a cotação ex-JCP a partir de 30/04/2013; posição de 29/04/2013", ["378104", "377524"])],
         achado="Comunicado de 29/04/2013: R$ 0,276068 por ON para o cálculo ex em 30/04/2013. A B3 registra R$ 0,275224 (0,13066 + 0,135 de JCP e "
                "0,003034 + 0,00653 de rendimento Selic); a diferença é 4,4e-5 do fechamento pré-ex (dentro da tolerância de 1e-4). O resíduo de "
                "-0,181 % apontado na verificação não é provento: é o fechamento do Yahoo na entrada (R$ 16,55 contra R$ 16,58 da COTAHIST em 01/04/2013)."),
    dict(chave=("BR_CVM_020524", "2016-03-31"), id="E03b-03", pendencia="E03-16b", decisao="b3_series",
         proventos=[("2016-04-25", 0.160137233, "dividendo de R$ 0,160137233 por ON, data base 22/04/2016, ex em 25/04/2016", ["511724"]),
                    ("2016-05-24", 0.010731501, "dividendo intercalar de R$ 0,010731501 por ON, data base 23/05/2016, ex em 24/05/2016", ["515494"])],
         achado="Avisos de 22/04 e 05/05/2016 conferem com a B3 nos dois proventos; o Yahoo omitiu o primeiro (fator constante). O resíduo de +0,237 % "
                "da verificação é o fechamento do Yahoo na entrada (R$ 4,23 contra R$ 4,22 da COTAHIST em 01/04/2016), não provento."),
    dict(chave=("BR_CVM_002461", "2021-12-31"), id="E03b-04", pendencia="E03-16b", decisao="b3_series",
         proventos=[("2022-03-31", 0.93383489043, "JCP de R$ 0,93383489043 por PN, pago em duas parcelas de R$ 0,46691744521; detentores em "
                     "30/03/2022, ex em 31/03/2022", ["960936", "957894"])],
         achado="Aviso de 30/03/2022: JCP total de R$ 0,93383489043 por PN em duas parcelas iguais. Os dois registros da B3 são as parcelas e a série "
                "B3 somou as duas: confere. (O sumário da RCA de 24/03 dava detentores em 25/03 e ex em 28/03; o aviso de 30/03, posterior, fixa "
                "30/03 e 31/03, que é a marca EJ da COTAHIST.) O Yahoo omitiu o JCP."),
    dict(chave=("BR_CVM_002461", "2023-06-30"), id="E03b-05", pendencia="E03-16b", decisao="documental",
         proventos=[("2023-10-02", 1.311910794, "JCP de R$ 1,311910794 por PN, em duas parcelas de R$ 0,655955397; detentores em 29/09/2023, ex em "
                     "02/10/2023 (pregão de saída da janela)", ["1145657", "1145112"])],
         achado="Aviso de 25/09/2023: JCP total de R$ 1,311910794 por PN em duas parcelas. A B3 tem os dois registros, mas a série somou uma parcela "
                "(R$ 0,655955); o Yahoo omitiu o JCP. Nenhuma das duas confere: reconstrução documental. O ex cai no próprio pregão de saída, "
                "e o detentor na data com recebe o JCP."),
    # ---------------- E03-V01 a V03: marca ex na COTAHIST sem registro na B3 ----------------
    dict(chave=("BR_CVM_004030", "2018-06-30"), id="E03b-06", pendencia="E03-V01", decisao="manter",
         proventos=[],
         documentos_extra=["638721", "638790", "639318", "639534"],
         achado="Aviso de 17/08/2018 (entregue em 21/08): dividendo extraordinário de R$ 0,644874008 por ação, ex em 23/08/2018 (marca ED da "
                "COTAHIST). Fato relevante de 28/08: bloqueio judicial da distribuição. Fato relevante de 29/08/2018: o Conselho CANCELOU o "
                "dividendo. Nenhum valor foi pago aos detentores da data com; a ausência de registro na B3 e a omissão do Yahoo estão certas. "
                "O retorno Yahoo (19,6658 %) é igual ao bruto da COTAHIST (9,31 / 7,78 - 1)."),
    dict(chave=("BR_CVM_005770", "2020-12-31"), id="E03b-07", pendencia="E03-V02", decisao="documental",
         proventos=[("2021-01-07", 0.20095250, "JCP de R$ 0,20095250 por ON (R$ 0,22104781 por PN), posição final de 06/01/2021, ex em 07/01/2021",
                     ["819775", "819772"])],
         achado="Fato relevante e ata do CA de 30/12/2020: JCP de R$ 0,20095250 por ON com base na posição de 06/01/2021 (marca EJ em 07/01). Sem "
                "registro na B3 e omitido pelo Yahoo: reconstrução documental."),
    dict(chave=("BR_CVM_019623", "2022-09-30"), id="E03b-08", pendencia="E03-V03", decisao="documental",
         proventos=[("2022-12-27", 0.09695042045, "JCP de R$ 0,09695042045 por ação (retificado em 26/12/2022 de R$ 0,09687061422 pela variação "
                     "das ações em tesouraria), record date 26/12/2022, ex em 27/12/2022", ["1044523", "1043041", "1043040"])],
         achado="Avisos de 20/12 e 26/12/2022: JCP de R$ 0,09695042045 por ação, ex em 27/12/2022 (marca EJ). Sem registro na B3 e omitido pelo "
                "Yahoo: reconstrução documental."),
    # ---------------- E03-17b: omissões parciais >= 1 pp ou sem B3 comparável ----------------
    dict(chave=("BR_CVM_019879", "2011-09-30"), id="E03b-09", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2011-12-19", 1.0054, "dividendo de R$ 0,5800 + JCP de R$ 0,4254 por ação, data base 16/12/2011, ex em 19/12/2011",
                     ["314785", "315590"])],
         achado="Aviso de 16/12/2011: R$ 1,0054 por ação; a B3 confere. O Yahoo aplica cerca de R$ 0,74."),
    dict(chave=("BR_CVM_021091", "2011-12-31"), id="E03b-10", pendencia="E03-17b", decisao="remetida_E10",
         proventos=[("2012-02-17", 0.008296, "JCP complementar de R$ 0,008296 por ação (bruto; líquido R$ 0,0070516), posição de 16/02/2012",
                     ["321105", "321118"])],
         achado="Fato relevante de 16/02/2012: JCP complementar bruto de R$ 0,008296 = B3; o Yahoo aplica o líquido (R$ 0,00705). A janela tem "
                "subscrição (marcas ES em 09/02 e JS em 17/02/2012, debêntures conversíveis) e quebra a série B3: é do E10."),
    dict(chave=("BR_CVM_020010", "2011-12-31"), id="E03b-11", pendencia="E03-17b", decisao="documental",
         proventos=[("2012-03-20", 0.46, "dividendo de R$ 0,46 por ação aprovado na AGO de 19/03/2012, pago em até 3 parcelas, ex em 20/03/2012",
                     ["325694", "322339"])],
         achado="Ata da AGO/E de 19/03/2012: R$ 0,46 por ação, ex em 20/03/2012, em até três parcelas. A B3 registra três parcelas de R$ 0,153333 "
                "(= 0,46) e a série somou duas (R$ 0,306667); o Yahoo aplica uma (R$ 0,152). Nenhuma confere: reconstrução documental."),
    dict(chave=("BR_CVM_019550", "2011-12-31"), id="E03b-12", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2012-02-27", 1.14634460, "dividendo de R$ 1,09117684 + JCP de R$ 0,05516776 por ação, registrados em 24/02/2012, ex em "
                     "27/02/2012", ["321033"])],
         achado="Ata do CA de 15/02/2012: R$ 1,14634460 por ação; a B3 confere. O Yahoo aplica cerca da metade (R$ 0,573)."),
    dict(chave=("BR_CVM_017329", "2012-03-31"), id="E03b-13", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2012-04-16", 0.792566942, "dividendos complementares de 2011, R$ 0,792566942 por ação, ex em 16/04/2012 (pagos em duas "
                     "parcelas iguais)", ["325301", "331354", "332382"])],
         achado="Aviso de 21/03/2012 (Tractebel, hoje Engie): R$ 0,792566942 por ação, ex em 16/04/2012; a B3 confere. O Yahoo aplica cerca de "
                "metade (R$ 0,393, uma das duas parcelas de pagamento)."),
    dict(chave=("BR_CVM_017671", "2012-03-31"), id="E03b-14", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2012-04-12", 1.630092805829, "dividendos de R$ 1,630092805829 por ON aprovados na AGO de 11/04/2012 (posição do dia da AGO; "
                     "primeira parcela de pagamento R$ 0,897706451061)", ["330390", "330779"])],
         achado="Ata da AGO de 11/04/2012: R$ 1,630092805829 por ON, ex no dia seguinte; a B3 confere. O Yahoo aplica cerca de R$ 0,73 (a segunda "
                "parcela de pagamento)."),
    dict(chave=("BR_CVM_002453", "2012-09-30"), id="E03b-15", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2012-12-26", 3.870265973, "dividendos extraordinários de R$ 1,876492593 + JCP de R$ 1,993773380 por ação, titulares em "
                     "21/12/2012, ex em 26/12/2012", ["361780", "361776"])],
         achado="Aviso de 20/12/2012: R$ 3,870265973 por ação; os cinco registros da B3 somam o mesmo valor. O Yahoo aplica cerca de R$ 1,66 e tem "
                "um fator sem evento em 17/12/2012 e uma barra errada em 21/12/2012."),
    dict(chave=("BR_CVM_008575", "2012-09-30"), id="E03b-16", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2012-12-05", 0.74153025094, "JCP de R$ 0,1376665207 + dividendos de R$ 0,60386373024 por ON, posição de 04/12/2012, ex em "
                     "05/12/2012", ["359339", "360747"]),
                    ("2013-01-02", 0.0603115287, "JCP de R$ 0,0603115287 por ON, posição de 28/12/2012, ex em 02/01/2013 (pregão de saída)",
                     ["362144"])],
         achado="Avisos de 04/12 e 28/12/2012 conferem com a B3. O Yahoo aplica só R$ 0,275 em 05/12 e acerta o JCP de 02/01/2013."),
    dict(chave=("BR_CVM_004170", "2012-09-30"), id="E03b-17", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2012-10-17", 1.186523412, "JCP de R$ 0,525868977 + dividendos de R$ 0,660654435 por ação, record date 16/10/2012, ex em "
                     "17/10/2012", ["354240", "354239"])],
         achado="Fato relevante de 16/10/2012: R$ 1,186523412 por ação; a B3 confere. O Yahoo aplica só o dividendo (R$ 0,6605)."),
    dict(chave=("BR_CVM_019550", "2012-12-31"), id="E03b-18", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2013-02-18", 1.144531059, "dividendo de R$ 1,093676289 + JCP de R$ 0,050854770 por ação, registrados em 15/02/2013, ex em "
                     "18/02/2013", ["365380"])],
         achado="Ata do CA de 06/02/2013 confere com a B3. O Yahoo aplica cerca de metade e tem o fechamento de saída diferente da COTAHIST "
                "(R$ 48,15 contra R$ 48,30 em 01/04/2013)."),
    dict(chave=("BR_CVM_002453", "2013-03-31"), id="E03b-19", pendencia="E03-17b", decisao="documental",
         proventos=[("2013-05-02", 1.428605477, "dividendos de 2012, R$ 1,428605477 por ação, detentores em 30/04/2013, ex no pregão seguinte à "
                     "AGO (02/05/2013)", ["378480", "374856", "383359"])],
         acoes=[("2013-05-02", 0.12854843355, "mesmo", "bonificação de 12,854843355 % em ações da mesma espécie, detentores em 30/04/2013; as "
                 "ações bonificadas não têm direito aos dividendos de 2012", ["378480", "383359"])],
         achado="Aviso de 30/04/2013 e ata da AGO/E: dividendos de R$ 1,428605477 por ação e bonificação de 12,854843355 %, ambos com ex em "
                "02/05/2013 (marca EDB). A B3 confere no dividendo, mas a bonificação não está registrada e a série quebra; o Yahoo trata a "
                "bonificação e aplica só parte do dividendo. Reconstrução documental com a bonificação."),
    dict(chave=("BR_CVM_004030", "2013-03-31"), id="E03b-20", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2013-04-02", 0.384095, "JCP bruto de R$ 0,384095 por ação (líquido R$ 0,326481), posição de 01/04/2013, ex em 02/04/2013",
                     ["373198", "373196"])],
         achado="Aviso de 01/04/2013 confere com a B3. O Yahoo aplica R$ 0,084 e tem barras diferentes da COTAHIST nas duas pontas."),
    dict(chave=("BR_CVM_020370", "2013-03-31"), id="E03b-21", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2013-04-23", 0.310869258, "JCP de R$ 0,212443305 + dividendos de R$ 0,033661524 + R$ 0,064764429 por ação, ex em 23/04/2013",
                     ["376994", "376705", "379328"])],
         achado="Aviso de 22/04/2013 (entregue em 24/04) confere com os três registros da B3. O Yahoo aplica só os dividendos (R$ 0,098)."),
    dict(chave=("BR_CVM_005258", "2013-03-31"), id="E03b-22", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2013-06-24", 0.048428202, "JCP bruto de R$ 0,048428202 por ação, posição de 21/06/2013, ex em 24/06/2013", ["385433"])],
         achado="Aviso de 21/06/2013 confere com a B3 (bruto); o Yahoo aplica o líquido (R$ 0,041), diferença de só 0,04 pp. A diferença de "
                "1,09 pp da janela vem das barras do Yahoo, que não acompanham a COTAHIST (razão Yahoo/COTAHIST varia de 0,1859 a 0,1902 na "
                "janela, saída R$ 21,30 na COTAHIST): a correção é principalmente de preço, com o provento conferido."),
    dict(chave=("BR_CVM_004170", "2013-03-31"), id="E03b-23", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2013-04-17", 0.864045420, "JCP de R$ 0,710437345 + dividendos de R$ 0,153608075 por ação, ex em 17/04/2013", ["376030", "373205"])],
         achado="Fato relevante de 16/04/2013 confere com a B3. O Yahoo aplica só o dividendo e tem a entrada diferente da COTAHIST (R$ 34,00 "
                "contra R$ 33,94 em 01/04/2013)."),
    dict(chave=("BR_CVM_004030", "2013-06-30"), id="E03b-24", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2013-08-08", 0.20576553, "dividendos intermediários de R$ 0,14403587 + JCP de R$ 0,06172966 por ação, ex em 08/08/2013",
                     ["389599", "389593"])],
         achado="Aviso de 07/08/2013 confere com a B3. O Yahoo aplica cerca de R$ 0,149 e tem a entrada diferente da COTAHIST (R$ 6,07 contra "
                "R$ 6,05 em 01/07/2013)."),
    dict(chave=("BR_CVM_002453", "2013-09-30"), id="E03b-25", pendencia="E03-17b", decisao="documental",
         proventos=[("2013-12-06", 0.554058049, "JCP de R$ 0,554058049 por ação, detentores em 05/12/2013, ex em 06/12/2013", ["403224"])],
         acoes=[("2013-12-27", 0.30765323033, "CMIG4", "bonificação de 30,765323033 % em ações novas, todas preferenciais (CMIG4), a todos os "
                 "acionistas detentores em 26/12/2013 (AGE de 26/12/2013), ex no pregão seguinte; creditadas em 03/01/2014",
                 ["404201", "420841"])],
         achado="Aviso de 05/12/2013: JCP de R$ 0,554058049 (a B3 confere; o Yahoo aplica cerca de R$ 0,435). Aviso de 10/12/2013: bonificação de "
                "30,765323033 % em ações PN para todos os acionistas, ex em 27/12/2013 (marca EB); o aviso de 23/04/2014 confirma a "
                "bonificação autorizada pela AGE de 26/12/2013. O detentor de CMIG3 recebe CMIG4: a B3 não registra o evento (quebra) e o Yahoo "
                "não o trata (queda de 22,5 % no ex). É uma distribuição de outro ativo sem fator, do tipo do E02, que o E02 não pegou. "
                "Reconstrução documental com o fechamento da CMIG4 na saída."),
    dict(chave=("BR_CVM_019550", "2013-12-31"), id="E03b-26", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2014-02-20", 1.156749343, "dividendo de R$ 1,104579049 + JCP de R$ 0,052170294 por ação, registrados em 19/02/2014, ex em "
                     "20/02/2014", ["410443"])],
         achado="Ata do CA de 12/02/2014 confere com a B3. O Yahoo aplica cerca de metade e tem a barra da véspera do ex errada (R$ 34,50 contra "
                "R$ 35,59)."),
    dict(chave=("BR_CVM_023264", "2014-03-31"), id="E03b-27", pendencia="E03-17b", decisao="remetida_E10",
         proventos=[("2014-04-03", 0.13, "dividendos de R$ 0,06 + R$ 0,07 por ação, posição de 02/04/2014, ex em 03/04/2014", ["415695"])],
         achado="Aviso de 25/03/2014: R$ 0,13 por ação = B3; o Yahoo aplica só R$ 0,06. A janela tem subscrição (marca ES em 29/04/2014) e quebra a "
                "série B3: é do E10."),
    dict(chave=("BR_CVM_002453", "2014-03-31"), id="E03b-28", pendencia="E03-17b", decisao="documental",
         proventos=[("2014-05-02", 0.892052774, "dividendos de 2013 de R$ 0,892052774 por ação (pagos em duas parcelas), detentores em 30/04/2014, "
                     "ex a partir de 01/05/2014 (feriado; primeiro pregão 02/05)", ["422908", "420841"]),
                    ("2014-06-30", 1.354228576, "dividendos extraordinários de R$ 1,354228576 por ação (parcelas de R$ 0,874208588 e "
                     "R$ 0,480019988), titulares em 27/06/2014, ex em 30/06/2014 (pregão de saída)", ["430664"])],
         achado="Avisos de 23/04 e 30/04/2014: R$ 0,892052774 em 02/05 (a B3 registra duas parcelas de R$ 0,446026387 e a série somou uma; o "
                "Yahoo acerta). Aviso de 27/06/2014: R$ 1,354228576 em 30/06 (a B3 acerta; o Yahoo aplica cerca de R$ 0,52). Cada fonte erra um "
                "dos dois: reconstrução documental."),
    dict(chave=("BR_CVM_019879", "2014-03-31"), id="E03b-29", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2014-04-25", 1.789, "dividendo de R$ 1,789 por ação, ex em 25/04/2014", ["421121", "421063"])],
         achado="Aviso de 24/04/2014 confere com a B3. O Yahoo aplica cerca de R$ 1,34 e tem a barra da véspera errada."),
    dict(chave=("BR_CVM_019550", "2014-12-31"), id="E03b-30", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2015-02-19", 1.044130668, "dividendo de R$ 0,996913312 + JCP de R$ 0,047217356 por ação, registrados em 18/02/2015, ex em "
                     "19/02/2015", ["455694"])],
         achado="Ata do CA de 11/02/2015 confere com a B3. O Yahoo aplica cerca de metade."),
    dict(chave=("BR_CVM_017671", "2014-12-31"), id="E03b-31", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2015-02-11", 2.296522661346, "dividendos de R$ 2,296522661346 por ON, posição de 10/02/2015, ex no dia seguinte",
                     ["453798", "453797"])],
         achado="Aviso e ata do CA de 30/01/2015 conferem com a B3. O Yahoo aplica cerca de R$ 1,58."),
    dict(chave=("BR_CVM_020770", "2015-03-31"), id="E03b-32", pendencia="E03-17b", decisao="documental",
         proventos=[("2015-05-04", 1.108556557, "dividendos de 2014, R$ 1,108556557 por ação (sobre 146.724.120 ações, antes da bonificação), "
                     "aprovados na AGO de 30/04/2015", ["468533", "467654"])],
         acoes=[("2015-05-04", 0.070433859136, "mesmo", "bonificação de 7,0433859136 ações novas para cada 100, data base 30/04/2015, ex em "
                 "04/05/2015; as bonificadas só têm direito aos dividendos declarados a partir de 04/05/2015", ["468445"])],
         achado="Aviso e fato relevante de 30/04/2015: dividendos de R$ 1,108556557 e bonificação de 7,0433859136 %, ex em 04/05/2015 (marca EDB). "
                "A B3 confere no dividendo, mas não registra a bonificação (quebra); o Yahoo não acompanha a COTAHIST na janela. Reconstrução "
                "documental com a bonificação."),
    dict(chave=("BR_CVM_008575", "2015-03-31"), id="E03b-33", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2015-04-30", 0.4936983264, "dividendos complementares de R$ 0,3594584889 + JCP de R$ 0,1342398375 por ON, posição de "
                     "29/04/2015, ex em 30/04/2015", ["467314", "467284", "467244"])],
         achado="Aviso de 29/04/2015 confere com a B3. O Yahoo aplica só o JCP."),
    dict(chave=("BR_CVM_019879", "2015-03-31"), id="E03b-34", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2015-04-13", 0.7719, "dividendo de R$ 157.422.432,59, R$ 0,7719 por ação (0,7719283 sobre 203.934.060 ações), acionistas na "
                     "data da AGO de 10/04/2015, ex no pregão seguinte", ["464698", "463714"])],
         achado="Ata da AGO/E de 10/04/2015 confere com a B3 (R$ 0,771928). O Yahoo aplica cerca de R$ 0,57."),
    dict(chave=("BR_CVM_020257", "2015-09-30"), id="E03b-35", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2015-12-21", 0.5578880856, "por unit TAEE11: dividendos intercalares de R$ 0,3200055492 + JCP de R$ 0,2378825364, posição "
                     "de 18/12/2015, ex em 21/12/2015", ["495872", "495839"])],
         achado="Aviso de 18/12/2015 confere com a B3 (por unit). O Yahoo aplica só os dividendos."),
    dict(chave=("BR_CVM_009393", "2016-03-31"), id="E03b-36", pendencia="E03-17b", decisao="documental",
         proventos=[("2016-05-02", 0.07578245451, "dividendo mínimo obrigatório de 2015, R$ 0,07578245451 por ON (R$ 24.186.155,04), inscritos em "
                     "29/04/2016, ex em 02/05/2016", ["518224", "513568", "513635"])],
         achado="Avisos de 29/04 e 23/05/2016: R$ 0,07578245451 por ação, ex em 02/05/2016. A B3 registra R$ 0,086539774 (não explicado: "
                "equivaleria a 279,5 milhões de ações contra 319,15 milhões do aviso) e o Yahoo aplica cerca de R$ 0,0646. Nenhuma confere: "
                "reconstrução documental com o valor declarado."),
    dict(chave=("BR_CVM_019615", "2018-03-31"), id="E03b-37", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2018-05-04", 0.497572492, "JCP de R$ 0,432295823 + dividendo complementar de R$ 0,065276669 por ação, corte em 03/05/2018, ex "
                     "em 04/05/2018", ["612020"]),
                    ("2018-05-08", 0.301712708, "dividendo antecipado de R$ 0,301712708 por ação, corte em 07/05/2018, ex em 08/05/2018", ["613600"])],
         acoes=[("2018-06-01", 2.0, "mesmo", "desdobramento de 1 ação em 3 (2 novas por ação), inscritos em 30/05/2018, ex em 01/06/2018",
                 ["612043"])],
         achado="Avisos de 23/04 e 26/04/2018 conferem com a B3; o desdobramento de 1 para 3 do fato relevante de 23/04/2018 é o da série B3 "
                "(razão 3 em 01/06/2018). O Yahoo aplica só R$ 0,13 em 04/05."),
    dict(chave=("BR_CVM_023825", "2019-06-30"), id="E03b-38", pendencia="E03-17b", decisao="b3_series",
         proventos=[("2019-09-30", 0.067174994, "JCP de R$ 0,067174994 por ação (valor final retificado em 07/10/2019; R$ 0,076203297 em 28/06 e "
                     "R$ 0,067176371 em 01/10/2019), posição de 27/09/2019, ex em 30/09/2019 (pregão de saída)",
                     ["714856", "713509", "713507", "698162"])],
         achado="O JCP de 30/09/2019 confere com a B3 (R$ 0,067175) e o Yahoo o reflete quase todo (R$ 0,0656; 0,01 pp). A diferença de -1,11 pp "
                "não é provento: o Yahoo aplica um fator de 1,075 % em 15/07/2019 (razão Yahoo/COTAHIST de 0,9894 para 1,0) sem evento na B3 nem "
                "marca na COTAHIST (houve oferta restrita de ações em julho, sem direito negociável). A correção é do fator do Yahoo; a série B3 "
                "está certa."),
    dict(chave=("BR_CVM_003190", "2025-09-30"), id="E03b-39", pendencia="E03-17b", decisao="remetida_E10",
         proventos=[("2025-11-12", 0.07581776, "dividendo de R$ 0,07581776 por ação, posição de 11/11/2025, ex em 12/11/2025", ["1441171", "1441159"])],
         achado="Aviso de 06/11/2025: R$ 0,07581776 = B3; o Yahoo aplica quase o mesmo (diferença de 0,04 pp). A janela tem subscrição (marca ES em "
                "22/12/2025) e quebra a série B3: é do E10."),
    dict(chave=("BR_CVM_011762", "2025-09-30"), id="E03b-40", pendencia="E03-17b", decisao="remetida_E10",
         proventos=[("2025-10-21", 0.125, "dividendo intercalar de R$ 0,125 por ação, corte em 20/10/2025", ["1413734", "1434244"]),
                    ("2025-11-05", 2.20, "dividendo de R$ 2,20 por ação, ex em 05/11/2025, mesmo dia do ex-direito de subscrição", ["1437759", "1439786"]),
                    ("2025-11-18", 0.125, "dividendo intercalar de R$ 0,125 por ação, corte em 17/11/2025", ["1413734"]),
                    ("2025-11-28", 0.125, "dividendo intercalar de R$ 0,125 por ação, corte retificado para 27/11/2025", ["1437759"])],
         achado="Avisos de 14/08, 21/10, 30/10 e 05/11/2025 conferem com a B3 (o de 23/12, R$ 0,65, não foi lido aqui). O Yahoo aplica quase todo "
                "o dividendo de 21/10 (diferença de 0,003 pp). A janela tem aumento de capital com direito de subscrição (ex em 05/11/2025) e quebra "
                "a série B3: é do E10."),
]
