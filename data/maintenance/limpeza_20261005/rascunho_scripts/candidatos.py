import pandas as pd
S = "C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/"
r = pd.read_csv(S + "triagem_alcance.csv")
claros = [  # (company_id, reference_date do salto, rotulo, entrada IPE)
    ("BR_CVM_018414", "2020-06-30", "Padtec Holding (ex-Ideiasnet): incorporação de ações da Padtec S.A.", "FR 2020-06-01 'Ideiasnet conclui a incorporação de ações da Padtec S.A.'"),
    ("BR_CVM_011592", "2013-06-30", "Unipar: aquisição de participação na Carbocloro", "FR 2013-05-03 'Conclusão da Aquisição de Participação na Carbocloro'"),
    ("BR_CVM_023248", "2021-06-30", "Ânima: ativos da Laureate no Brasil", "FR 2021-05-28 'Fechamento da transação com o Grupo Laureate'"),
    ("BR_CVM_015253", "2018-12-31", "Energisa: controle da Ceron e da Eletroacre", "FR 2018-10-30 'Conclusão da Aquisição da CERON'"),
    ("BR_CVM_019550", "2017-09-30", "Natura Cosméticos: The Body Shop", "CM 2017-09-11 'Conclusão da aquisição da The Body Shop'"),
    ("BR_CVM_011932", "2012-03-31", "Iochpe-Maxion: Hayes Lemmerz", "FR 2012-02-01 'Conclusão da Aquisição da Hayes Lemmerz'"),
    ("BR_CVM_022349", "2020-12-31", "Arezzo&Co (Azzas): Grupo Reserva", "FR 2020-12-04 'Homologação e Conclusão da Incorporação do Grupo Reserva'"),
    ("BR_CVM_022691", "2018-03-31", "Locamerica (Unidas antiga 022691): combinação com a Unidas", "FR 2018-03-12 'Conclusão da combinação de negócios entre Locamerica e Unidas'"),
    ("BR_CVM_022691", "2017-06-30", "Locamerica: combinação com a Ricci", "FR 2017-05-11 'Conclusão da combinação de negócios entre a Ricci e a Locamerica'"),
    ("BR_CVM_024392", "2019-09-30", "Hapvida: Grupo São Francisco", "FR 2019-08-08 'Incorporação Grupo São Francisco'"),
    ("BR_CVM_024821", "2022-12-31", "Rede D'Or: SulAmérica", "FR 2022-12-20 'Consumação da Combinação de Negócios entre Rede D'Or e SulAmérica'"),
    ("BR_CVM_025461", "2024-12-31", "Grupo Toky (Mobly): Tok&Stok", "FR 2024-11-08 'Mobly conclui transação e assume o controle da Tok&Stok'"),
    ("BR_CVM_019925", "2012-03-31", "BR Properties: One Properties", "FR 2012-03-29 'Incorporação da One Properties pela Companhia'"),
    ("BR_CVM_021440", "2014-12-31", "Restoque (Veste): Dudalina", "CM 2014-11-21 'Consumação da Incorporação de 100% das ações da Dudalina'"),
    ("BR_CVM_011312", "2014-06-30", "Oi: combinação com a PT Portugal (aumento de capital em bens)", "FR 2014-05-05 conclusão da oferta; CM 2014-05-16 'Calendário da combinação de negócios'"),
    ("BR_CVM_025232", "2022-06-30", "Méliuz: incorporação de ações da Acessopar (Bankly)", "FR 2022-04-28 / CM 2022-05-30 'Incorporação de Ações - Acessopar (Bankly)'"),
    ("BR_CVM_025291", "2021-12-31", "3R (Brava): Duna Energia", "FR 2021-11-03 'Conclusão da aquisição da Duna Energia S.A.'"),
    ("BR_CVM_011592", "2016-12-31", "Unipar: Solvay Indupa (70,59%)", "FR 2016-12-27 'Conclusão da aquisição ... Solvay Indupa'"),
    ("BR_CVM_022519", "2013-03-31", "Technos: Grupo Dumont Saab", "FR 2013-03-25 'Aquisição grupo Dumont Saab'"),
    ("BR_CVM_022551", "2013-06-30", "Abril Educação (Somos): Wise Up", "FR 2013-04-30 'Conclusão Wise Up'"),
]
amb = [
    ("BR_CVM_019836", "2021-03-31", "Cosan S.A.: reorganização com Cosan Ltd. e Cosan Logística (controle comum)", "FR 2021-01-22 'Aprovação da Reorganização Societária em AGE'"),
    ("BR_CVM_018970", "2015-12-31", "AES Tietê Energia (ex-Brasiliana): reorganização com cisão parcial (controle comum)", "CM 2015-12-28 'Cumprimento das condições suspensivas da reorganização'"),
    ("BR_CVM_017671", "2011-06-30", "Telefônica Brasil (Telesp): incorporação de ações da Vivo Participações (controle comum)", "FR 2011-03-25; CM 2011-06-03"),
    ("BR_CVM_008672", "2013-03-31", "Jereissati (Iguatemi S.A.): reorganização CTX/Contax ou fim da consolidação proporcional (CPC 19 R2)", "FR 2013-03-12 e 2013-04-02"),
    ("BR_CVM_011312", "2022-06-30", "Oi: venda da UPI Ativos Móveis (desinvestimento)", "FR 2022-04-20 'Fechamento da Operação de Alienação da UPI Ativos Móveis'"),
    ("BR_CVM_014826", "2023-09-30", "GPA: segregação do Éxito (desinvestimento)", "IPE 3T23"),
    ("BR_CVM_014826", "2019-06-30", "GPA: venda da Via Varejo (desinvestimento)", "FR 2019-06-14"),
    ("BR_CVM_017914", "2014-03-31", "MMX: Porto Sudeste (Trafigura/Mubadala; desconsolidação)", "FR 2014-02-27"),
    ("BR_CVM_021636", "2017-09-30", "Renova: vendas de TerraForm e Alto Sertão II", "FR 2017-07-03 e 2017-08-03"),
    ("BR_CVM_025291", "2023-06-30", "3R (Brava): Polo Potiguar (compra de ativo)", "FR 2023-06-07"),
    ("BR_CVM_022187", "2019-03-31", "PetroRio (PRIO): participação em Frade", "FR 2019-03-25"),
    ("BR_CVM_006815", "2021-03-31", "IGB: cisão parcial e incorporação de ações da RJS", "FR 2020-11-04 a 2020-12-28"),
]
def linha(lst):
    out = []
    tot = set()
    for cid, ref, rot, ev in lst:
        x = r[(r.company_id == cid) & (r.reference_date == ref)]
        if x.empty:
            out.append((cid, ref, rot, ev, None, 0, "")); continue
        x = x.iloc[0]
        f = x.formacoes_incluidas if isinstance(x.formacoes_incluidas, str) else ""
        for k in f.split(";"):
            if k: tot.add((cid, k))
        out.append((cid, ref, rot, ev, x.dln, int(x.linhas_incluidas_no_alcance), f))
    return out, tot
c, tc = linha(claros)
a, ta = linha(amb)
for o in c: print("C", o)
print("linhas incluidas distintas (claros):", len(tc))
for o in a: print("A", o)
print("linhas incluidas distintas (ambiguos):", len(ta))
print("uniao:", len(tc | ta))
