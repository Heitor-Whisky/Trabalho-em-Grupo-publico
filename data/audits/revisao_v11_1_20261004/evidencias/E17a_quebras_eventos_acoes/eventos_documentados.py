"""E17a: eventos em ações documentados por janela (lidos nos textos de textos/, extraídos dos documentos do RAD/CVM em fontes/).

Uma entrada por janela do grupo "acoes" da triagem v11.1 (74; IFCM3 2025-09-30 fica com o tema E17c). Campos:
  - evento: descrição curta do evento na data da quebra;
  - eventos: [(data ex, razão)] dos eventos em ações SEM registro na B3 nas quebras da janela; razão = ações depois do evento por
    ação antes (bonificação de 30% -> 1,30; desdobramento 1:8 -> 8; grupamento 10:1 -> 0,1);
  - remanescentes: datas de quebra sem evento novo (a marca B/G do evento anterior continua no pregão de um provento em dinheiro);
    o evento anterior é o que a B3 registrou (share_ratio da série) e o documento confere a razão;
  - docs: protocolos IPE (o primeiro é o documento primário do evento);
  - trechos: (trecho literal, protocolo) que a execução confere no texto extraído (espaços normalizados); falha se faltar;
  - proventos_doc: {data ex: (valor por ação, protocolo, trecho)} quando o documento corrige o valor do provento da série B3;
  - decisao/rotulo/motivo: só nas janelas com diferença acima de 1 pp (diagnóstico em decidir.py).
"""

E = {}


def J(cid, fd, evento, eventos=(), docs=(), trechos=(), **extra):
    E[(cid, fd)] = dict(evento=evento, eventos=list(eventos), docs=list(docs), trechos=list(trechos), **extra)


# ------------------------------------------------------------------------------------------------ bonificações (B)
J("BR_CVM_002453", "2020-06-30", "bonificação de 4,113103206% em ações da mesma espécie (AGO/E de 31/07/2020); dividendo de 2019 no mesmo ex",
  [("2020-08-03", 1.04113103206)], ["780554", "780192"],
  [("uma bonificação de 4,113103206%, em ações novas, da mesma espécie das antigas", "780554"),
   ("à bonificação a partir do dia 03-08- 2020", "780554"), ("R$0,24974833850 por ação", "780554")])
J("BR_CVM_002453", "2021-03-31", "bonificação de 11,496899948% em ações da mesma espécie (AGO/E de 30/04/2021); dividendo de 2020 no mesmo ex",
  [("2021-05-03", 1.11496899948)], ["861099", "860650"],
  [("uma bonificação de 11,496899948%, em ações novas, da mesma espécie das antigas", "861099"),
   ("à bonificação a partir do dia 03-05- 2021", "861099"), ("0,61169613494 por ação ordinária/preferencial", "861099")],
  proventos_doc={"2021-05-03": (0.61169613494, "861099", "dividendos de 2020 de R$ 0,61169613494 por ação, ex em 03/05/2021; a série B3 soma R$ 0,30584806747 (metade)")})
J("BR_CVM_002453", "2022-03-31", "bonificação de 29,999999976% em ações da mesma espécie (AGO/E de 29/04/2022); dividendo de 2021 no mesmo ex",
  [("2022-05-02", 1.29999999976)], ["973994", "991062"],
  [("uma bonificação de 29,999999976%, em ações novas, da mesma espécie das antigas", "973994"),
   ("à bonificação a partir do dia 02-05- 2022", "973994"), ("0,59741792736 por ação ordinária/preferencial", "973994"),
   ("não terão direito aos dividendos deliberados para o exercício social de 2021", "973994"),
   ("Valor bruto por ação: R$0,160416299 por ação", "991062"), ("Data “ex-direitos”: 27-06-2022", "991062")],
  proventos_doc={"2022-05-02": (0.59741792736, "973994", "dividendos de 2021 de R$ 0,59741792736 por ação, ex em 02/05/2022; a série B3 soma R$ 0,29870896368 (metade)"),
                 "2022-06-27": (0.160416299, "991062", "JCP de R$ 0,160416299 por ação (já bonificada), ex em 27/06/2022, em 2 parcelas; a série B3 soma R$ 0,080208 (metade)")},
  decisao="documental", rotulo="corrigido_documental",
  motivo="Dia e causa: 02/05/2022, ex da bonificação e do dividendo. O fator de ações do Yahoo (1,30) confere com o aviso; o fator de "
         "provento do Yahoo (1,088272) equivale a R$ 1,5533 por ação antiga = 2 x R$ 0,59741792736 x 1,3, isto é, o Yahoo conta o dividendo "
         "duas vezes e por ação já bonificada. O aviso dá R$ 0,59741792736 por ação antiga, sem direito das bonificadas; a série B3 soma "
         "metade (R$ 0,2987). No JCP de 27/06/2022 (R$ 0,160416299 por ação, aviso de 15/06/2022) o Yahoo confere e a série B3 soma metade. "
         "Fator de provento do Yahoo errado em 02/05/2022: reconstrução documental com a bonificação e os proventos dos avisos.")
J("BR_CVM_003980", "2022-12-31", "bonificação de 5% (1 ação nova para cada 20), ex em 22/03/2023",
  [("2023-03-22", 1.05)], ["1066810", "1066809", "1066808"],
  [("na proporção de 1 (uma) ação nova para cada 20 (vinte) ações da mesma espécie que possuírem na posição acionária final do dia 21/03/2023", "1066810"),
   ("à bonificação, a partir de 22/03/2023, inclusive", "1066808")])
J("BR_CVM_005258", "2023-03-31", "bonificação de 4% (1 ação nova para cada 25), ex em 22/05/2023 (fato relevante retificado)",
  [("2023-05-22", 1.04)], ["1089019", "1087862", "1087820"],
  [("1 (uma) ação nova para cada 25 (vinte e cinco) ações de emissão da Companhia em circulação", "1089019"),
   ("As ações da Companhia serão negociadas ex-direitos a partir do dia 22 de maio de 2023", "1089019")])
J("BR_CVM_005410", "2014-03-31", "bonificação de 30% (3 ações novas para cada 10), ex em 24/04/2014",
  [("2014-04-24", 1.30)], ["420852", "411603"],
  [("com bonificação de 30% das ações (três novas ações, da mesma espécie, para cada 10 ações possuídas)", "420852"),
   ("A partir de 24 de abril de 2014, as ações passarão a ser negociadas ex- bonificação", "420852")])
J("BR_CVM_007510", "2020-09-30", "bonificação de 1 ação nova para cada 6, ex em 29/10/2020",
  [("2020-10-29", 7 / 6)], ["804692", "803445", "804689"],
  [("na proporção de 1 (uma) nova ação para cada 6 (seis) ações existentes", "804692"), ("a partir de 29 de outubro de 2020 as ações passarão a", "804692")])
J("BR_CVM_007510", "2023-03-31", "bonificação de 1 ação nova para cada 10, ex em 04/04/2023",
  [("2023-04-04", 1.10)], ["1053681", "1078577"],
  [("1 ação para cada 10 (dez) ações existentes", "1053681"), ("a partir de 04 de abril de 2023 as ações passarão", "1053681"),
   ("Desde 04 de abril de 2023, as ações passaram a", "1078577")])
J("BR_CVM_008133", "2017-03-31", "bonificação de 10% (1 ação nova para cada 10), ex em 04/05/2017",
  [("2017-05-04", 1.10)], ["562217", "547585"],
  [("sendo 1 (uma) nova ação ordinária para cada 10 (dez) ações ordinárias", "562217"), ("à bonificação, a partir do dia 04/05/2017", "562217")])
J("BR_CVM_008133", "2019-03-31", "bonificação de 10% (1 ação nova para cada 10), ex em 02/05/2019",
  [("2019-05-02", 1.10)], ["684705", "664003"],
  [("sendo 1 (uma) nova ação ordinária para cada 10 (dez) ações ordinárias", "684705"), ("à bonificação, a partir do dia 02/05/2019", "684705")])
J("BR_CVM_008133", "2021-09-30", "bonificação de 10% (1 ação nova para cada 10), ex em 05/11/2021",
  [("2021-11-05", 1.10)], ["913176", "892812"],
  [("a bonificação de ações ocorrerá na razão de 10% (dez por cento)", "913176"), ("à bonificação, a partir do dia 05/11/2021", "913176")])
J("BR_CVM_008451", "2013-06-30", "bonificação de 100% (1 ação nova para cada ação), ex em 06/08/2013",
  [("2013-08-06", 2.0)], ["389089", "389088"],
  [("na proporção de uma nova ação para cada ação ordinária ou preferencial em circulação", "389089"),
   ("ex-bonificação a partir de 06.08.2013, inclusive", "389089")])
J("BR_CVM_008451", "2023-12-31", "bonificação de 20% (2 ações novas para cada 10), ex em 08/03/2024",
  [("2024-03-08", 1.20)], ["1197786", "1201647", "1197788"],
  [("na proporção de duas novas ações para cada 10 ações ordinárias ou preferenciais em circulação, detidas pelos acionistas em 07.03.2024", "1197786"),
   ("As negociações com ações da Companhia serão realizadas ex-bonificação a partir de 08.03.2024, inclusive", "1197786"),
   ("bonificação de 20% (2 novas ações para cada 10 ações detidas)", "1197788")])
J("BR_CVM_011592", "2018-09-30", "bonificação de 1 ação nova para cada 11 da mesma espécie, ex em 21/12/2018",
  [("2018-12-21", 12 / 11)], ["657815", "657773"],
  [("na proporção de 1 (uma) nova ação de cada espécie ou classe para cada 11 (onze) ações detidas da mesma espécie ou classe", "657815"),
   ("A partir de 21 de dezembro de 2018, as ações passarão a ser negociadas", "657815")])
J("BR_CVM_011592", "2019-03-31", "bonificação de 1 ação nova para cada 6 da mesma espécie, ex em 19/06/2019",
  [("2019-06-19", 7 / 6)], ["696480", "696479"],
  [("na proporção de 1 (uma) nova ação de cada espécie para cada 6 (seis) ações detidas da mesma espécie", "696480"),
   ("A partir de 19 de junho de 2019, as ações de emissão da Companhia passarão a ser negociadas", "696480")])
J("BR_CVM_011592", "2022-03-31", "bonificação de 10% (1 ação nova para cada 10 da mesma espécie), ex em 22/04/2022; dividendo no mesmo ex",
  [("2022-04-22", 1.10)], ["968830"],
  [("na proporção de 1 (uma) nova ação de cada espécie para cada 10 (dez) ações detidas da mesma espécie", "968830"),
   ("A partir de 22 de abril de 2022, as ações de emissão da Companhia passarão a ser negociadas", "968830")])
J("BR_CVM_012653", "2024-03-31", "bonificação de 10% (1 ação nova para cada 10 da mesma espécie), ex em 07/05/2024",
  [("2024-05-07", 1.10)], ["1222602", "1204639"],
  [("na proporção de 1 (uma) nova ação de cada espécie para cada 10 (dez) ações da mesma espécie detidas pelo acionista", "1222602"),
   ("a partir do dia seguinte, 7 de maio de 2024", "1222602")])
J("BR_CVM_014664", "2021-03-31", "bonificação de 100% (1 ação nova para cada ação), ex em 16/04/2021; em 22/04/2021 a marca B continua no ex do dividendo complementar (sem evento novo)",
  [("2021-04-16", 2.0)], ["854240", "854463"],
  [("1 (uma) nova ação para cada ação da mesma espécie que forem titulares na data de realização desta AGOE", "854240"),
   ("passando a ser negociada ex-bonificação a partir de 16/04/2021", "854240"), ("R$ 0,038403561 por ação preferencial", "854463")],
  remanescentes=["2021-04-22"])
J("BR_CVM_017329", "2018-09-30", "bonificação de 25% (1 ação nova para cada 4), ex em 12/12/2018",
  [("2018-12-12", 1.25)], ["655049", "648239", "648580", "657441"],
  [("na proporção de 1 (uma) nova ação para cada 4 (quatro) ações ordinárias de sua titularidade", "655049"),
   ("à bonificação a partir de 12 de dezembro de 2018", "655049"),
   ("correspondentes a R$ 1,0000000000 por ação", "648580"),
   ("As ações da Companhia serão negociadas ex-dividendos intermediários a partir de 13 de novembro de 2018", "648580"),
   ("correspondentes a R$ 0,4865626949 por ação", "657441"), ("passando de 4 de janeiro de 2019 para 27 de dezembro de 2018", "657441")],
  decisao="documental", rotulo="corrigido_documental",
  motivo="Dia e causa: 13/11/2018, ex dos dividendos intermediários. O aviso de 01/11/2018 dá R$ 1,0000000000 por ação, valor que a B3 "
         "registra; o fator de provento do Yahoo (1,050347) equivale a cerca de R$ 1,98 por ação. A bonificação de 25% de 12/12/2018 confere "
         "nas duas fontes (fator do Yahoo 1,25) e o JCP de 27/12/2018 (R$ 0,4865626949 por ação já bonificada) confere com a B3 (Yahoo "
         "R$ 0,4828). Fator de provento do Yahoo errado: reconstrução documental.")
J("BR_CVM_018660", "2015-03-31", "bonificação de 3,194510783% (0,03194510783 ação nova por ação), ex em 30/04/2015",
  [("2015-04-30", 1.03194510783)], ["467227", "467041"],
  [("na proporção de 0,03194510783 nova ação, da mesma espécie, para cada ação possuída", "467227"),
   ("a partir de 30 de abril de 2015, inclusive, as ações serão negociadas", "467041")],
  decisao="documental", rotulo="corrigido_documental",
  motivo="Dia e causa: 30/04/2015, ex da bonificação. O Yahoo não aplica a bonificação de 3,194510783%: k = COTAHIST / fechamento do Yahoo "
         "fica em 1,025076 antes e depois do ex (fator de ações do Yahoo de 0,9985 pela mediana de k). Além disso, as barras do Yahoo da "
         "janela desviam da COTAHIST em até 2% em vários pregões (preço repetido ou fora do fechamento oficial), inclusive nas pontas "
         "(entrada +0,39%, saída -0,52% em log). Fator do Yahoo omitido: reconstrução documental pelas pontas oficiais e a razão do aviso.")
J("BR_CVM_019739", "2013-03-31", "bonificação de 5% (1 ação nova para cada 20), ex em 02/05/2013",
  [("2013-05-02", 1.05)], ["370576", "381626"],
  [("na proporção de 1 (uma) nova ação para cada lote de 20 ações", "370576"), ("à bonificação, a partir de 2 de maio de 2013", "370576"),
   ("na proporção de 1 (uma) nova ação para cada lote de 20 ações existentes", "381626")])
J("BR_CVM_019739", "2017-03-31", "bonificação de 5% (1 ação nova para cada 20), ex em 03/05/2017",
  [("2017-05-03", 1.05)], ["559248", "563154", "546612"],
  [("na proporção de 1 (uma) nova ação, para cada lote de 20 (vinte) ações existentes", "559248"),
   ("A partir de 3 de maio de 2017, as ações passaram a ser negociadas", "563154")])
J("BR_CVM_019739", "2019-09-30", "bonificação de 5% (1 ação nova para cada 20), ex em 23/12/2019",
  [("2019-12-23", 1.05)], ["726157", "728093"],
  [("Bonificação em Ações à razão de 5% (cinco por cento)", "726157"),
   ("a partir de 23 de dezembro de 2019 as ações passarão a ser negociadas ex-bonificação", "726157")])
J("BR_CVM_020125", "2022-03-31", "desdobramento com 1 ação nova para cada 10 (razão 1,1), ex em 05/04/2022",
  [("2022-04-05", 1.10)], ["963786", "946580"],
  [("serão desdobradas na proporção de 1 ação para cada 10 ações de titularidade de emissão da Companhia", "963786"),
   ("a partir de 05 de abril de 2022 (inclusive), as ações da Companhia passarão a ser negociadas ex-direito ao desdobramento", "963786")])
J("BR_CVM_020745", "2021-09-30", "bonificação de 10% (1 ação nova para cada 10), ex em 03/01/2022",
  [("2022-01-03", 1.10)], ["929839", "929829"],
  [("correspondendo 1 (uma) nova ação para cada 10 (dez) ações ordinárias detidas na data-base", "929839"),
   ("à bonificação, a partir do dia 03/01/2022", "929839")])
J("BR_CVM_020745", "2023-03-31", "bonificação de 10% (1 ação nova para cada 10), ex em 09/05/2023",
  [("2023-05-09", 1.10)], ["1091993", "1070394"],
  [("correspondendo 1 (uma) nova ação para cada 10 (dez) ações ordinárias detidas na data-base", "1091993"),
   ("à bonificação, a partir do dia 09/05/2023", "1091993")])
J("BR_CVM_020770", "2016-03-31", "bonificação de 5,0575541722 ações novas para cada 100, ex em 02/05/2016; dividendo no mesmo ex",
  [("2016-05-02", 1.050575541722)], ["513999", "513991"],
  [("na proporção de 5,0575541722 novas ações para cada 100 (cem) ações existentes", "513999"),
   ("a partir de 02 de maio de 2016, as ações passarão a ser negociadas", "513999")])
J("BR_CVM_020770", "2019-03-31", "bonificação de 21,2108114007 ações novas para cada 100, ex em 29/04/2019; dividendo no mesmo ex",
  [("2019-04-29", 1.212108114007)], ["682767"],
  [("na proporção de 21,2108114007 novas ações para cada 100 (cem) ações existentes", "682767"),
   ("a partir de 29 de abril de 2019, as ações passarão a ser negociadas", "682767")])
J("BR_CVM_021091", "2013-03-31", "bonificação de 10% (1 ação nova para cada 10), ex em 23/04/2013",
  [("2013-04-23", 1.10)], ["376568", "367178"],
  [("1 (uma) nova ação para cada lote de 10 (dez) ações ordinárias de que forem titulares ao final do dia 22.04.2013", "376568"),
   ("a partir de 23.04.2013 as ações passarão a ser negociadas", "376568")])
J("BR_CVM_021091", "2014-03-31", "bonificação de 10% (1 ação nova para cada 10), ex em 23/04/2014",
  [("2014-04-23", 1.10)], ["420735", "429610"],
  [("1 (uma) nova ação para cada lote de 10 (dez) ações ordinárias que possuírem ao final do dia 22.04.2014", "420735"),
   ("a partir de 23.04.2014, as ações passarão a ser negociadas", "429610")])
J("BR_CVM_021091", "2022-09-30", "bonificação de 10% (1 ação nova para cada 10), ex em 21/12/2022",
  [("2022-12-21", 1.10)], ["1041846"],
  [("Bonificação de 10,0% em Ações", "1041846"), ("a partir de 21.12.2022, as ações passarão a ser negociadas", "1041846")])
J("BR_CVM_021490", "2023-03-31", "bonificação de 4% (4 ações novas para cada 100), ex em 18/04/2023; dividendo no mesmo ex, sem direito das bonificadas",
  [("2023-04-18", 1.04)], ["1086802"],
  [("na proporção de 4 (quatro) novas ações para cada 100 (cem) ações possuídas", "1086802"),
   ("direito à bonificação a partir de 18 de abril de 2023", "1086802")])
J("BR_CVM_021490", "2024-03-31", "bonificação de 4% (4 ações novas para cada 100), ex em 22/04/2024; dividendo no mesmo ex",
  [("2024-04-22", 1.04)], ["1223805", "1223786"],
  [("na proporção de 4 (quatro) novas ações para cada 100 (cem) ações detidas", "1223805"),
   ("A partir do dia 22 de abril de 2024, as ações e Units serão negociadas", "1223786")])
J("BR_CVM_025763", "2024-03-31", "bonificação de 10% (10 ações novas para cada 100), ex em 15/04/2024",
  [("2024-04-15", 1.10)], ["1214846"],
  [("na proporção de 10 (dez) ações novas para cada 100 (cem) ações da mesma espécie", "1214846"),
   ("sendo que a partir de 15/04/2024, as ações passarão a ser neg", "1214846")])
# ------------------------------------------------------------------------------------------------ desdobramentos com marca B
J("BR_CVM_004669", "2019-03-31", "desdobramento de 1 ação em 8 (GUAR3), ex em 02/05/2019; dividendo de R$ 0,3312 por ação antes do desdobramento no mesmo ex",
  [("2019-05-02", 8.0)], ["685074", "685017"],
  [("cada ação de emissão da Companhia passe a ser representada por 8 (oito) ações ordinárias", "685017"),
   ("A partir de 2 de maio de 2019, as ações passarão a ser negociadas", "685074"), ("será pago o valor de R$ 0,3312 por ação", "685017"),
   ("R$ 20.663.760,00 (vinte milhões, seiscentos e sessenta e três mil, setecentos e sessenta reais) serão pagos como dividendos", "685017")],
  decisao="documental", rotulo="corrigido_documental",
  motivo="Dia e causa: 02/05/2019, ex do desdobramento e do dividendo. O fator de ações do Yahoo (8) confere com a ata; o fator de provento "
         "do Yahoo (1,018733) equivale a R$ 2,6496 por ação antiga = 8 x R$ 0,3312, isto é, o Yahoo trata o dividendo como por ação já "
         "desdobrada. A ata dá R$ 0,3312 por ação antes do desdobramento (R$ 20.663.760,00 para cerca de 62,4 milhões de ações; depois do "
         "desdobramento seriam 499,2 milhões), o valor que a B3 registra. Fator de provento do Yahoo errado: reconstrução documental.")
J("BR_CVM_007870", "2022-03-31", "desdobramento de 1 ação em 3, ex em 06/05/2022",
  [("2022-05-06", 3.0)], ["977327", "963544"],
  [("na proporção de 3 ações ordinárias para cada 1 ação da mesma espécie existente nesta data (1:3)", "977327"),
   ("a partir do dia 06 de maio de 2022", "977327")])
J("BR_CVM_014443", "2013-03-31", "desdobramento de 1 ação em 3, ex em 23/04/2013",
  [("2013-04-23", 3.0)], ["376643"],
  [("cada ação da Companhia será desdobrada em 3 (três) ações", "376643"),
   ("A partir de 23 de abril de 2013, as ações de emissão da Companhia passarão a ser negociadas sem tais direitos (data ex)", "376643")])
J("BR_CVM_016632", "2020-06-30", "desdobramento de 1 ação em 5 (GPCP3), ex em 11/09/2020",
  [("2020-09-11", 5.0)], ["792505", "786145"],
  [("na razão de 1 (uma) ação para 5 (cinco) ações", "792505"), ("a partir do pregão de 11 de setembro de 2020", "792505")])
J("BR_CVM_017973", "2014-06-30", "desdobramento de 1 ação em 4 (KROT3), ex em 12/09/2014 (AGE de 11/09/2014)",
  [("2014-09-12", 4.0)], ["439281", "437755"],
  [("desdobramento da totalidade das ações de emissão da Companhia à razão de 1:4", "439281"),
   ("os acionistas que detiverem ações da Companhia no fechamento do pregão nesta data, terão suas ações desdobradas na proporção de 1:4", "439281")])
J("BR_CVM_018376", "2019-03-31", "desdobramento de 1 ação em 4 (TRPL4), ex em 05/04/2019",
  [("2019-04-05", 4.0)], ["677276", "668178"],
  [("1 (uma) ação preferencial para 4 (quatro) ações preferenciais", "677276"),
   ("A partir do dia 05/04/2019, as ações da Companhia serão negociadas", "677276")])
J("BR_CVM_020745", "2019-03-31", "desdobramento de 1 ação em 2, ex em 02/05/2019; dividendo no mesmo ex",
  [("2019-05-02", 2.0)], ["687477", "686912", "686539"],
  [("passando cada 1 (uma) ação ordinária existente a corresponder a 2 (duas) ações ordinárias", "687477"),
   ("sendo R$ 1,894109 por ação ordinária, excluídas as ações em tesouraria", "687477"),
   ("a partir de 02 de maio de 2019, as ações da Companhia serão negociadas", "686539"),
   ("sendo R$0,947055 por ação ordinária, excluídas as ações em tesouraria e considerando o desdobramento de ações aprovado nesta data", "686539")])
J("BR_CVM_022470", "2017-06-30", "desdobramento de 1 ação em 8, ex em 05/09/2017",
  [("2017-09-05", 8.0)], ["577854", "576160"],
  [("na proporção de 01 (uma) ação para 08 (oito) ações da mesma espécie", "577854"),
   ("a partir do dia 05 de setembro de 2017 (inclusive)", "577854")])
J("BR_CVM_022470", "2019-06-30", "desdobramento de 1 ação em 8, ex em 06/08/2019",
  [("2019-08-06", 8.0)], ["702869", "700197"],
  [("na proporção de 01 (uma) ação para 08 (oito) ações da mesma espécie", "702869"),
   ("As ações serão negociadas ex-desdobramento a partir de 6 de agosto de 2019 (inclusive)", "702869")])
# ------------------------------------------------------------------------------------------------ marca remanescente (sem evento novo)
J("BR_CVM_005258", "2020-06-30", "sem evento novo em 25/09/2020: JCP registrado pela B3 com a marca B do desdobramento de 1:5 de 21/09/2020 (registrado pela B3)",
  [], ["793899"],
  [("na proporção de 5 ações ordinárias para cada 1 ação da mesma espécie existente nesta data (1:5)", "793899"),
   ("desdobramento a partir de 21 de setembro de 2020", "793899")],
  remanescentes=["2020-09-25"])
J("BR_CVM_014664", "2022-03-31", "sem evento novo em 20/04/2022: dividendo complementar com a marca B da bonificação de 100% de 14/04/2022 (registrada pela B3)",
  [], ["967132", "952946"],
  [("passando as ações a serem negociadas ex-bonificação a partir de 14/04/2022", "967132"),
   ("passando as ações a serem negociadas ex-dividendos a partir de 20/04/2022", "967132"),
   ("R$ 0,056722504 por ação preferencial", "967132"), ("1 (uma) nova ação para cada ação atualmente detida", "952946")],
  remanescentes=["2022-04-20"])
J("BR_CVM_021130", "2025-09-30", "sem evento novo em 29/12/2025: dividendo com a marca B da bonificação de 0,30007897757 por ação de 15/12/2025 (registrada pela B3)",
  [], ["1456796", "1455040", "1459723"],
  [("na proporção de 0,30007897757 novas ações ordinárias para cada 1 (um) ação de que forem titulares", "1456796"),
   ("a partir de 15 de dezembro de 2025 (inclusive), as ações passarão a ser negociadas", "1456796"),
   ("correspondente a R$ 0,4282343726 por ação ordinária", "1459723"),
   ("a partir de 29 de dezembro de 2025, inclusive, as ações da Companhia serão negociadas", "1459723")],
  remanescentes=["2025-12-29"],
  proventos_doc={"2025-12-29": (0.4282343726, "1459723", "dividendos de R$ 0,4282343726 por ação (data-base 26/12/2025, já bonificada), ex em 29/12/2025, em 3 parcelas; a série B3 soma R$ 0,28549 (duas das três)")})
# ------------------------------------------------------------------------------------------------ grupamentos (G)
J("BR_CVM_004081", "2022-09-30", "grupamento de 4 ações em 1, ex em 17/11/2022",
  [("2022-11-17", 0.25)], ["1022560", "1016205"],
  [("foi aprovado o grupamento da totalidade de ações de emissão da Companhia na proporção de 04 (quatro) ações para 1 (uma) ação da mesma espécie", "1022560"),
   ("no dia 17 de novembro de 2022, as ações de emissão da Companhia passarão a ser negociadas de forma exclusivamente grupada", "1022560")])
J("BR_CVM_006173", "2014-12-31", "grupamento de 11 ações em 1 (FJTA4), ex em 20/01/2015",
  [("2015-01-20", 1 / 11)], ["452983", "450547"],
  [("à razão de 11 (onze) ações de cada espécie (ordinária e preferencial), para 1 (uma) da respectiva espécie", "452983"),
   ("A partir de 20 de janeiro de 2015, as ações ordinárias e preferenciais passarão a ser negociadas de forma agrupada", "452983")])
J("BR_CVM_007595", "2016-03-31", "grupamento de 20 ações em 1, ex em 03/06/2016",
  [("2016-06-03", 0.05)], ["514827", "513338"],
  [("na proporção de 20 (vinte) ações atuais para 1 (uma) ação da mesma espécie e classe", "514827"), ("ou seja, a partir de 03 de junho de 2016", "514827")])
J("BR_CVM_007811", "2024-09-30", "grupamento de 20 ações em 1, ex em 22/11/2024 (fim do prazo de ajuste em 21/11/2024)",
  [("2024-11-22", 0.05)], ["1293565", "1272524"],
  [("os acionistas aprovaram um grupamento da totalidade das ações de emissão da Companhia na proporção de 20 (vinte) ações ordinárias para 1 (uma) ação ordinária", "1293565"),
   ("encerra-se em 21 de novembro de 2024", "1293565")])
J("BR_CVM_011312", "2014-09-30", "grupamento de 10 ações em 1 (ON e PN), ex em 22/12/2014",
  [("2014-12-22", 0.1)], ["450514", "446738"],
  [("na proporção de 10:1, de forma que cada lote de dez ações de cada espécie seja grupado em uma única ação da mesma espécie", "446738"),
   ("a partir de 22 de dezembro de 2014, as ações representativas do capital social da Companhia passarão a ser negociadas grupadas", "450514")])
J("BR_CVM_011312", "2022-12-31", "grupamento de 10 ações em 1 (a proposta inicial era de 50:1), ex em 09/01/2023",
  [("2023-01-09", 0.1)], ["1037448", "1022619"],
  [("O Grupamento será realizado na proporção de 10:1", "1037448"), ("A partir do dia 9 janeiro de 2023, primeiro pregão subsequente", "1037448")])
J("BR_CVM_011312", "2024-03-31", "grupamento de 10 ações em 1, ex em 17/06/2024",
  [("2024-06-17", 0.1)], ["1236923", "1213842"],
  [("O Grupamento será realizado na proporção de 10:1", "1236923"), ("A partir do dia 17 de junho de 2024, primeiro pregão subsequente", "1236923")])
J("BR_CVM_012572", "2015-06-30", "grupamento de 75 ações em 1, ex em 10/08/2015",
  [("2015-08-10", 1 / 75)], ["479915"],
  [("na proporção de 75 (setenta e cinco) ações existentes para 1 (uma) ação da mesma espécie", "479915"),
   ("negociadas exclusivamente grupadas a partir do dia 10 de agosto de 2015", "479915")])
J("BR_CVM_012572", "2017-09-30", "grupamento de 2,5 ações em 1 (a proposta era de 2:1; a AGE de 24/10/2017 aprovou 2,5:1), ex em 25/10/2017",
  [("2017-10-25", 0.4)], ["583436", "583221"],
  [("Aprovar por unanimidade o grupamento das ações de emissão da Companhia na proporção de 2,5 (dois inteiros e cinco décimos) ações existentes para 1 (uma) ação da mesma espécie", "583436"),
   ("no dia útil imediatamente posterior a realização desta Assembléia", "583436")])
J("BR_CVM_012572", "2017-12-31", "grupamento de 3 ações em 1, ex em 26/01/2018 (AGE de 25/01/2018)",
  [("2018-01-26", 1 / 3)], ["594499", "592643"],
  [("Aprovar por unanimidade o grupamento das ações de emissão da Companhia na proporção de 3 (três) ações existentes para 1 (uma) ação da mesma espécie", "594499"),
   ("no dia útil imediatamente posterior a realização desta Assembléia", "594499")])
J("BR_CVM_012572", "2022-03-31", "grupamento de 2 ações em 1, ex em 27/06/2022",
  [("2022-06-27", 0.5)], ["992998", "977401"],
  [("aprovou o grupamento de ações na proporção 2 (duas) ações existentes para 1 (uma) ação da mesma espécie", "992998"),
   ("ou seja, em 27 de junho de 2022", "992998")])
J("BR_CVM_012572", "2023-06-30", "grupamento de 2 ações em 1, ex em 10/07/2023",
  [("2023-07-10", 0.5)], ["1110961", "1111525"],
  [("Aprovar por unanimidade o grupamento das ações de emissão da Companhia na proporção de 2 (duas) ações existentes para 1 (uma) ação da mesma espécie", "1110961"),
   ("ou seja, em 10 de julho de 2023", "1111525")])
J("BR_CVM_016101", "2022-06-30", "grupamento de 9 ações em 1, ex em 23/09/2022",
  [("2022-09-23", 1 / 9)], ["1010259", "1008878"],
  [("na razão de 9:1, foi aprovada por maioria de votos", "1008878"), ("a partir de 23/09/2022, as ações passarão a ser negociadas na forma grupada", "1010259")])
J("BR_CVM_016306", "2014-09-30", "grupamento de 5 ações em 1, ex em 21/11/2014",
  [("2014-11-21", 0.2)], ["446818", "443279"],
  [("na proporção de 5 (cinco) ações para formar 1 (uma) ação", "446818"),
   ("passarão a ser negociadas exclusivamente grupadas a partir do dia 21 de novembro de 2014", "446818")])
J("BR_CVM_018414", "2015-06-30", "grupamento de 10 ações em 1 (IDNT3), ex em 07/07/2015",
  [("2015-07-07", 0.1)], ["475965", "469150"],
  [("A partir de 07 de julho de 2015 as ações passarão a ser negociadas de forma agrupada", "475965"),
   ("uma vez que a proporção do grupamento é de 10 (dez) para 1 (uma) ação", "475965")])
J("BR_CVM_020060", "2015-03-31", "grupamento de 500 ações em 1, ex em 18/06/2015",
  [("2015-06-18", 0.002)], ["471953", "471766"],
  [("observará a razão de 500:1, de forma que cada lote de 500 (quinhentas) ações ordinárias seja grupado em uma única ação ordinária", "471953"),
   ("ou seja, a partir de 18 de junho de 2015, as ações ordinárias representativas do capital social da Companhia passarão a ser negociadas exclusivamente", "471953")])
J("BR_CVM_020478", "2022-12-31", "grupamento de 100 ações em 1, ex em 06/03/2023",
  [("2023-03-06", 0.01)], ["1068595", "1054257"],
  [("na proporção de 100 (cem) ações para formar 1 (uma) ação (fator de grupamento)", "1054257"),
   ("as ações da Companhia passarão a ser negociadas grupadas a partir de 06/03/2023", "1068595")])
J("BR_CVM_020478", "2024-12-31", "grupamento de 125 ações em 1 (fator retificado na AGE de 28/01/2025), ex em 28/02/2025",
  [("2025-02-28", 1 / 125)], ["1341617", "1328124"],
  [("na proporção de 125 (cento e vinte e cinco) ações para formar 1 (uma) ação (fator de grupamento)", "1328124"),
   ("as ações da Companhia passaram a ser negociadas grupadas a partir de 28/02/2025", "1341617")])
J("BR_CVM_020702", "2016-03-31", "grupamento de 100 ações em 1, ex em 02/05/2016 (primeiro pregão depois da AGE de 29/04/2016)",
  [("2016-05-02", 0.01)], ["513980", "513601"],
  [("na proporção de 100 (cem) ações para formar 1 (uma) ação", "513980"),
   ("As ações passarão a ser negociadas grupadas no primeiro pregão subsequente à AGE", "513980")])
J("BR_CVM_020702", "2019-03-31", "grupamento de 10 ações em 1, ex em 15/04/2019 (dia útil seguinte à AGE de 12/04/2019)",
  [("2019-04-15", 0.1)], ["679557", "671889"],
  [("na proporção de 10 (dez) ações para formar 1 (uma) ação", "679557"),
   ("as ações grupadas passarão a ser negociadas no pregão do dia 15 de abril de 2019", "679557"),
   ("na proporção de 10 (dez) ações ordinárias para 1 (uma) ação ordinária", "671889")])
J("BR_CVM_020702", "2023-03-31", "grupamento de 10 ações em 1, ex em 12/06/2023",
  [("2023-06-12", 0.1)], ["1111963", "1100182"],
  [("na proporção de 10 (dez) ações ordinárias para formar 1 (uma) nova ação ordinária", "1111963"), ("a partir de 12 de junho de 2023", "1100182")])
J("BR_CVM_021180", "2018-06-30", "grupamento de 10 ações em 1 (BBRK3), ex em 18/09/2018",
  [("2018-09-18", 0.1)], ["638399", "642091"],
  [("na proporção de 10 (dez) ações ordinárias para 1 (uma) ação ordinária", "638399"),
   ("passarão a ser negociadas agrupadas a partir de 18 de setembro de 2018", "638399")])
J("BR_CVM_021440", "2017-03-31", "grupamento de 7 ações em 1 (a proposta era de 8:1; a AGOE de 28/04/2017 aprovou 7:1) (LLIS3), ex em 05/06/2017",
  [("2017-06-05", 1 / 7)], ["562133", "561618"],
  [("na proporção de 7:1, de forma que cada lote de 7 (sete) ações ordinárias seja grupado em uma única ação ordinária", "562133"),
   ("a partir de 05 de junho de 2017, as ações da Companhia passarão a ser negociadas exclusivamente grupadas", "562133")])
J("BR_CVM_021636", "2018-09-30", "grupamento de 10 ações em 1 (ON, PN e desmembramento das units), aprovado na AGE de 21/11/2018; ex em 22/11/2018 pela COTAHIST",
  [("2018-11-22", 0.1)], ["652483"],
  [("de modo que cada lote de 10 (dez) ações preferenciais e/ou ordinárias seja grupado em uma única ação da mesma espécie", "652483")])
J("BR_CVM_022187", "2014-06-30", "grupamento de 10 ações em 1 (a proposta era de 30:1) (HRTP3), ex em 04/08/2014",
  [("2014-08-04", 0.1)], ["430563"],
  [("aprovar o referido grupamento à razão de 10 (dez) ações ordinárias para 1 (uma)", "430563"),
   ("A partir do dia 4 de agosto de 2014, as ações ordinárias e os GDSs passam a ser negociados de forma agrupada", "430563")])
J("BR_CVM_022454", "2025-03-31", "grupamento de 10 ações em 1, ex em 28/05/2025",
  [("2025-05-28", 0.1)], ["1365860", "1365801"],
  [("na proporção de 10 (dez) ações para 1 (uma) ação", "1365860"), ("isto é, em 28 de maio de 2025, as Ações de emissão da Companhia passarão a ser negociadas de forma grupada", "1365860")])
J("BR_CVM_026077", "2024-06-30", "grupamento de 7 ações em 1 (TRAD3), ex em 22/07/2024",
  [("2024-07-22", 1 / 7)], ["1251955", "1252085", "1252083"],
  [("na proporção de 7 (sete) ações ordinárias para formar 1 (uma) nova ação ordinária", "1252085"),
   ("proposta de grupamento da totalidade das ações ordinárias de emissão da Companhia na proporção de 7:1", "1251955"),
   ("A partir do dia 22 julho de 2024, primeiro pregão subsequente ao encerramento do Período de Livre Ajuste", "1251955")])
