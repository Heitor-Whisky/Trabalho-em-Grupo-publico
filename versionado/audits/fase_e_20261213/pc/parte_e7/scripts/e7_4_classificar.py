"""E7, passo 4: a classificação das 42 linhas da trava sem prova (trava_e7.csv) e as propostas.

Entradas (em <saida>, do passo 1 e 3): trava_e7.csv, classes_<tabela>.parquet, e7_1_resultado.json (sha256 das COTAHIST), fre_e7.json (sha256
dos zips do FRE dos dados abertos), meses_2010_e7.csv; e as propostas anteriores do repositório (P10 e O3). Os documentos baixados do RAD
nesta parte estão em C:/motor_execucoes/provas_e678_20261213 (registro_downloads.txt, com o sha256 de cada um).

Saídas em <saida>: classificacao_e7.csv, proposta_liquidez_conferida_e7.json, erro_provado_proposto_e7.csv (diferença de 0,01% ou mais),
erro_provado_menor_que_0_01_e7.csv e datas_prova_e7.csv. O critério de cada linha está escrito abaixo, em DECISOES; o script só monta os
arquivos, calcula os valores e confere que o antes é o mesmo nas duas tabelas."""
import json
import sys
from pathlib import Path

import polars as pl

c = pl.col
S = Path(sys.argv[1])
P = Path("versionado/audits/conferencia_20261209/pc")
K = ["company_id", "ano_mes"]
CAMADA = "conferencia_e7_20261213"
res1 = json.loads((S / "e7_1_resultado.json").read_text("utf8"))
fre = json.loads((S / "fre_e7.json").read_text("utf8"))
ZCOT = res1["zips"]
ZFRE = fre["zips_sha256"]
trava = pl.read_csv(S / "trava_e7.csv", infer_schema_length=0)
cls = {t: pl.read_parquet(S / f"classes_{t}.parquet").filter(c("finalidade") == "mensal") for t in ("v15_3", "v2_24_bruta")}
DL = {}  # downloads desta parte: nome -> sha256
for ln in Path("C:/motor_execucoes/provas_e678_20261213/registro_downloads.txt").read_text("utf8").splitlines():
    cia, nome, sha, url = ln.split("|")
    DL[f"{cia}/{nome}"] = (sha, url)


def fre_doc(zipano, id_doc, desc):
    return f"FRE {id_doc} ({desc}), fre_cia_aberta_{zipano}.zip dos dados abertos da CVM (C:/motor_execucoes/fre_capital_20261207)", ZFRE[f"fre_cia_aberta_{zipano}.zip"]


def cot(*anos):
    return [{"arquivo": f"COTAHIST_A{a}.ZIP", "sha256": ZCOT[f"COTAHIST_A{a}.ZIP"]} for a in anos]


# ---- as decisões, linha a linha -------------------------------------------------------------------------------------------------------
LIBERA = {}  # (cid, mes) -> dict da entrada proposta em liquidez_conferida
B2 = "b2: a classe mais líquida não negociou no mês nem no mês anterior (última negociação {u}); o critério de 10/12/2026 aceita só a referência do mês anterior sem evento"
SEM = {}  # (cid, mes) -> (critério, motivo)
DESMENTE = {}  # (cid, mes) -> dict(q_doc por classe, documento, sha256, data_prova, motivo)

# 005207 (Döhler), 2010-09 a 2010-11: o FRE 2010 v1 dos dados abertos (recebido em 30/06/2010) existe; a coleta do RAD da P10 não o tinha
d, s = fre_doc(2010, 1340, "2010 v1, recebido em 2010-06-30")
for m, u, p in (("2010-09", "2010-09-30", 34.5), ("2010-10", "2010-10-29", 36.89), ("2010-11", "2010-11-22", 36.99)):
    LIBERA[("BR_CVM_005207", m)] = {
        "documento": d + " | COTAHIST_A2009.ZIP e COTAHIST_A2010.ZIP (C:/motor_execucoes/cotahist_20261208; FATCOT e ESPECI)", "sha256": s,
        "motivo": ("Mesma base por ação: o FRE 2010 v1 (recebido em 30/06/2010, antes do mês) dá à PN 'um dividendo, por ação preferencial, 10% maior' "
                   "que o da ON, sem múltiplo entre as classes. Quantidades do mesmo documento, sem reconstrução: capital integralizado de 3.631.188 ON e "
                   "1.411.831 PN, iguais às da linha; o único evento posterior é o desdobramento de 29/04/2011 (FRE 2011). Fator de cotação 1 em DOHL3 e "
                   f"DOHL4 em 2009 e 2010; o preço de referência ({p}) é o da PN (DOHL4), a mais líquida, negociada no mês (último pregão {u}) e em 11 dos 11 "
                   "meses anteriores (COTAHIST de 2009 e 2010); só os marcadores ED e EJ (proventos), nenhum de grupamento, bonificação, desdobramento ou "
                   "cisão; nenhuma unit. A P10 deixou a linha sem FRE porque a coleta do RAD não tinha o de 2010."),
        "cotahist": cot(2009, 2010), "documento_da_quantidade": "ON FRE 1340 v1 2010-06-30 | PNA FRE 1340 v1 2010-06-30",
        "tipo_de_prova": "criterios_a_h + direito: FRE de qualquer data (cartão de 09/12/2026)"}
d, s = fre_doc(2010, 1598, "2010 v1, recebido em 2010-07-09")
LIBERA[("BR_CVM_006629", "2010-11")] = {
    "documento": d + " | COTAHIST_A2009.ZIP e COTAHIST_A2010.ZIP (FATCOT e ESPECI)", "sha256": s,
    "motivo": ("Mesma base por ação: o FRE 2010 v1 (recebido em 09/07/2010) dá à ON e à PN classe A o mesmo dividendo mínimo obrigatório de 25% do lucro "
               "líquido ajustado, sem múltiplo. Quantidades do mesmo documento: capital subscrito de 5.135.950 ON e 10.164.050 PN, iguais às da linha "
               "(os FREs de 2011 a 2013 repetem). Fator de cotação 1 em HETA3 e HETA4; o preço de referência (0,52) é o da PN (HETA4), a mais "
               "líquida, negociada no mês (724 negócios, último pregão 30/11/2010) e em 11 dos 11 meses anteriores; a ON negociou 21 vezes no mês a "
               "8,00, mas só em 3 dos 11 meses anteriores; sem marcador de evento; nenhuma unit."),
    "cotahist": cot(2009, 2010), "documento_da_quantidade": "ON FRE 1598 v1 2010-07-09 | PN FRE 1598 v1 2010-07-09",
    "tipo_de_prova": "criterios_a_h + direito: FRE de qualquer data (cartão de 09/12/2026)"}
d, s = fre_doc(2010, 2803, "2010 v1, recebido em 2010-09-01")
LIBERA[("BR_CVM_012262", "2010-10")] = {
    "documento": d + " | COTAHIST_A2009.ZIP e COTAHIST_A2010.ZIP (FATCOT e ESPECI)", "sha256": s,
    "motivo": ("Mesma base por ação: o FRE 2010 v1 (recebido em 01/09/2010) dá à PN dividendo mínimo 'pelo menos 10% maior' que o da ON, sem "
               "múltiplo. Quantidades do mesmo documento: 336.676.262 ON e 207.125.185 PN (emitido, subscrito e integralizado), iguais às da linha; o "
               "grupamento de 27/04/2016 vem depois. Fator de cotação 1; o preço de referência (1,85) é o da PN (LFFE4), a mais líquida, negociada no "
               "mês (06/10/2010); ela negociou em 7 dos 11 meses anteriores, abaixo de 9, e vale como referência pela decisão de 09/12/2026 ('Aceitar "
               "como está'); a ON (LFFE3) negociou em 3 dos 11 e não no mês; sem marcador de evento; nenhuma unit."),
    "cotahist": cot(2009, 2010), "documento_da_quantidade": "ON FRE 2803 v1 2010-09-01 | PN FRE 2803 v1 2010-09-01",
    "tipo_de_prova": "criterios_a_h + direito: FRE de qualquer data (cartão de 09/12/2026)"}
d, s = fre_doc(2010, 5467, "2010 v1, recebido em 2011-03-23")
LIBERA[("BR_CVM_011215", "2011-03")] = {
    "documento": d + " | COTAHIST_A2010.ZIP e COTAHIST_A2011.ZIP (FATCOT e ESPECI)", "sha256": s,
    "motivo": ("Mesma base por ação: o FRE 2010 v1 (recebido em 23/03/2011, dentro do mês) dá às preferenciais (A, B e C, sem distinção entre as "
               "classes) prioridade num dividendo mínimo de 25% do lucro, e à ON o mesmo mínimo; o estatuto de 29/04/2011 (IPE 382932, O3) confirma "
               "PNA, PNB e PNC com as mesmas vantagens, sem múltiplo. Quantidades do mesmo documento: 180.894 ON, 286.075 PNA, 137 PNB e 739.683 PNC, "
               "iguais às da linha (o estatuto de 29/04/2011, aprovado depois do mês, dá 739.685 PNC). O preço de referência (2,75) é o da PNA, a mais "
               "líquida, negociada no mês (18/03/2011) e em 11 dos 11 meses anteriores; muda só a PNC (8 de 11 meses); ON e PNB sem série ficam como "
               "estão; sem marcador de evento; nenhuma unit."),
    "cotahist": cot(2010, 2011), "documento_da_quantidade": "ON, PNA, PNB e PNC FRE 5467 v1 2011-03-23",
    "tipo_de_prova": "criterios_a_h + direito: FRE de qualquer data (cartão de 09/12/2026)"}

# 012696 (Sansuy), 2026-10 e 2026-11: prova com ressalva (a divisão PNA/PNB da linha é estimada e o FRE 2026 a desmente sem efeito no valor)
d22, s22 = fre_doc(2022, 126899, "2022 v4, recebido em 2023-05-16")
d26, s26 = fre_doc(2026, 160168, "2026 v3, recebido em 2026-08-05")
RESSALVA = {}
for m, u in (("2026-10", "2026-10-29"), ("2026-11", "2026-11-30")):
    RESSALVA[("BR_CVM_012696", m)] = {
        "documento": d22 + " | " + d26 + " | COTAHIST_A2025.ZIP e COTAHIST_A2026.ZIP (FATCOT e ESPECI)", "sha256": s22,
        "sha256_dos_documentos": {d22: s22, d26: s26},
        "motivo": ("Direito: o FRE 2022 v4 dá à PNA prioridade num dividendo mínimo de 25% do lucro e à PNB 6% ao ano sobre o capital da classe, sem "
                   "múltiplo (o mesmo texto que a O4 provou pelo estatuto de 27/07/2020 e pelo de 26/04/2021, que é o último no IPE; as assembleias da "
                   "janela até 2026 tratam de conselho e contas, fora das duas regras de 10/12/2026). Quantidade: o FRE 2026 v3 dá 2.657.920 ON, 5.052.280 "
                   "PNA e 6.200 PNB (capital de 27/07/2020); a linha tem a mesma ON e a mesma PN total (5.058.480), mas divide PNA 4.884.050 e PNB "
                   "174.430, número que não está em documento. A PNB não tem série e fica com o preço da PNA, de modo que a divisão não muda o valor. "
                   f"Referência: a PNA (SNSY5), a mais líquida, negociada no mês (último pregão {u}) e em 11 dos 11 meses. RESSALVA: a quantidade da linha "
                   "não é do documento classe a classe; libera só se o pesquisador aceitar a soma das preferenciais, como na O4 (012696 2020-11)."),
        "cotahist": cot(2025, 2026), "documento_da_quantidade": "ON FRE 160168 v3 2026-08-05 | PN total FRE 160168 v3 2026-08-05 (PNA/PNB da linha estimadas)",
        "tipo_de_prova": "criterios_a_h + direito: FRE de qualquer data; quantidade pela soma das preferenciais (ressalva)"}

# erro provado: Kroton (017973) pelos ITRs de 2012 do RAD (nota 28, quantidade ex-tesouraria em unidades)
KR = {"2012-06": ("itr_2t12", "ITR 20209 v1 de 30/06/2012, entregue 2012-08-09", "2012-08-09", 354100382, 482294193, 989540, 5937240,
                  "a linha tem 354.109.722 ON e 482.350.233 PN: o FRE 2011 v24 (355.089.922 ON e 488.231.433 PN emitidas) menos a tesouraria de "
                  "31/12/2009 (980.200 ON e 5.881.200 PN, documento 7407), reconstrução com tesouraria velha; a nota 28 do ITR dá 989.540 ON e "
                  "5.937.240 PN em tesouraria em 30/06/2012 e 354.100.382 ON e 482.294.193 PN fora dela"),
      "2012-09": ("itr_3t12", "ITR 22204 v1 de 30/09/2012, entregue 2012-11-08", "2012-11-08", 364051857, 572929932, 497398, 2984388,
                  "a linha tem 354.109.722 ON e 482.350.233 PN (o capital de março, com a tesouraria de 2009); a nota 28 do ITR dá 364.549.255 ON e "
                  "575.914.320 PN depois do aumento aprovado na AGE de 28/09/2012 (13.877.460 ON e 83.264.760 PN, com data de emissão 01/10/2012 no "
                  "FRE) e da conversão de 4.418.127 ON em PN no trimestre, e 497.398 ON e 2.984.388 PN em tesouraria: 364.051.857 ON e 572.929.932 PN. "
                  "Pela regra A (11/12), as ações contam desde a AGE de 28/09/2012, que é o ato")}
for m, (nome, desc, dprova, qon, qpn, ton, tpn, txt) in KR.items():
    sha, url = DL[f"BR_CVM_017973/{nome}"]
    DESMENTE[("BR_CVM_017973", m)] = {"q": {"ON": qon, "PN": qpn}, "documento": f"{desc}, RAD ({url}; C:/motor_execucoes/provas_e678_20261213/BR_CVM_017973/{nome}.bin)",
                                      "sha256": sha, "data_prova": dprova, "motivo": f"quantidade_desmentida_pelo_documento (conferência E7): {txt}."}
# Via Varejo (006505), 2015-07 a 2015-09: aumento por exercício de opções homologado pelo conselho em 27/07/2015 (FRE 2018 v19, item 17.2)
d, s = fre_doc(2018, 84047, "2018 v19, recebido em 2019-05-24")
for m in ("2015-07", "2015-08", "2015-09"):
    DESMENTE[("BR_CVM_006505", m)] = {
        "q": {"ON": 655840722, "PN": 634958290}, "documento": d, "sha256": s, "data_prova": "2019-05-24",
        "motivo": ("quantidade_desmentida_pelo_documento (conferência E7): a linha tem 655.824.766 ON e 634.926.378 PN, o capital aprovado em "
                   "23/03/2015 (FRE 2014 v17); o histórico do capital integralizado no FRE 2018 v19 dá 655.840.722 ON e 634.958.290 PN desde 27/07/2015 "
                   "(aumento de 15.956 ON e 31.912 PN deliberado pelo conselho nessa data; o seguinte é de 28/10/2015). Pela regra A (11/12), as ações "
                   "contam desde a homologação")}

# P10 (FRE vigente do RAD) e O3 (estatuto): as quantidades que a linha não tem, revistas contra as tabelas do master atual
p10 = pl.read_csv(P / "parte_p10/erro_provado_proposto_p10.csv", infer_schema_length=0)
o3 = pl.read_csv(P / "parte_o3/erro_provado_proposto_o3.csv", infer_schema_length=0).filter((c("company_id") == "BR_CVM_011215") & (c("ano_mes") == "2011-04"))
ANTERIORES = {(r["company_id"], r["ano_mes"]): r for r in pl.concat([p10, o3], how="diagonal_relaxed").iter_rows(named=True)}

for (cid, m), u in {("BR_CVM_007544", "2026-08"): "2026-06-02", ("BR_CVM_013854", "2023-05"): "2023-03-31", ("BR_CVM_013854", "2023-08"): "2023-06-19",
                    ("BR_CVM_014451", "2016-05"): "2016-03-22", ("BR_CVM_020648", "2012-08"): "2012-06-08"}.items():
    SEM[(cid, m)] = ("b2", B2.format(u=u))
for m in ("2012-05", "2012-07", "2012-08"):
    SEM[("BR_CVM_017973", m)] = ("quantidade", "a linha reconstrói a quantidade (FRE 2011 v24 menos a tesouraria de 31/12/2009, documento 7407) e nenhum documento "
                                               "dá a quantidade em circulação no fim do mês: os ITRs de 2012 (nota 28) dão 353.993.454 ON e 481.652.625 PN em "
                                               "31/03, 354.100.382 e 482.294.193 em 30/06 e 364.051.857 e 572.929.932 em 30/09; a tesouraria muda entre eles, e "
                                               "em julho-setembro há a conversão de 4.418.127 ON em PN, sem data no ITR")
SEM[("BR_CVM_008192", "2015-04")] = ("evento", "evento no próprio mês (P10): a bonificação de 28/04/2015 separa os preços; a ON negociou ex em 30/04 e o último negócio da "
                                               "PN foi em 14/04, antes; a troca daria à ON um preço de antes. A trava acerta ao segurar a linha")
SEM[("BR_CVM_010880", "2026-03")] = ("quantidade", "a linha divide a PN entre PNA (771.424,56) e PNB por estimativa; o ITR de 31/03/2026 dá 27 mil PN em tesouraria sem "
                                                   "dividir entre as classes (O4, P10); nenhum documento dá a quantidade de cada classe no mês")
SEM[("BR_CVM_011223", "2024-02")] = ("direito e quantidade", "fora das duas regras de 10/12/2026 (as quatro assembleias da janela não tratam só de capital e não há estatuto "
                                                             "seguinte no IPE); mesmo no cenário B da O4b, a quantidade (ITR em milhares vezes mil) não prova a unidade; "
                                                             "espera a decisão do pesquisador sobre os cenários da O4b")
SEM[("BR_CVM_014397", "2011-04")] = ("direito", "o FRE 2010 v2 (único da companhia nos dados abertos, recebido em 25/02/2011) descreve só a ON; o IPE não tem estatuto da "
                                                "Wiest de 2006 a 2026 (só atas de AGO/AGE sem reforma); sem documento do direito da PN. A ON e a PN negociaram em 1 dos "
                                                "11 meses anteriores")
SEM[("BR_CVM_014451", "2017-09")] = ("quantidade", "conflito de documentos (O4): os estatutos de 2016 e 2018 dão 7.184.178 ON e 5.919.203 PNB, e o FRE 2017 v1 (de onde vem "
                                                   "a linha) 7.184.187 e 5.919.194, com a mesma soma; nenhum documento data a troca de 9 ações; efeito desprezível")
SEM[("BR_CVM_016993", "2025-07")] = ("quantidade", "conflito de documentos (O3, P10): o FRE 2025 v3 dá 14.705.370 ON e 22.241.714 PN, como a linha, e o estatuto de "
                                                   "30/04/2025 dá 14.705.350 e 22.241.700; nenhum documento desempata")
sha_c, url_c = DL["BR_CVM_014605/aviso_conclusao_20140716"]
SEM[("BR_CVM_014605", "2014-06")] = ("quantidade (data do ato)",
                                     "a AGE de 11/06/2014 aprovou o aumento de 17.764.714 ON e 33.710.498 PN pela capitalização do AFAC da controladora, com direito "
                                     "de preferência de 12/06 a 11/07/2014; o aviso aos acionistas de 16/07/2014 (IPE 432693, baixado nesta parte, sha256 "
                                     f"{sha_c}) dá a conclusão; o ITR de 30/06/2014 (RAD 41084 v2) já conta as novas ações, e a linha tem o estado de antes "
                                     "(FRE 2014 v2). Não há ato de homologação no IPE entre a AGE e o aviso, e a regra A não decide entre a AGE e a conclusão")

# ---- montagem ---------------------------------------------------------------------------------------------------------------------------
def precos(cid, m):
    out = {}
    for t, d in cls.items():
        g = d.filter((c("company_id") == cid) & (c("ano_mes") == m))
        out[t] = (g["me_documental"][0], {k: (q, p) for k, q, p in g.select("classe", "q", "p_hoje").iter_rows()})
    assert out["v15_3"][0] == out["v2_24_bruta"][0] or cid == "BR_CVM_012696", (cid, m)
    return out["v2_24_bruta"]


rows, ep, menor, datas, conferidas, ressalva = [], [], [], [], [], []
for r in trava.iter_rows(named=True):
    k = (r["company_id"], r["ano_mes"])
    base = {"company_id": k[0], "ano_mes": k[1], "tabela": r["tabela"], "caso": r["caso"], "me_documental": float(r["me_documental"]), "classes": r["classes"]}
    if k in LIBERA or k in RESSALVA:
        e = LIBERA.get(k) or RESSALVA[k]
        conf = {"company_id": k[0], "ano_mes": k[1], **e, "listas": r["tabela"].split(","), "classes_que_mudam": r["classes"]}
        (conferidas if k in LIBERA else ressalva).append(conf)
        rows.append(base | {"criterio": e["tipo_de_prova"], "documento": e["documento"], "sha256": e["sha256"],
                            "resultado": "prova" if k in LIBERA else "prova com ressalva", "motivo": e["motivo"]})
        continue
    if k in DESMENTE:
        e = DESMENTE[k]
        me, q = precos(*k)
        depois = me + sum((e["q"][cl] - q[cl][0]) * q[cl][1] for cl in e["q"])
        var = depois / me - 1
        txt = e["motivo"] + "; " + "; ".join(f"{cl}: linha {q[cl][0]:,.0f}, documento {e['q'][cl]:,}, preço {q[cl][1]:.4f}" for cl in e["q"]) + \
            f". O depois troca a quantidade e mantém o preço de cada classe na linha; variação {var * 100:+.6f}%."
        lin = {"company_id": k[0], "ano_mes": k[1], "antes": me, "depois": round(depois, 2), "documento": e["documento"], "sha256": e["sha256"],
               "motivo": txt, "camada": CAMADA}
        (ep if abs(var) >= 1e-4 else menor).append(lin)
        datas.append({"company_id": k[0], "ano_mes": k[1], "camada": CAMADA, "data_prova": e["data_prova"], "documento": e["documento"]})
        rows.append(base | {"criterio": "quantidade (erro provado)", "documento": e["documento"], "sha256": e["sha256"],
                            "resultado": "desmente" + ("" if abs(var) >= 1e-4 else " (menor que 0,01%)"), "motivo": txt})
        continue
    if k in ANTERIORES:
        a = ANTERIORES[k]
        me = precos(*k)[0]
        assert abs(float(a["antes"]) - me) < 0.01, k
        var = float(a["depois"]) / me - 1
        origem = "P10" if "P10" in a["motivo"] else "O3"
        lin = {"company_id": k[0], "ano_mes": k[1], "antes": me, "depois": float(a["depois"]), "documento": a["documento"], "sha256": a["sha256"],
               "motivo": a["motivo"] + f" Revisto na E7 (13/12/2026): o antes é o mesmo nas tabelas v15.3 e 2.24 bruta do master atual.", "camada": CAMADA}
        (ep if abs(var) >= 1e-4 else menor).append(lin)
        import re
        datas_doc = re.findall(r"entregue (\d{4}-\d{2}-\d{2})", a["documento"])
        datas.append({"company_id": k[0], "ano_mes": k[1], "camada": CAMADA, "data_prova": max(datas_doc) if datas_doc else "", "documento": a["documento"]})
        rows.append(base | {"criterio": f"quantidade (erro provado da {origem}, revisto)", "documento": a["documento"], "sha256": a["sha256"],
                            "resultado": "desmente" + ("" if abs(var) >= 1e-4 else " (menor que 0,01%)"), "motivo": a["motivo"]})
        continue
    crit, mot = SEM[k]
    rows.append(base | {"criterio": crit, "documento": "", "sha256": "", "resultado": "sem prova", "motivo": mot})

assert len(rows) == trava.height == 42
pl.DataFrame(rows).sort(K).write_csv(S / "classificacao_e7.csv")
ESQ = {"company_id": pl.String, "ano_mes": pl.String, "antes": pl.Float64, "depois": pl.Float64, "documento": pl.String, "sha256": pl.String,
       "motivo": pl.String, "camada": pl.String}
pl.DataFrame(ep, schema=ESQ).sort(K).write_csv(S / "erro_provado_proposto_e7.csv")
pl.DataFrame(menor, schema=ESQ).sort(K).write_csv(S / "erro_provado_menor_que_0_01_e7.csv")
pl.DataFrame(datas).sort(K).write_csv(S / "datas_prova_e7.csv")
prop = {"id": "liquidez_conferida_proposta_e7_20261213", "data": "2026-12-13",
        "nota": ("PROPOSTA da parte E7 da fase E, não aplicada. Linhas da trava que ganham prova da mesma base por ação, da quantidade e da "
                 "referência negociada no mês, pelas regras já decididas (FRE de qualquer data, 09/12/2026; critério b2 de 10/12/2026). As de "
                 "'com_ressalva' só valem se o pesquisador aceitar a ressalva escrita em cada uma; ler_conferidas lê só 'conferidas'. Evidência: "
                 "versionado/audits/fase_e_20261213/pc/parte_e7/LEIA_ME.md."),
        "conferidas": conferidas, "com_ressalva": ressalva}
(S / "proposta_liquidez_conferida_e7.json").write_text(json.dumps(prop, ensure_ascii=False, indent=1), "utf8")
from collections import Counter
print(Counter(x["resultado"] for x in rows), "erro provado", len(ep), "menor", len(menor), "conferidas", len(conferidas), "ressalva", len(ressalva))
