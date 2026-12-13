"""Hand-typed decisions of 120 neighbouring rows: the last 111 with another quantity and 9 where only the treasury differs (read by decidir.py, which checks every one).
REGRA DA TESOURARIA (escolha do pesquisador de 30/11/2026, "data de posicao", igual para todas as companhias):
  1. vale a ata que informa a posicao numa data;
  2. senao, o documento com a data de posicao mais recente (ITR/DFP: data de referencia; FRE: DataUltimaAlteracao ou UltimaAlteracao da linha de tesouraria);
  3. sem data de posicao no FRE, vale o documento entregue por ultimo.
Sempre so documentos entregues ate a data de formacao. O passo 3 e a leitura explicada ao pesquisador: regra_tesouraria.py mede tambem a outra (o documento com data vence). It decides nothing by itself.
T(key, verdict, issued, treasury, docs, why); issued and treasury are {class: shares}. A value difference of up to 0.1% is base_certa."""
ERRO, CERTA, SEM = "erro_provado", "base_certa", "sem_prova"
ROWS = {}


def T(code, date, verdict, issued, treasury, docs, why):
    assert (code, date) not in ROWS, (code, date)
    ROWS[code, date] = {"verdict": verdict, "issued": issued, "treasury": treasury, "docs": docs, "why": why}


def F(number, on, pn=0, ton=0, tpn=0):  # composition table of a filing
    return ("tabela", number, (on, pn, ton, tpn))


ON = lambda q: {"ON": q}
A = lambda on, pn: {"ON": on, "PNA": pn}
I = lambda number, *text: ("ipe", number, text)
c = "012319"  # Blue Tech
T(c, "2012-03-31", ERRO, A(309716755, 619411608), {}, [F("13255", 309716755, 619411608), F("15126", 309716, 619412)], "o motor ficou num FRE anterior ao aumento de 02/12/2011")
T(c, "2012-12-31", CERTA, A(309716755, 619411608), {}, [F("21741", 309716, 619412), F("13255", 309716755, 619411608), ("indice", "361488", ("2012", "2012-12-19", "HOMOLOGA"))],
  "o aumento aprovado em 25/09/2012 so seria homologado na AGE de 14/01/2013, convocada em 19/12/2012. O FRE 23321, de 17/12, ja mostra o capital aumentado como integralizado, com a data da aprovacao. A convocacao e um arquivo .doc que nao foi baixado: a prova e o registro dela no indice da CVM")
T(c, "2013-06-30", CERTA, A(4645751, 9291174), {}, [F("28614", 4645751, 9291174)], "posicao depois do grupamento de 100 para 1 (30/04/2013)")
T(c, "2013-09-30", ERRO, A(9291502, 18582348), {}, [F("31600", 9291502, 18582348), I("393109", "9.291.502", "18.582.348")], "falta o aumento homologado na AGE de 09/09/2013")
T(c, "2013-12-31", ERRO, A(9291502, 18582348), {}, [F("32062", 9291502, 18582348), I("393109", "9.291.502", "18.582.348")], "falta o aumento homologado na AGE de 09/09/2013")
T(c, "2014-03-31", ERRO, A(9291502, 18582348), {}, [F("34264", 9291502, 18582348), I("393109", "9.291.502", "18.582.348")], "falta o aumento homologado na AGE de 09/09/2013")
T(c, "2014-12-31", CERTA, A(185830, 371647), {}, [I("449972", "18.583.004", "185.830", "371.647")], "o grupamento de 100 para 1 da AGE de 15/12/2014 ja valia no preco (16/12)")
T(c, "2017-06-30", ERRO, A(371660, 743294), {}, [I("529765", "371.660", "743.294"), F("66727", 371660, 743294)], "falta o aumento homologado na AGE de 02/09/2016; o motor ficou num FRE anterior")
for d in ("2017-09-30", "2017-12-31", "2018-03-31"):
    T(c, d, CERTA, A(1356559, 2713023), {}, [I("572804", "1.356.559", "2.713.023"), F("68806", 1356559, 2713023)],
      "aumento homologado na AGE de 27/07/2017" + ("" if d == "2017-09-30" else "; o ITR 3T17 ainda repete o capital de antes, e a ata e o FRE entregues antes provam o novo"))
T(c, "2018-09-30", CERTA, A(45218, 90435), {}, [I("642530", "45.218", "90.435")], "grupamento de 30 para 1 da AGE de 21/09/2018; a diferenca para a base e so fracao")
T(c, "2021-09-30", CERTA, A(6692264, 13384380), {}, [F("108743", 6692264, 13384380), I("880812", "6.692.264", "13.384.380")], "o ITR 2T21 e de antes do desdobramento de 1 para 4 (27/08/2021)")
T(c, "2021-12-31", CERTA, A(6692264, 13384380), {}, [F("111022", 6692264, 13384380), I("880812", "6.692.264", "13.384.380")], "o ITR 2T21 e de antes do desdobramento de 1 para 4 (27/08/2021)")
c = "014320"  # Usiminas; class split of PN after the conversion of 11,502 PNB (May 2019)
U = {"ON": 705260684, "PNA": 547752163, "PNB": 66261}
T(c, "2019-06-30", CERTA, U, {"ON": 2526656, "PNA": 21051399}, [F("84540", 705260684, 547818424, 2526656, 21051399), I("689627", "547.740.661", "77.763", "11.502")], "acoes e tesouraria conferem; a tesouraria de PN foi posta toda em PNA")
T(c, "2019-09-30", ERRO, U, {"ON": 2526656, "PNA": 21051399}, [F("86439", 705260684, 547818424, 2526656, 21051399), I("689627", "547.740.661", "77.763", "11.502")],
  "tesouraria descontada duas vezes: o ITR 2T19 ja informa as acoes sem a tesouraria (705.260.684 - 2.526.656 = 702.734.028 ON e 547.818.424 - 21.051.399 = 526.767.025 PN), e o motor desconta de novo")
T(c, "2022-03-31", CERTA, U, {"ON": 2526656, "PNA": 19609792}, [("tabela", "111714", (705260684, 547818424, None, None)), ("aberto", "111713", (705260684, 547818424, 22136448)), I("689627", "547.740.661", "77.763", "11.502")],
  "acoes conferem; a tesouraria e a da DFP 2021 (31/12/2021; 2.526.656 ON e 19.609.792 PN), porque a do FRE entregue no mesmo dia tem data de 30/11/2020 (22.460.124, menos de 0,1% do valor). A divisao entre PNA e PNB e a de maio de 2019")
c = "020346"  # Profarma
T(c, "2013-12-31", ERRO, ON(33208341), ON(519200), [I("403753", "500.000", "33.208.341"), F("33180", 33708341, 0, 1019200)], "500.000 acoes da tesouraria foram canceladas em 09/12/2013; o FRE de 21/11 trazia 1.019.200 em tesouraria antes disso, e restam 519.200")
T(c, "2014-06-30", ERRO, ON(41509103), ON(1019200), [I("430554", "8.300.762"), F("38539", 33208341, 0, 1019200)], "faltam as 8.300.762 acoes homologadas em 26/06/2014 (33.208.341 + 8.300.762)")
T(c, "2014-09-30", ERRO, ON(41509103), ON(1202200), [F("41170", 41509103, 0, 1202200), F("40789", 41509, 0, 1202)], "faltam as 8.300.762 acoes homologadas em 26/06/2014, e a tesouraria e de antes")
T(c, "2017-06-30", CERTA, ON(76310422), ON(1202200), [I("555601", "76.310.422"), F("66938", 76310422, 0, 1202200)], "aumento homologado em 31/03/2017; o ITR 1T17 ainda traz o capital de antes")
T(c, "2018-03-31", ERRO, ON(123812773), ON(1202200), [F("73001", 123812773, 0, 1202200)], "o FRE de 29/03/2018 traz o aumento de 20/03/2018; o motor ficou na DFP 2017")
c = "020478"  # PDG
P12 = "aumento de 18/09/2012 (1.339.547.923 acoes)"
T(c, "2012-09-30", ERRO, ON(1339547923), ON(7500000), [F("21420", 1339547923, 0, 7500000)], "falta o " + P12 + ". O aviso 351714 e um arquivo .doc que nao foi baixado")
T(c, "2012-12-31", ERRO, ON(1339547923), ON(7500000), [F("23343", 1339547923, 0, 7500000)], "falta o " + P12 + ". O ITR 3T12 ja desconta a tesouraria das acoes: 1.339.547.923 - 5.900.000 = 1.333.647.923")
T(c, "2013-03-31", ERRO, ON(1339547923), ON(5900000), [F("25214", 1339547923, 0, None), ("tabela", "25382", (None, None, 5900, 0))],
  "falta o " + P12 + ". A tesouraria e a da DFP 2012, entregue por ultimo (26/03); o FRE da vespera traz 16.283.700, e com ela o valor seria 0,8% menor. A DFP ja desconta a tesouraria das acoes")
T(c, "2014-03-31", ERRO, ON(1323264223), {}, [I("415860", "16.283.700"), F("34507", 1339547923, 0, 16283700)], "as 16.283.700 acoes em tesouraria foram canceladas em 26/03/2014 (1.339.547.923 - 16.283.700); a base desconta so 5.900.000")
T(c, "2014-06-30", CERTA, ON(1323264223), {}, [F("37096", 1323264), I("415860", "16.283.700"), ("tabela", "39487", (None, None, 0, 0))], "cancelamento da tesouraria de 26/03/2014; o total em circulacao da base ja esta certo")
T(c, "2014-09-30", CERTA, ON(1323264223), {}, [F("40027", 1323264), I("415860", "16.283.700"), ("tabela", "41379", (None, None, 0, 0))], "cancelamento da tesouraria de 26/03/2014; o total em circulacao da base ja esta certo")
T(c, "2015-06-30", ERRO, ON(1323264223), {}, [F("46508", 1323264), I("415860", "16.283.700"), ("tabela", "48389", (None, None, 0, 0))],
  "a base usa 2.459.627.859, so emitido no FRE. A ata de homologacao do aumento (476068) foi entregue em 01/07/2015, um dia depois da formacao; o ITR 1T15 traz 1.323.264 mil. A quantidade exata e 1.339.547.923 - 16.283.700")
T(c, "2015-12-31", CERTA, ON(49192557), {}, [F("52450", 49192557), I("486910", "49.192.557")], "grupamento de 50 para 1 (09/10/2015)")
T(c, "2016-03-31", CERTA, ON(49192557), {}, [F("53266", 49192557), I("486910", "49.192.557")], "a DFP 2015 traz 491.932 mil, dez vezes o capital da AGE de 08/10/2015, sem evento que explique")
T(c, "2018-06-30", ERRO, ON(80669550), {}, [F("76129", 80669550)], "falta o aumento de 15/06/2018")
T(c, "2021-06-30", ERRO, ON(56133457), ON(1061732), [I("874783", "48.066.502", "56.133.457"), F("106194", 56133457, 0, 1061732)], "falta o aumento homologado em 08/06/2021")
T(c, "2022-12-31", ERRO, ON(322186437), ON(15058494), [I("1024874", "322.186.437"), F("122629", 322186437, 0, 15058494)], "falta o aumento homologado em 26/10/2022; o ITR 3T22 e anterior")
T(c, "2023-03-31", ERRO, ON(3221864), ON(21153), [F("124069", 3221864, 0, 21153), ("aberto", "124592", (322186000, 0, 8102000))],
  "o motor dividiu por 100 o capital de antes do aumento de 2022. A tesouraria e a do FRE, com data de 09/03/2023 (depois do grupamento); a DFP 2022, entregue depois, traz a posicao de 31/12/2022 (8.102.000, ou 81.020 depois do grupamento), e com ela o valor seria 1,9% menor")
T(c, "2023-12-31", ERRO, ON(77786471), ON(129548), [F("133298", 77786471, 0, 129548)], "falta o aumento de 21/11/2023")
T(c, "2024-09-30", ERRO, ON(1743505577), ON(10692), [F("141892", 1743505577, 0, 10692)], "falta o aumento de 17/09/2024; o preco e de antes do grupamento de 2025")
T(c, "2025-12-31", ERRO, ON(3287486), {}, [I("1432295", "3.287.486"), I("1429139", "657.497.341"), F("153543", 3287486)], "falta o aumento homologado em 02/10/2025: 657.497.341 acoes, ou 3.287.486 depois do grupamento de 200 para 1 (17/11/2025)")
c = "020605"  # JHSF
T(c, "2019-12-31", ERRO, ON(638059981), {}, [F("90158", 638059981)], "falta o aumento de 13/11/2019")
T(c, "2020-09-30", ERRO, ON(685530641), {}, [F("96337", 685530641)], "falta o aumento de 13/08/2020")
T(c, "2022-06-30", ERRO, ON(679328541), ON(907429), [F("116225", 679328541, 0, 907429)], "6.895.812 acoes foram canceladas (686.224.353 para 679.328.541), mas a base ainda desconta 7.803.241 em tesouraria: restam 907.429")
c = "020702"  # Viver
T(c, "2012-12-31", CERTA, ON(285309452), {}, [F("21639", 285309452), F("22761", 285309)], "o aumento so foi homologado em 04/03/2013")
T(c, "2013-03-31", ERRO, ON(335309452), {}, [I("368148", "335.309.452"), F("24887", 335309452)], "falta o aumento homologado em 04/03/2013")
T(c, "2015-09-30", ERRO, ON(339148436), {}, [I("481979", "3.838.984", "339.148.436")], "falta a conversao de debentures homologada em agosto de 2015")
T(c, "2015-12-31", ERRO, ON(339122000), {}, [F("51921", 339122), ("citado", "52063", ())], "o ITR 3T15, de referencia mais recente, traz 339.122 mil; a ata e o FRE trazem 339.148.436 (diferenca de 0,008%)")
T(c, "2016-03-31", ERRO, ON(339392000), {}, [F("54762", 339392)], "o motor ficou num FRE antigo; a DFP 2015 traz 339.392 mil")
T(c, "2016-06-30", CERTA, ON(3414193), {}, [F("57868", 3414193)], "grupamento de 100 para 1 (02/05/2016); a diferenca para a base e so fracao")
T(c, "2019-06-30", ERRO, ON(46317035), {}, [F("84547", 46317035)], "grupamento de 10 para 1 (15/04/2019) sobre 463.170.359 acoes; a base usa 46.228.318")
T(c, "2020-06-30", CERTA, ON(60429812), {}, [F("94273", 60429812)], "o FRE de 25/06/2020 ja traz o aumento de 18/06/2020")
T(c, "2020-09-30", ERRO, ON(95167651), {}, [F("96535", 95167651)], "falta o aumento de 19/08/2020")
T(c, "2020-12-31", ERRO, ON(97028764), {}, [F("99083", 97028764)], "falta o aumento de 06/11/2020")
T(c, "2021-06-30", CERTA, ON(106507317), {}, [I("853769", "9.478.553"), F("105269", 106507317)], "aumento homologado em abril de 2021 (97.028.764 + 9.478.553); o ITR 1T21 e anterior")
T(c, "2021-09-30", ERRO, ON(140429812), {}, [I("882563", "33.922.495"), F("108763", 140429812)], "falta o aumento homologado em 08/07/2021 (106.507.317 + 33.922.495)")
T(c, "2021-12-31", ERRO, ON(142902713), {}, [I("920507", "140.429.812", "142.902.713"), F("110515", 142902713)], "falta o aumento homologado em novembro de 2021")
T(c, "2022-09-30", ERRO, ON(164409465), {}, [I("1016456", "164.409.465"), F("120726", 164409465)], "falta o aumento homologado em setembro de 2022")
T(c, "2022-12-31", ERRO, ON(192397405), {}, [F("122517", 192397405)], "falta o aumento de 29/11/2022")
T(c, "2023-03-31", ERRO, ON(234784492), {}, [I("1075515", "11.021.532"), F("124843", 234784492)], "faltam os aumentos de janeiro de 2023, o ultimo homologado em marco (223.762.960 + 11.021.532)")
T(c, "2023-06-30", CERTA, ON(23478449), {}, [F("128549", 234784492), ("citado", "128549", ())], "o FRE traz as 234.784.492 acoes de antes do grupamento de 10 para 1, que valeu na bolsa em 12/06/2023; a escala do ITR 1T23 nos dados abertos esta errada")
T(c, "2024-09-30", ERRO, ON(38366082), {}, [I("1286048", "10.397.992", "27.968.090", "38.366.082"), I("1286045", "10.397.992"), F("141566", 27968090)],
  "o aumento pelo exercicio dos bonus foi aprovado e homologado em 27/09/2024, e o aviso foi entregue no mesmo dia. As acoes so foram creditadas em 03/10: vale a data da homologacao, como na JHSF")
T(c, "2026-06-30", CERTA, ON(4880040), {}, [F("159153", 4880040)], "grupamento de 10 para 1 (11/06/2026); a diferenca para a base e so fracao")
c = "020931"  # Minerva
T(c, "2012-06-30", ERRO, ON(105351638), ON(905900), [I("340984", "105.351.638"), F("19301", 105351638, 0, 905900)], "falta a conversao de debentures de junho de 2012, e a tesouraria e de antes do cancelamento de abril")
T(c, "2012-09-30", ERRO, ON(108807556), ON(3092300), [I("351793", "108.807.556"), F("21473", 105772338, 0, 3092300)], "a ata entregue em 20/09/2012 traz 108.807.556; o FRE, entregue depois, ainda traz a posicao de julho. A tesouraria e a do FRE")
T(c, "2012-12-31", ERRO, ON(146307556), ON(3262400), [F("23348", 146307556, 0, 3262400)], "falta o aumento de 29/11/2012")
T(c, "2013-09-30", ERRO, ON(141344525), {}, [F("31546", 141344525), I("394116", "5.230.532")], "as acoes em tesouraria foram vendidas ou canceladas em setembro de 2013 (5.230.532 canceladas), e nao restou nenhuma; a ata 394119 nao foi obtida")
T(c, "2013-12-31", ERRO, ON(145056023), {}, [F("33436", 145056023)], "falta o aumento de 02/12/2013")
T(c, "2014-03-31", ERRO, ON(149000090), {}, [I("411463", "149.000.090"), F("35504", 149000090)], "falta a conversao de debentures de fevereiro de 2014; a data do capital no FRE (20/04/2014) e posterior a entrega e nao foi usada")
T(c, "2014-12-31", ERRO, ON(178000090), {}, [F("42985", 178000090)], "falta o aumento de 01/10/2014")
T(c, "2015-06-30", ERRO, ON(191993702), {}, [F("48824", 191993702)], "falta o aumento de 18/06/2015")
T(c, "2016-06-30", CERTA, ON(239844659), {}, [F("57158", 239844659)], "o FRE de maio de 2016 ja traz o aumento de 29/04/2016")
T(c, "2017-03-31", CERTA, ON(229860259), {}, [I("553081", "9.984.400", "229.860.259"), F("63797", 229860259)], "todas as 9.984.400 acoes da tesouraria foram canceladas em marco de 2017, e a tesouraria e zero")
T(c, "2018-03-31", ERRO, ON(223618459), ON(3000000), [I("599004", "6.241.800", "3.000.000", "223.618.459"), ("tabela", "72186", (223618459, 0, None, None))],
  "6.241.800 acoes da tesouraria foram canceladas em 05/03/2018, e a ata informa que restaram 3.000.000. O FRE de 12/03 informa zero, sem data da posicao: vale a ata, que traz a data. Com o zero do FRE, o valor seria 1,4% maior")
T(c, "2018-09-30", ERRO, ON(226418459), ON(3550000), [F("77912", 226418459, 0, 3550000)], "falta o aumento de 13/09/2018")
T(c, "2018-12-31", CERTA, ON(376687157), ON(3550000), [I("657880", "150.268.698", "376.687.157"), ("tabela", "78702", (None, None, 3550000, 0))], "aumento homologado em 20/12/2018")
for d, n, q, t, w in (("2019-12-31", "90085", 403596575, 3150000, "11/12/2019"), ("2020-03-31", "92061", 485580177, 3150000, "20/03/2020"), ("2020-09-30", "97156", 548413533, 3150000, "15/09/2020"),
                      ("2021-12-31", "111032", 606700828, 23053200, "15/12/2021"), ("2025-06-30", "149614", 994130603, 18957451, "20/06/2025")):
    T(c, d, ERRO, ON(q), ON(t), [F(n, q, 0, t)], f"falta o aumento de {w}, ja no FRE entregue antes da formacao")
c = "021636"  # Renova
T(c, "2012-09-30", SEM, {}, {}, [F("20256", 145100899, 50697513), F("21184", 169919772, 59095399), ("citado", "21184", ())],
  "o FRE traz 169.919.772 ON e 59.095.399 PN integralizadas e outras quantidades so emitidas (170.088.143 e 59.427.929), diferentes do ITR 2T12, e a ata 349149 so tem imagem e nao foi lida. Sem preco por classe, o valor fica vazio nos dois casos")
T(c, "2012-12-31", ERRO, A(156470369, 73444160), {}, [F("23398", 156470369, 73444160)], "quantidade errada provada (FRE de dezembro de 2012); sem preco, o valor continua vazio")
T(c, "2013-03-31", ERRO, A(156508053, 73523812), {}, [F("25690", 156508053, 73523812)], "quantidade errada provada (FRE de 28/03/2013); sem preco, o valor continua vazio")
ONE = "sem preco por classe, a base usa um so preco para ON e PN"
T(c, "2014-03-31", CERTA, A(156899210, 74408816), {}, [F("35952", 156899210, 74408816)], ONE)
T(c, "2014-06-30", CERTA, A(150899210, 80408816), {}, [F("37222", 150899210, 80408816)], "6 milhoes de ON viraram PN em 21/03/2014 e a base nao troca as classes, mas o total e igual e o valor nao muda: " + ONE)
T(c, "2014-09-30", CERTA, A(150899210, 80408816), {}, [F("41254", 150899210, 80408816)], "6 milhoes de ON viraram PN em 21/03/2014 e a base nao troca as classes, mas o total e igual e o valor nao muda: " + ONE)
T(c, "2014-12-31", CERTA, A(236845392, 81810030), {}, [F("43203", 236845392, 81810030)], ONE)
T(c, "2016-06-30", ERRO, A(278916250, 81899063), {}, [F("57854", 278916250, 81899063)], "falta o aumento de 21/06/2016; " + ONE)
T(c, "2016-12-31", ERRO, A(278916250, 81899063), {}, [F("61298", 278916250, 81899063)], "falta o aumento de 21/06/2016; a PN usa o preco da ON, como na base")
T(c, "2017-03-31", ERRO, A(278916250, 81899063), {}, [F("62473", 278916250, 81899063)], "falta o aumento de 21/06/2016")
T(c, "2017-06-30", ERRO, A(329805243, 87392001), {}, [I("568802", "50.888.993", "5.492.938"), F("66937", 329805243, 87392001)], "falta o aumento homologado em junho de 2017 (278.916.250 + 50.888.993 ON e 81.899.063 + 5.492.938 PN)")
T(c, "2021-06-30", CERTA, A(50854986, 49287480), {}, [I("863732", "50.854.986", "49.287.480"), F("105375", 50854986, 49287480)], "aumento homologado em maio de 2021; o ITR 1T21 e anterior")
T(c, "2021-09-30", ERRO, A(55521868, 53958180), {}, [F("108713", 55521868, 53958180)], "falta o aumento de 23/08/2021")
T(c, "2022-09-30", ERRO, A(122073879, 122073867), {}, [F("120675", 122073879, 122073867)], "falta o aumento de 29/08/2022")
T(c, "2022-12-31", CERTA, A(122073879, 122073867), {}, [F("122502", 122073879, 122073867)], "a auditoria de 28/11 ja corrigiu o valor; as colunas de quantidade ainda trazem a antiga")
T(c, "2023-03-31", CERTA, A(124741981, 124741975), {}, [F("123434", 124741981, 124741975)], "a auditoria de 28/11 ja corrigiu o valor; as colunas de quantidade ainda trazem a antiga")
T(c, "2025-06-30", CERTA, A(309812923, 62370987), {}, [F("149375", 309812923, 62370987)], "a diferenca para a base e so fracao")
c = "022500"  # Brasil Pharma
T(c, "2012-03-31", ERRO, ON(185114744), {}, [I("327084", "185.114.744"), I("327251", "23.813.334"), F("14392", 161301410)],
  "o estatuto entregue em 29/03/2012 traz 185.114.744 (161.301.410 + 23.813.334 da incorporacao desse dia). A ata de 28/03, com outro exercicio de opcoes, so foi entregue em 07/05")
T(c, "2012-06-30", ERRO, ON(230173719), {}, [("lido", "342073", ("230.173.719",)), I("341995", "45.000.000")], "faltam as 45 milhoes de acoes da oferta homologada em 22/06/2012; a ata 342073 so tem imagem e foi lida na tela")
T(c, "2012-09-30", ERRO, ON(254649970), {}, [I("351615", "254.649.970"), F("21419", 252973719)], "falta a incorporacao da Farmais, aprovada na AGE de 17/09/2012; o FRE so a mostra no capital emitido")
T(c, "2015-12-31", CERTA, ON(7261021), {}, [F("52367", 7261021)], "grupamento de 50 para 1 (26/11/2015); o ITR 3T15 e de antes")
T(c, "2016-03-31", ERRO, ON(113081127), {}, [I("499332", "7.261.021", "113.081.127", "105.820.106"), F("53761", 113081127)], "faltam as 105.820.106 acoes homologadas em 29/01/2016; o FRE traz o ano errado na data (29/01/2015)")
c = "023485"  # Cosan Logistica
W = "o motor usou so a parcela do aumento de 2016 (1.054.545.455), e a linha esta sem valor. O aumento homologado em 23/05/2017 levou o capital a 368.046.576"
T(c, "2017-06-30", ERRO, ON(368046576), ON(717400), [I("565710", "368.046.576"), ("tabela", "66554", (None, None, 717400, 0))], W + ". A tesouraria e a do FRE, entregue por ultimo")
T(c, "2017-09-30", ERRO, ON(368046576), ON(717400), [I("565710", "368.046.576"), ("tabela", "67656", (368046576, 0, None, None)), ("tabela", "68622", (None, None, 717400, 0))],
  W + ". O aumento de 21/09/2017 so foi homologado em novembro. A tesouraria e a do FRE, entregue por ultimo")
T(c, "2017-12-31", ERRO, ON(463224241), ON(518650), [I("587533", "463.224.241"), F("70535", 463224241, 0, 518650)], "quantidade certa, mas a base nao desconta as 518.650 acoes em tesouraria (0,11%)")
c = "024392"  # Hapvida
T(c, "2019-03-31", ERRO, ON(671958573), {}, [F("81182", 671958573)], "linha vazia que ganha valor pela DFP 2018; o FRE de 25/03 traz so o integralizado de 2016 (280 milhoes)")
T(c, "2019-09-30", ERRO, ON(734652573), {}, [I("706824", "734.652.573"), F("87053", 734652573)], "falta a oferta de julho e agosto de 2019. A incorporacao da AGE de 22/08 so foi concluida em 01/11")
T(c, "2019-12-31", ERRO, ON(742985906), {}, [I("722062", "8.333.333", "742.985.906"), F("89817", 742985906), ("ipe", "718690", ())], "falta a incorporacao concluida em 01/11/2019, com 8.333.333 acoes; a AGE de 18/11 traz o novo capital")
T(c, "2020-12-31", CERTA, ON(3714929530), ON(2280), [F("98911", 3714929530, 0, 2280)], "desdobramento de 1 para 5 (25/11/2020); o ITR 3T20 e de antes")
T(c, "2021-06-30", ERRO, ON(3891569750), ON(2280), [F("105764", 3891569750, 0, 2280)], "falta o aumento de abril de 2021")
T(c, "2022-03-31", CERTA, ON(7142378316), ON(23180980), [("tabela", "111953", (7142378316, 0, None, None)), ("aberto", "112866", (3891569750, 0, 23180980))],
  "o FRE traz as acoes da incorporacao de 11/02/2022. A tesouraria e a da DFP 2021, entregue por ultimo; com a do FRE (26.183.780), a diferenca e de 0,04%")
T(c, "2023-06-30", ERRO, ON(7539463263), ON(38671106), [F("128455", 7539463263, 0, 38671106)], "falta o aumento de 12/04/2023, e a tesouraria esta zerada")
T(c, "2025-06-30", CERTA, ON(502630884), ON(7978214), [F("149502", 502630884, 0, 7978214)], "grupamento de 15 para 1 (06/06/2025); acoes e tesouraria ja estao na mesma base")

# only the treasury differs (tesouraria_vizinhas.csv, effect above 0.1%)
S = "acoes certas; so a tesouraria difere. "
T("014320", "2013-06-30", ERRO, {"ON": 505260684, "PNA": 508439712, "PNB": 85794}, {"ON": 2526654, "PNA": 24060356}, [F("29318", 505260684, 508525506, 2526654, 24060356), F("26334", 505260684, 508525506, 2526654, 24060356)],
  S + "o ITR 1T13 e o FRE de 12/06/2013 trazem 24.060.356 PN, e a base usa 22.455.476. A divisao entre PNA (508.439.712) e PNB (85.794) e a do FRE, e a tesouraria de PN foi posta toda em PNA")
T("020346", "2012-09-30", ERRO, ON(33543341), ON(807000), [F("20928", 33543341, 0, 836900), ("tabela", "21231", (None, None, 807, 0))],
  S + "o ITR 2T12, entregue por ultimo (11/09/2012), traz 807 mil; a tesouraria do FRE (836.900) nao tem data. A base usa 87.000. As acoes sao as do FRE (capital de 08/08/2012)")
T("020346", "2012-12-31", ERRO, ON(33543341), ON(1019000), [F("22189", 33543, 0, 1019), F("21587", 33543341, 0, 836900)],
  S + "o ITR 3T12, entregue por ultimo (07/11/2012), traz 1.019 mil; a tesouraria do FRE (836.900) nao tem data. A base usa 87.000")
for d, n, i in (("2013-09-30", "31479", "30384"), ("2013-12-31", "33628", "32349")):
    T("020478", d, ERRO, ON(1339547923), ON(16283700), [F(n, 1339547923, 0, 16283700), F(i, 1339547, 0, 16283)], S + "o FRE e o ITR trazem 16.283.700, e a base usa 5.900.000")
STALE = "O zero do FRE entregue depois tem data de 19/09/2013: e a posicao de 2013, repetida"
T("020931", "2016-12-31", ERRO, ON(239844659), ON(2740200), [F("60466", 239844659, 0, 2740200), F("61636", 239844659)], S + "o ITR 3T16 traz 2.740.200, e a base usa zero. " + STALE)
T("020931", "2017-06-30", ERRO, ON(229860259), ON(2242100), [F("66796", 229860259, 0, 2242100), F("66825", 229860259)], S + "o ITR 1T17 traz 2.242.100, e a base usa zero. " + STALE)
T("020931", "2018-06-30", ERRO, ON(223618459), ON(3550000), [F("76146", 223618459, 0, 3550000), F("74333", 223618459, 0, 3550000)], S + "o FRE (posicao de 29/06/2018) e o ITR 1T18 trazem 3.550.000, e a base ainda usa 9.241.800")
T("023485", "2018-03-31", ERRO, ON(463224241), ON(518650), [F("72680", 463224241, 0, 518650), F("70535", 463224241, 0, 518650)], S + "a DFP 2017 e o FRE trazem 518.650, e a base usa zero (0,11%)")
