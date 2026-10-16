"""Grava as duas verificações (E03b e Fictor) a partir das conferências desta pasta."""
import json, os
import pandas as pd

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
E = os.path.join(ROOT, r"data\audits\revisao_v11_20261004\evidencias\E03b_pendencias_proventos")
FIC = os.path.join(ROOT, r"data\audits\formacao_v11_20261004\candidatos\fictor")
H = os.path.dirname(__file__)
e1 = json.load(open(os.path.join(H, "etapa1.json"), encoding="utf-8"))
e2 = {r["id"]: r for r in json.load(open(os.path.join(H, "etapa2.json"), encoding="utf-8"))}
f1 = {r["id"]: r for r in e1["janelas"]}
dec = pd.read_csv(os.path.join(E, "decisoes.csv"), dtype={"formation_date": str})
fontes = json.load(open(os.path.join(E, "fontes.json"), encoding="utf-8"))
sha = {f["protocolo_ipe"]: f["sha256"][:16] for f in fontes}


def docs(d):
    ps = [p.strip() for p in str(d.documentos).split(",")]
    return "; ".join(f"{p} (sha256 {sha.get(p, '?')}… conferido)" for p in ps)


def vf(d, r, ret=None, ea=None, xa=None):
    c = r.get("cor")
    if c:
        return {"company_id": d.company_id, "formation_date": d.formation_date, "entry": c["entry"], "exit": c["exit"],
                "entry_adjusted": c["entry_adjusted"], "exit_adjusted": c["exit_adjusted"], "entry_volume": c["entry_volume"],
                "exit_volume": c["exit_volume"], "return": c["return"], "provider_symbol": c["provider_symbol"]}
    return {"company_id": d.company_id, "formation_date": d.formation_date, "entry": d.entry, "exit": d.exit, "entry_adjusted": ea,
            "exit_adjusted": xa, "entry_volume": r["Q_entry"], "exit_volume": r["Q_exit"], "return": ret, "provider_symbol": d.provider_symbol}


def comum(d, r):
    """Trecho mecânico comum: pontas, COTAHIST, marcas e recálculo."""
    m = "; ".join(f"{x['date']} '{' '.join(x['spec'].split())}' dist {x['dist']} ({x['prior']}→{x['close']})" for x in r["marcas"])
    s = (f"Pontas {d.entry}/{d.exit} e {d.provider_symbol} iguais às de retornos_formacao (v11a); COTAHIST {r['ticker']} BDI 02, "
         f"fechamento {r['P_entry']}→{r['P_exit']}, quantidade {r['Q_entry']}/{r['Q_exit']}, quote_factor 1; marcas na janela: {m or 'nenhuma'}.")
    return s


M = {}
B3 = "Série B3 ({arq}): adjusted_close {se:.6f}→{sx:.6f} no segmento {seg} (sem quebra na janela), volume {ve}/{vx}, igual a correcoes.csv; " \
     "eventos da série na janela = os do aviso. Recálculo independente pela COTAHIST e pelo aviso (P_saída/P_entrada × Π P_pré/(P_pré − D) − 1): {ind:.6%} contra {ret:.6%}."
M["E03b-01"] = "Aviso 315341 e ata 315335: JCP único de R$ 22.450.000, R$ 0,251415 por PN, posição 23/12/2011, ex 26/12/2011. A B3 traz dois registros PN idênticos (0,251415, data com 23/12/2011) e dois ON (0,228559): duplicata, não parcela; a série somou uma vez, como o aviso. Yahoo omitiu o JCP."
M["E03b-09"] = "Aviso 314785 e RCA 315590 (.doc, texto lido): dividendo R$ 0,5800 + JCP R$ 0,4254 = R$ 1,0054 por ação, data base 16/12/2011, ex 19/12/2011; B3 (recuperadas) 0,58 + 0,4254, data com 16/12/2011. Yahoo aplicou ~R$ 0,74."
M["E03b-12"] = "RCA 321033: dividendo R$ 1,09117684 + JCP R$ 0,05516776 por ação; B3 com 24/02/2012 (mesmos dois valores). Yahoo aplicou ~metade (R$ 0,573)."
M["E03b-13"] = "Avisos 325301/331354: dividendos complementares R$ 0,792566942 por ação, ex 16/04/2012, pagos em duas parcelas iguais (um só evento); B3 código EGIE (data com 13/04/2012) e COTAHIST TBLE3 (ticker da época) com marca ED. Yahoo aplicou ~metade."
M["E03b-14"] = "AGO 330390 e aviso 330779: dividendos 2011 de R$ 1,630092805829 por ON (posição do dia da AGO, 11/04/2012; a 1ª parcela de pagamento é 0,897706451061, mesma data com); B3 ON 1,63009280582. Yahoo aplicou só ~0,73."
M["E03b-15"] = "Aviso 361780: dividendos extraordinários R$ 1,876492593 + JCP R$ 1,993773380 = R$ 3,870265973 por ação, titulares em 21/12/2012, ex 26/12/2012; B3 traz 5 registros ON distintos (1,407369445+0,469123148 e 0,804546199+0,99688669+0,192340491) que somam o mesmo total."
M["E03b-17"] = "RCA 354239 e FR 354240: JCP R$ 0,525868977 + dividendos R$ 0,660654435 = R$ 1,186523412 por ação, ex 17/10/2012; B3 ON idem."
M["E03b-16"] = "Avisos 359339/362144 e RCA 360747: (i) JCP 0,1376665207 + dividendo 0,60386373024 = 0,741530251, posição 04/12/2012, ex 05/12/2012; (ii) JCP 0,0603115287, posição 28/12/2012, ex 02/01/2013 = pregão de saída (o detentor na data com recebe; a série inclui no dia da saída). B3 idem."
M["E03b-18"] = "RCA 365380: dividendo R$ 1,093676289 + JCP R$ 0,050854770 por ação; B3 com 15/02/2013 (1,09367629 + 0,05085477). Diferença pp do Yahoo também vem do fechamento de saída do Yahoo (fator 0,99689 contra a COTAHIST)."
M["E03b-20"] = "RCA 373196 e aviso 373198: JCP bruto R$ 0,384095 (líquido 0,326481), posição 01/04/2013, ex 02/04/2013; B3 idem (bruto). Yahoo aplicou ~0,084 e tem fechamentos das pontas fora da COTAHIST (+0,14 pp)."
M["E03b-23"] = "FR 376030: JCP R$ 0,710437345 + dividendos R$ 0,153608075 = R$ 0,864045420 por ação, ex 17/04/2013; B3 ON idem. Yahoo aplicou só o dividendo (0,1536) e tem fechamento de entrada fora da COTAHIST."
M["E03b-22"] = "Aviso 385433: JCP bruto R$ 0,048428202, posição 21/06/2013, ex 24/06/2013; B3 idem. A diferença de 1,09 pp para o Yahoo é quase toda de preço: os fechamentos do Yahoo nas pontas não guardam a mesma razão da COTAHIST (escalas 0,18794 na entrada e 0,18588 na saída; −1,05 pp); o JCP líquido do Yahoo (0,0408) responde pelo resto. Correção de preço, não de provento: confirmado."
M["E03b-02"] = "Comunicado 378104: dividendo 2012 de R$ 0,27 por ON, atualizado pela Selic até 29/04/2013 = R$ 0,276068, valor da cotação ex-JCP a partir de 30/04/2013 (posição 29/04/2013). A B3 registra 0,135 + 0,13066 (JCP) + 0,003034 + 0,00653 (rendimento) = 0,275224: |D|/pré-ex = 4,4e-5, dentro da tolerância de 1e-4 (efeito de 0,004 pp no retorno; com 0,276068 daria −9,9204 %). O resto da diferença para o Yahoo vem do fechamento de entrada do Yahoo (+0,16 pp)."
M["E03b-21"] = "Aviso 376994: JCP 0,212443305 + dividendos 0,033661524 + 0,064764429 = 0,310869258 por ação, ex 23/04/2013; B3 idem. O desdobramento 1→2 (B3, data com 28/03/2013) tem ex em 01/04/2013 = pregão de entrada (marca EB): já está no fechamento de entrada e não afeta a janela."
M["E03b-24"] = "RCA 389593 e aviso 389599: dividendos intermediários R$ 0,14403587 + JCP R$ 0,06172966 = 0,20576553, ex 08/08/2013; B3 idem. Parte da diferença do Yahoo vem do fechamento de entrada (−0,52 pp)."
M["E03b-26"] = "RCA 410443: dividendo R$ 1,104579049 + JCP R$ 0,052170294; B3 com 19/02/2014 idem."
M["E03b-29"] = "Aviso 421121: dividendo R$ 1,789 por ação, ex 25/04/2014; B3 (recuperadas) com 24/04/2014 idem. Yahoo aplicou ~1,34."
M["E03b-31"] = "RCA 453797 e aviso 453798: dividendos R$ 2,296522661346 por ON, posição 10/02/2015, ex 11/02/2015; B3 ON idem. O JCP com data com 30/12/2014 tem ex em 02/01/2015 = pregão de entrada (marca EJ), fora da janela."
M["E03b-30"] = "RCA 455694: dividendo R$ 0,996913312 + JCP R$ 0,047217356; B3 com 18/02/2015 idem."
M["E03b-33"] = "AGO 467244, RCA 467284 e aviso 467314: dividendos complementares R$ 0,3594584889 + JCP R$ 0,1342398375 = 0,493698326, posição 29/04/2015, ex 30/04/2015; B3 idem. Yahoo aplicou só o JCP."
M["E03b-34"] = "AGO 463714/464698: dividendo R$ 157.422.432,59 = R$ 0,7719 por ação (arredondado; 0,7719281 exato), acionistas da AGO de 10/04/2015, ex 13/04/2015; B3 0,771928105 (|D|/pré-ex 1,9e-6)."
M["E03b-35"] = "RCA 495839 e aviso 495872: por unit TAEE11, dividendos intercalares R$ 0,3200055492 + JCP R$ 0,2378825364 = 0,557888086, posição 18/12/2015, ex 21/12/2015; B3 typeStock UNT idem (ON/PN 0,1066685164 + 0,0792941788 por ação). Yahoo aplicou só os dividendos."
M["E03b-03"] = "Avisos 511724 (dividendo 0,160137233 por ON, data base 22/04/2016, ex 25/04) e 515494 (dividendo intercalar 0,010731501, data base 23/05/2016, ex 24/05); B3 idem. O texto da AGO 511723 tem 17 bytes (PDF imagem), coberto pelo aviso 511724. Parte da diferença do Yahoo vem do fechamento de entrada (−0,22 pp)."
M["E03b-37"] = "Avisos 612020 (JCP 0,432295823 + dividendo 0,065276669, corte 03/05/2018, ex 04/05) e 613600 (dividendo 0,301712708, corte 07/05, ex 08/05) e FR 612043 (desdobramento 1→3); B3: os três proventos e DESDOBRAMENTO 200 % (data com 30/05/2018); COTAHIST EB em 01/06/2018 (23,35→8,35); a série aplica razão 3 sem quebra."
M["E03b-38"] = "Dois JCP distintos de R$ 20 mi: o do 1º tri (posição 28/06, ex 01/07/2019 = pregão de entrada, fora) e o do 2º tri (RCA 698162, posição 27/09, ex 30/09/2019 = pregão de saída), cujo valor por ação foi retificado para 0,067176371 (01/10) e 0,067174994 (aviso 714856, 07/10/2019) pelo aumento de capital; B3 0,067174994 (com 27/09). O JCP do 3º tri (713339) tem ex 04/10, depois da saída. A diferença para o Yahoo é de preço: o fechamento de entrada do Yahoo carrega um fator 0,98937 (o fator de 15/07/2019) sem marca nem mudança de distribuição na COTAHIST (só 01/07 e 30/09); +1,12 pp. O valor final do JCP só sai em 07/10/2019, depois da saída; é alvo, não preditor, então não há problema de PIT."
M["E03b-04"] = "Aviso 960936: JCP R$ 0,93383489043 por PN em duas parcelas de 0,46691744521, detentores em 30/03/2022, ex 31/03/2022 = pregão de saída; B3 traz as duas parcelas PN (0,46691744522 e 0,46691744521, que diferem no último dígito) e a série somou as duas (0,93383489043). Confirmado: aqui a deduplicação não errou."
# documentais
M["E03b-11"] = "Proposta da AGO 322339 e ata 325694: dividendos de R$ 50.421.417,88 = R$ 0,46 por ação (109.612 mil ações), base acionária 19/03/2012, ex 20/03/2012, pagos em até 3 parcelas. A B3 traz 3 registros (0,15333333333 ×2 + 0,15333333334, data com 19/03/2012) e a série somou só dois (0,30667): parcela, não duplicata. Documental: (13,59 + 0,46)/12,74 − 1 = 10,2826 % (com reinvestimento seria 10,4378 %)."
M["E03b-19"] = "Avisos 374856/378480 e ata 383359: dividendos 2012 de R$ 1,428605477 por ação (B3: 0,714302738 + 0,293201967 + 0,421100771), detentores em 30/04/2013, e bonificação de 12,854843355 % em ações da mesma espécie, ex no pregão seguinte à AGO (02/05/2013, marca EDB, dist 207→208); as bonificadas não têm direito aos dividendos de 2012. A B3 não registra a bonificação (quebra unrecorded_stock_event). Documental: (20,36 × 1,12854843355 + 1,428605477)/23,40 − 1 = 4,2985 %."
M["E03b-25"] = "Aviso 404201 (RCA 09/12/2013): bonificação de 30,765323033 % em ações novas, TODAS PREFERENCIAIS, a todos os acionistas detentores em 26/12/2013, ex no pregão seguinte, creditadas em 03/01/2014; aviso 420841 confirma a aprovação na AGE de 26/12/2013. COTAHIST: marca EB em 27/12/2013 no CMIG3 e no CMIG4 (dist 209→210). JCP de 0,554058049 (aviso 403224, detentores em 05/12, ex 06/12/2013; B3 idem). Nem a B3 nem o Yahoo tratam a bonificação. Documental: (13,98 + 0,30765323033 × 13,77 [CMIG4 na saída] + 0,554058049)/18,88 − 1 = −0,5803 % (Yahoo −24,21 %). Se fosse em ON, daria −0,24 %; o texto descarta isso. As PN creditadas em 03/01 valem pelo CMIG4 de 02/01/2014, a mesma ação já negociada."
M["E03b-28"] = "Avisos 422908 (AGO 30/04/2014: dividendos 2013 de R$ 0,892052774 por ação, detentores em 30/04, ex a partir de 01/05 = feriado, logo 02/05/2014), 429882 e 430086 (retificação de 18/06/2014: pagos integralmente em parcela única em 30/06/2014) e 430664 (dividendos extraordinários de R$ 1,354228576 = 0,874208588 + 0,480019988, titulares em 27/06, ex 30/06/2014 = pregão de saída). A B3 traz dois registros iguais de 0,446026387 (data com 30/04/2014, metade cada um) e a série contou um: subcontagem. Documental: (15,82 + 0,892052774 + 1,354228576)/15,70 − 1 = 15,0719 % (com reinvestimento seria 15,3561 %)."
M["E03b-32"] = "FR 468445: bonificação de 7,0433859136 novas ações por 100, data base 30/04/2015, ex 04/05/2015 (marca EDB, dist 107→108); as bonificadas só recebem os dividendos declarados a partir de 04/05/2015. Aviso 468533: dividendos de R$ 162.651.985,24 sobre 146.724.120 ações (antes da bonificação) = R$ 1,108556557 por ação; B3 idem (data com 30/04/2015). Documental: (14,48 × 1,07043385914 + 1,108556557)/20,93 − 1 = −20,6477 %."
M["E03b-36"] = ("Avisos 513568 e 518224 e ata 513635: dividendo mínimo de R$ 24.186.155,04 = R$ 0,07578245451 por ON, inscritos em 29/04/2016, ex 02/05/2016 (marca ED, dist 35→36). "
                "O pagamento de 24/06/2016 foi postergado (FR 521086). O verificador seguiu a cadeia até o pagamento (documentos RAD baixados só no scratchpad): "
                "FR 524353 (AGE de 18/07/2016 aprova o pagamento até 30/12/2016 com IGP-M desde 24/06/2016; sha256 3f773872c0de244f…), FR 543326 (30/12/2016, nova postergação; d59b7ee4c4cd2995…), "
                "FR 561462 (AGOE de 28/04/2017, até 31/12/2019 com IGP-M; 92168531723b2b87…) e aviso 728523 de 26/12/2019 (8ffcbe1159e1b414…): pagamento em 30/12/2019 de R$ 0,07578245451 + R$ 0,01075731949 de IGP-M "
                "= R$ 0,08653977400 por ação da posição de 29/04/2016. Isso explica o valor da B3 (0,086539774 = declarado + atualização), e o dividendo foi efetivamente pago. Pela convenção documental (valor do aviso, sem desconto nem atualização), "
                "(1,63 + 0,07578245451)/1,76 − 1 = −3,0805 %. Com o valor nominal pago depois, daria −2,4693 %, mas esse valor só se conhece em 2019 e embute 3,5 anos de IGP-M. A pendência do E03b (valor da B3 não explicado e pagamento não confirmado) fica resolvida, e a suspensão deixa de ser necessária.")
M["E03b-07"] = "RCA 819772 e FR 819775: JCP de R$ 0,20095250 por ON (0,22104781 por PN), posição de 06/01/2021, ex 07/01/2021 (marca EJ, dist 151→152); a B3 não registra o evento (a série quebra em unrecorded_cash_event) e o Yahoo o omite. Documental: (22,60 + 0,2009525)/23,04 − 1 = −1,0375 %. A liquidez é baixa (2.500 ações na entrada), mas positiva."
M["E03b-08"] = "RCA 1043040 e aviso 1043041 (R$ 0,09687061422), retificados pelo aviso 1044523 para R$ 0,09695042045 (variação das ações em tesouraria), record date 26/12/2022, ex 27/12/2022 (marca EJ, dist 121→122). A B3 não registra o evento (unrecorded_cash_event) e o Yahoo o omite. Documental: (13,38 + 0,09695042045)/20,35 − 1 = −33,7742 %."
M["E03b-05"] = "Aviso 1145657: JCP de R$ 1,311910794 por PN (R$ 48.750.648,52 no total), em duas parcelas de 0,655955397, detentores em 29/09/2023, ex 02/10/2023 = pregão de saída (marca EJ, dist 126→127). A B3 traz dois registros PN idênticos de 0,655955397 e a série contou um: parcela, não duplicata. O JCP com data com 30/06/2023 tem ex em 03/07 = pregão de entrada, fora. Documental: (64,70 + 1,311910794)/59,00 − 1 = 11,8846 %."
M["E03b-06"] = ("Aviso 638721 e FR 638790: dividendo de R$ 0,644874008 por ação, posição de 22/08/2018, ex 23/08/2018 (COTAHIST marca ED, dist 248→249, 9,45→8,41). FR 639318 (28/08: bloqueio judicial) e FR 639534 (29/08/2018: o Conselho CANCELA os dividendos, sem redução nem nova declaração). "
                "No IPE de 15/08 a 31/12/2018 não há nova declaração. A B3 não registra provento (a série quebra em unrecorded_cash_event) e o fator do Yahoo é constante. Retorno bruto da COTAHIST: 9,31/7,78 − 1 = 19,6658 %, igual ao Yahoo (19,665791 %; fechamentos do Yahoo = COTAHIST nas pontas). Manter confirmado.")
M["E03b-10"] = ("Subscrição na janela (marcas S em 09/02 e JS em 17/02/2012; DTEX3 na época). Provento conferido: FR 321105, JCP complementar bruto de R$ 0,008296 (líquido 0,0070516), posição 16/02/2012; B3 DXCO idem. O Yahoo usa o líquido (efeito de 0,004 pp). "
                "CONFLITO: a resolução atual do E10 (resultado.json) é 'manter' o Yahoo (25,1139 %), mas pela regra do E03b a janela não pode ficar com o Yahoo. O E10 deve emitir a reconstrução (preço + JCP bruto, 25,1180 %, sem direito negociado) ou suspender. Impacto desprezível; a janela está fora da base v9.")
M["E03b-27"] = ("Subscrição na janela (ABEV1, ex 29/04/2014, marca ES). Provento conferido: aviso 415695, dividendos de R$ 0,06 + R$ 0,07 = R$ 0,13 por ação, posição de 02/04/2014, ex 03/04/2014; a B3 tem os dois registros. O Yahoo aplicou só ~0,06 e omitiu R$ 0,07. "
                "CONFLITO: o E10 atual decide 'manter' o Yahoo (−7,5046 %), que carrega essa omissão. Preço + proventos dá −7,0760 % e, com o direito ABEV1 pelo preço observado, −7,0718 % (E10), ou seja, 0,43 pp de erro no Yahoo. O E10 deve corrigir ou suspender, nunca manter o Yahoo. A janela está fora da base v9.")
M["E03b-39"] = "Subscrição na janela (REDE1, ex 22/12/2025, marca ES). Provento conferido: RCA 1441159 e aviso 1441171, dividendo de R$ 0,07581776 por ação (R$ 160 mi), posição de 11/11/2025, ex 12/11/2025 (marca ED); a B3 (recuperadas) tem o mesmo valor. O E10 decide 'corrigir' para 2,1504 % com o mesmo provento: coerente."
M["E03b-40"] = ("Subscrição na janela (VULC1, ex 05/11/2025, marca EDS, dist 176→178). Proventos conferidos: 1413734 (intercalares de 0,125 com ex 21/10 e 18/11; a 3ª parcela, prevista para ex 16/12, foi antecipada para ex 28/11 pelo 1437759), 1437759/1439786 (R$ 2,20, ex 05/11). "
                "O E03b deixou sem aviso o dividendo da B3 de R$ 0,65 (data com 22/12, ex 23/12/2025, marca ED, dist 180→181). O verificador o confirmou no aviso de 17/12/2025, protocolo 1458809 (dividendos intercalares de R$ 0,65 por ação, corte 22/12, ex 23/12, pagamento 30/12; o 'novo aumento de capital' é capitalização sem emissão de ações; sha256 c7eb4ae757ae2690…), "
                "e no aviso 1460745, de 23/12/2025, que mantém R$ 0,65 (05b628c366448ef1…). Os documentos foram baixados só no scratchpad. Com isso, os cinco proventos que o E10 usa (3,225 no total; 'corrigir', 21,1470 %) ficam documentados.")

itens = []
for _, d in dec.iterrows():
    r = e2[d.id]; f = f1[d.id]
    assert f["entry_ok"] and f["exit_ok"] and f["sym_ok"]
    base = comum(d, r)
    if d.id == "E03b-10":  # o código em 2012 era DTEX3 (DXCO3 não existe na COTAHIST da época)
        base = ("Pontas 2012-01-02/2012-04-02 e DXCO3.SA iguais às de retornos_formacao (v11a); COTAHIST DTEX3 (código da época, BRDTEXACNOR3) BDI 02, "
                "fechamento 9.15→11.44, quantidade 1286000/1480300, quote_factor 1; marcas na janela: 2012-02-09 'ON ES NM' dist 108->109 (9.96→9.70); "
                "2012-02-17 'ON EJS NM' dist 109->110 (10.19→9.91). Preço + JCP bruto: (11,44 + 0,008296)/9,15 − 1 = 25,1180 %, igual ao 'retorno_sem_direito' do E10.")
    if d.decisao == "b3_series":
        c = r["cor"]
        if r["indep_reinv"] is None:  # desdobramento na janela (GRND3): P_saída × (1 + novas por ação)
            fr = 1.0
            for exd, Dv, Pp in r["indep_det"]:
                if isinstance(Pp, (int, float)):
                    fr *= Pp / (Pp - Dv)
            r["indep_reinv"] = r["P_exit"] * (1 + sum(a[1] for a in r["acoes"])) / r["P_entry"] * fr - 1
            assert abs(r["indep_reinv"] - c["return"]) < 1e-9
        b3 = B3.format(arq="serie_b3_recuperadas_20261003" if r["serie_arquivo"] == "rec" else "serie_b3_20261002", se=r["S_entry"], sx=r["S_exit"],
                       seg=r["S_seg_entry"], ve=r["S_vol_entry"], vx=r["S_vol_exit"], ind=r["indep_reinv"], ret=c["return"])
        assert abs(r["S_entry"] - c["entry_adjusted"]) < 1e-9 and abs(r["S_exit"] - c["exit_adjusted"]) < 1e-9 and r["S_seg_entry"] == r["S_seg_exit"]
        it = dict(id=d.id, veredito="confirmado", decisao_final="b3_series", valor_final=vf(d, r),
                  motivo=f"{M[d.id]} {b3} {base} Documentos: {docs(d)}.")
    elif d.decisao == "documental":
        c = r["cor"]
        assert abs(r["P_entry"] - c["entry_adjusted"]) < 1e-12 and r["Q_entry"] == c["entry_volume"] and r["Q_exit"] == c["exit_volume"]
        it = dict(id=d.id, veredito="confirmado", decisao_final="documental", valor_final=vf(d, r),
                  motivo=f"{M[d.id]} {base} Documentos: {docs(d)}.")
    elif d.decisao == "manter":
        it = dict(id=d.id, veredito="confirmado", decisao_final="manter",
                  valor_final={"company_id": d.company_id, "formation_date": d.formation_date, "entry": d.entry, "exit": d.exit,
                               "entry_adjusted": f["f_entry_adj"], "exit_adjusted": f["f_exit_adj"], "entry_volume": r["Q_entry"], "exit_volume": r["Q_exit"],
                               "return": f["f_ret"], "provider_symbol": d.provider_symbol},
                  motivo=f"{M[d.id]} {base} Documentos: {docs(d)}. Volumes: quantidades da COTAHIST. A janela não ganha linha em correcoes.csv.")
    else:
        it = dict(id=d.id, veredito="confirmado", decisao_final="remetida_E10",
                  valor_final=("sem linha no E03b; a correção (ou a suspensão) cabe ao E10 (janelas_reconstrucao.csv). "
                               f"Retorno v11a (Yahoo) {f['f_ret']:.4%}; proventos conferidos aqui."),
                  motivo=f"{M[d.id]} {base} Documentos: {docs(d)}.")
    itens.append(it)

assert len(itens) == 40
cont = pd.Series([i["decisao_final"] for i in itens]).value_counts().to_dict()
lac = [
    "E10 x E03b: o resultado.json do E10 decide 'manter' (Yahoo) a ABEV3 2014-03-31 (−7,5046 %, com R$ 0,07 de dividendo omitido; preço + proventos −7,0760 %, com direito −7,0718 %) e a DXCO3 2011-12-31 (Yahoo com JCP líquido; efeito de 0,004 pp). Pela regra do E03b, as duas devem ser corrigidas pelo E10 ou suspensas. A verificação do E10 ainda está em andamento (esqueleto).",
    "Documentos baixados só no scratchpad, porque esta verificação só grava dois arquivos: PMAM3 (FR 524353, FR 543326, FR 561462 e aviso 728523 de 26/12/2019, que confirma o pagamento com IGP-M) e VULC3 (avisos 1458809 e 1460745, R$ 0,65 com ex 23/12/2025). Para a fonte ficar no tema, convém baixá-los para E03b/fontes com baixar_documentos.py. Os sha256 estão nos motivos.",
    "Convenções diferentes entre tipos: b3_series reinveste o provento no ex e documental não. Nas documentais com provento relevante, a diferença é de 0,16 pp (EQTL3 2012: 10,28 % contra 10,44 %) e de 0,28 pp (CMIG3 2014: 15,07 % contra 15,36 %). Segue a regra do projeto e não é erro, mas mistura as duas convenções na mesma base.",
    "Unidade de volume em correcoes_v11.parquet: as linhas b3_series e as do E03b usam a quantidade de ações (volume da série B3 e quantity da COTAHIST); as documentais do E02 e as OPAs usam o volume financeiro. A formação só exige volume positivo, mas qualquer filtro de liquidez sobre essas colunas teria de harmonizar as unidades. Tipos também diferem: o E03b grava int64 e o v11 grava float64 (inócuo no concat).",
    "PETR3 2013: B3 0,275224 contra comunicado 0,276068 (|D|/pré-ex 4,4e-5). Passa na tolerância; o efeito é de 0,004 pp.",
    "fontes.json: os protocolos 321105 (FR) e 321118 (RCA, 'eleição de novo administrador') da DXCO3 têm o mesmo sha256 (6d0ea26e1fa97b66…): o RAD devolveu o mesmo PDF para os dois. Não muda nada, porque o FR traz o JCP, mas o 321118 não é um documento independente.",
    "MOVI3 2019: o valor final do JCP (0,067174994) só foi divulgado em 07/10/2019, depois da saída. Como é alvo, não preditor, não há vazamento.",
    "Herdadas do E03b, fora deste escopo: varredura das quebras unrecorded_stock_event (bonificações em outra classe, como a CMIG3 2013-12) e cruzamento de proventos_repetidos.csv com os avisos em outras correções b3_series. Esta verificação confirmou subcontagem em EQTL3 2012, CMIG3 2014 e CLSC4 2023, duplicata em EUCA4 2011 e parcelas somadas certo em CLSC4 2022.",
]
parecer = (
    "Resultado do E03b confirmado nas 40 decisões, sem refutação. "
    f"Decisões finais: {cont}. Mecânica: os sha256 dos 110 arquivos de fontes.json conferem (sem arquivo faltando ou fora da lista). correcoes.csv e correcoes.parquet são idênticos (35 linhas, sem chave repetida). "
    "Nenhuma chave cruza com correcoes_v11.parquet (101 linhas), e as 4 remetidas e a Fictor também não estão lá. Entry, exit e provider_symbol das 40 janelas e o retorno Yahoo de origem batem com retornos_formacao.parquet (v11a), com uma linha por chave. "
    "b3_series (26): entry_adjusted, exit_adjusted, volumes e segmentos iguais à série B3, segmento único e sem quebra; os eventos da série na janela são exatamente os dos avisos. "
    "O retorno recalculado pela COTAHIST e pelos avisos (reinvestido no ex) bate até 1e-9, salvo a PETR3 (0,004 pp, dentro da tolerância). "
    "Documentais (9): entrada igual ao fechamento bruto da COTAHIST e saída igual a fechamento bruto × (1 + bonificação) + ações de outra classe ao fechamento + proventos do aviso; recálculo idêntico. As datas ex dos avisos coincidem com as marcas e as mudanças de distribuição da COTAHIST. "
    "Casos sensíveis: CSNA3 2018 com cancelamento integral, manter (19,67 %); CMIG3 2013-09, bonificação de 30,765323033 % em PN para todos os acionistas, −24,21 % → −0,58 %; PMAM3 2016, documental com R$ 0,07578245451, agora com o pagamento confirmado em 30/12/2019 e o valor da B3 explicado pelo IGP-M, sem necessidade de suspensão; "
    "CLSC4 2023, CMIG3 2014 e EQTL3 2012, parcelas subcontadas pela série; MOVI3 2019 e RADL3 2013, correções de preço do Yahoo e não de provento. "
    "As quatro remetidas ao E10 estão corretas como remessa, e os proventos delas estão conferidos (o R$ 0,65 da VULC3 foi documentado aqui). Falta o E10 deixar de manter o Yahoo na ABEV3 2014 e na DXCO3 2011 (ver lacunas). "
    "Valores finais: os de correcoes.csv, sem alteração.")
out = {"tema": "E03b_pendencias_proventos", "itens": itens, "lacunas": lac, "parecer": parecer}
json.dump(out, open(os.path.join(E, "verificacao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("E03b gravado", cont)

# ---------------- Fictor ----------------
fx = json.load(open(os.path.join(H, "fictor.json"), encoding="utf-8"))
k = 0.1390451617; D = 0.06897999492
xa = fx["P_exit"] * (1 + k) + D
ret = xa / fx["P_entry"] - 1
assert abs(ret - fx["doc_sem_reinv_div_antiga"]) < 1e-12
item = {
    "id": "BR_CVM_015423|2022-03-31",
    "veredito": "corrigido",
    "decisao_final": "documental",
    "valor_final": {"company_id": "BR_CVM_015423", "formation_date": "2022-03-31", "entry": "2022-04-01", "exit": "2022-06-30",
                    "entry_adjusted": fx["P_entry"], "exit_adjusted": xa, "entry_volume": float(fx["Q_entry"]), "exit_volume": float(fx["Q_exit"]),
                    "return": ret, "provider_symbol": "ATOM3.B3"},
    "motivo": (
        "Fonte conferida: o FRE 2022 v5 da CVM 015423 (E12/fontes/fre_2022_v5_doc125676.zip, sha256 c94ab1cedc9126e3… recalculado e igual ao de E12/fontes.json), quadro 796, item 3.3, traz a AGO/AGE de 29/04/2022 com bonificação de 0,1390451617 nova ON por ON "
        "(2.905 mil novas ações; 23.804 mil depois, ou seja, 20.899 mil antes, o que confere com a razão após arredondamento). A data-base é a da Assembleia e a negociação ex começa no dia seguinte, 02/05/2022. As bonificadas têm os mesmos direitos, 'com exceção dos dividendos declarados na AGO'. "
        "Por isso o dividendo de R$ 0,06897999492 (B3: data com 29/04/2022, fechamento anterior de 2,97) é por ação ANTIGA, como na proposta. A B3 não tem evento em ações (eventos_acoes vazio para ATOM, FICT e FASA). "
        "Na COTAHIST do ATOM3, BDI 02: 3,49 em 01/04/2022 (83.000 ações), 2,97 em 29/04, 2,61 em 02/05 com marca EDB e distribuição 104→105 (a única mudança na janela) e 2,61 em 30/06/2022 (29.800 ações). O dia ex rende 2,61 × 1,1390451617/(2,97 − 0,06898) − 1 = +2,478 %, e a proposta acerta esse valor. "
        "O valor da janela, porém, foi corrigido: a proposta (−12,7909 %) usa a série B3 recalculada (entry_adjusted 2,685484 e exit_adjusted 2,341986, em unidades ajustadas), que reinveste o dividendo no ex. "
        "Isso é convenção b3_series, não documental. Na convenção documental do projeto (E02 em correcoes_v11 e E03b), a entrada é o fechamento bruto (3,49) e a saída é o fechamento bruto × (1 + bonificação) mais os proventos por ação possuída na data com, sem reinvestimento: "
        f"2,61 × 1,1390451617 + 0,06897999492 = {xa:.9f}, e o retorno fica em {ret:.4%}, 0,049 pp abaixo da proposta. Sensibilidades: dividendo por ação nova, sem reinvestimento, −12,5651 %; reinvestido, −12,5016 %. "
        "A chave BR_CVM_015423|2022-03-31 não está em correcoes_v11.parquet nem em retornos_formacao v11a, o que é esperado para um candidato novo.")
}
lac_f = [
    "Convenção: se quem mantém as correções preferir a série B3 com a bonificação documentada (reinvestimento), a linha deveria ir como b3_series de uma série não oficial. Por isso, o verificador recomenda a linha documental bruta acima (−12,8399 %), coerente com as demais documentais.",
    "entry_segment e exit_segment ficam nulos, como nas documentais do E02. Os volumes são quantidades de ações (83.000 e 29.800), como nas b3_series. A formação só exige volume positivo (ver a lacuna de unidades no E03b).",
    "Fonte única de preço (sem Yahoo para o ATOM3) e saltos sem evento fora desta janela (31/03/2021 e 18/10/2024), como já registra o LEIA_ME do candidato.",
]
parecer_f = (f"Bonificação de 0,1390451617 com ex em 02/05/2022 e dividendo de R$ 0,06898 por ação antiga confirmados no FRE (sha256 conferido), na COTAHIST (EDB, 104→105) e na B3. Decisão documental confirmada. "
             f"Valor corrigido de −12,7909 % (série reinvestida) para {ret:.4%}, na convenção documental bruta do projeto: entry_adjusted 3,49, exit_adjusted {xa:.6f}, volumes 83.000/29.800, ATOM3.B3. Diferença de 0,049 pp.")
json.dump({"tema": "fictor_atom_correcao_documental", "itens": [item], "lacunas": lac_f, "parecer": parecer_f},
          open(os.path.join(FIC, "verificacao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Fictor gravado", ret, xa)
