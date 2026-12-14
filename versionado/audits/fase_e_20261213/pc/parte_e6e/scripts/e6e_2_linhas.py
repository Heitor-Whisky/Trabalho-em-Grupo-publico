"""E6e, passo 2: as linhas do erro provado da GOL de 2015-09 a 2016-03 com a quantidade de PN depois do aumento de capital homologado em 04/09/2015.
A RCA de 04/09/2015 homologa as 64.065.611 PN novas (capital de 203.383.968 PN, com dividendos "a partir desta data"); a linha do FF3 manteve as
139.318.357 PN de antes até 2016-03. Regra "Contar desde a entrega" (13/12/2026): as PN contam desde a homologação, que é anterior ao fim de
setembro. PN em circulação = PN do capital menos a tesouraria, na composição do capital do documento cuja data de referência é a última até o
fim do mês (posição: ITR 3T15 para 2015-09 a 2015-11, DFP 2015 para 2015-12 a 2016-02, ITR 1T16 para 2016-03).
depois = q_ON da linha × 35 × p_PN / 35 + PN em circulação × p_PN: a ON da linha (141.711.479) é a quantidade de antes do desdobramento de 1 em
35 (AGE de 23/03/2015), então a quantidade desdobrada é q_ON × 35, ao preço da PN vezes 1/35 (registro do master, camada
conferencia_gol_20261214); o valor da ON fica o mesmo da linha. antes = a linha da 2.24 bruta (igual à v15.3 nesses meses).
As 7 linhas substituem, nesses meses, as da camada conferencia_gol_20261214 (depois igual ao antes). Valida com os leitores do master d6f3b80
sobre uma cópia do registro com essas linhas trocadas, e com erro_provado_base_inteira nas duas tabelas.
Uso: python e6e_2_linhas.py <composicao_capital_gol_2015_2016.csv> <pasta capitalizacao do master d6f3b80> <saida>"""
import json, shutil, sys, tempfile
from pathlib import Path
import polars as pl
from marketdata.live import capitalizacao as cap
c = pl.col
comp_csv, master, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
TAB = {"v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet",
       "v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"}
CAMADA, CID = "conferencia_e6e_20261214", "BR_CVM_019569"
MESES = ["2015-09", "2015-10", "2015-11", "2015-12", "2016-01", "2016-02", "2016-03"]
RAD_IPE = "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo={}&numSequencia={}&numVersao=1"
RAD_DOC = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
RCA = (f"Ata da RCA de 04/09/2015: homologação do aumento de capital, 64.065.611 PN novas; capital de 5.035.037.140 ON e 203.383.968 PN (IPE 483559, RAD, "
       f"entregue em 2015-09-04; {RAD_IPE.format(483559, 26306)})", "e1c6f28712142dccabf7f27a6e6aede4e8b8fbdfa7d9509b169353a15ccd9f9f")
AGE = (f"Ata da AGE de 23/03/2015, item (i): desdobramento de cada ON em 35 (IPE 460478, RAD, entregue em 2015-03-23; {RAD_IPE.format(460478, 3225)})",
       "dc5673a06207839c22b32427ba7f3d764406fb978dfcb9a610cbdad95bc2e31d")
POSICAO = {"2015-09": "51551", "2015-10": "51551", "2015-11": "51551", "2015-12": "54661", "2016-01": "54661", "2016-02": "54661", "2016-03": "56516"}


def n(x) -> str:
    return f"{round(x):,}".replace(",", ".")


comp = {r["documento"]: r for r in pl.read_csv(comp_csv, infer_schema_length=0).iter_rows(named=True)}
tabs = {k: pl.read_parquet(f).filter((c("company_id") == CID) & (c("finalidade") == "mensal") & c("ano_mes").is_in(MESES)).sort("ano_mes") for k, f in TAB.items()}
reg, comp_out = [], []
for r in tabs["v2_24_bruta"].iter_rows(named=True):
    v15 = tabs["v15_3"].filter(c("ano_mes") == r["ano_mes"]).row(0, named=True)
    if abs(v15["me_documental"] - r["me_documental"]) > 0.5 or r["q_PN"] != 139318357 or abs(r["me_documental"] - (r["q_ON"] + r["q_PN"]) * r["p_PN"]) > 1:
        raise SystemExit(f"{r['ano_mes']}: a linha não é a esperada (tabelas diferentes, PN diferente de 139.318.357 ou ME diferente de (ON+PN)×p_PN)")
    d = comp[POSICAO[r["ano_mes"]]]
    pn = int(d["pn_em_circulacao"])
    p = r["p_PN"]
    depois = round(r["q_ON"] * 35 * p / 35 + pn * p, 2)
    rotulo = f"{d['tipo']} {d['documento']} v{d['versao']} de {d['data_referencia'][8:]}/{d['data_referencia'][5:7]}/{d['data_referencia'][:4]}"
    documento = " | ".join([RCA[0], f"{rotulo}, composição do capital: {n(int(d['pn_integralizado']))} PN no capital e {n(int(d['pn_tesouraria']))} em tesouraria "
                                     f"(RAD, entregue em {d['entrega']}; {RAD_DOC.format(d['documento'])})", AGE[0]])
    sha = " | ".join([RCA[1], d["sha256_zip_rad"], AGE[1]])
    motivo = (f"quantidade_desmentida_pelo_documento (conferência E6e, 14/12/2026): a RCA de 04/09/2015 homologa as 64.065.611 PN do aumento de capital "
              f"aprovado em 14/07/2015, com dividendos a partir daquela data, e o capital passa a 203.383.968 PN; a linha manteve {n(r['q_PN'])} PN "
              f"(FRE 37332) até 2016-03. Regra \"Contar desde a entrega\" (13/12/2026): as PN novas contam desde a homologação. PN em circulação pela "
              f"composição do capital na posição do mês ({rotulo}): {n(int(d['pn_integralizado']))} menos {n(int(d['pn_tesouraria']))} em tesouraria = {n(pn)}. "
              f"A ON da linha ({n(r['q_ON'])}) é a quantidade de antes do desdobramento de 1 em 35; desdobrada, a PN/35 (estatuto de 23/03/2015), "
              f"vale o mesmo que na linha. Depois = {n(r['q_ON'])} × 35 × {p} / 35 + {n(pn)} × {p}.")
    reg.append({"company_id": CID, "ano_mes": r["ano_mes"], "antes": repr(r["me_documental"]), "depois": repr(depois), "documento": documento,
                "sha256": sha, "motivo": motivo, "camada": CAMADA})
    on_doc = int(d["on_em_circulacao"])
    comp_out.append({"ano_mes": r["ano_mes"], "p_PN": p, "q_ON_linha": r["q_ON"], "q_PN_linha": r["q_PN"], "documento_posicao": d["documento"], "pn_em_circulacao": pn,
                     "antes": r["me_documental"], "depois": depois, "variacao_pct": round((depois / r["me_documental"] - 1) * 100, 2), "data_prova": d["entrega"],
                     "on_em_circulacao_documento": on_doc, "depois_com_on_do_documento": round(on_doc * p / 35 + pn * p, 2)})
reg = pl.DataFrame(reg)
cap.validar_erro_provado(reg)
reg.write_csv(saida / "erro_provado_proposto_e6e.csv")
pl.DataFrame(comp_out).write_csv(saida / "gol_pn_antes_depois_e6e.csv")
datas = reg.join(pl.DataFrame(comp_out).select("ano_mes", "data_prova"), on="ano_mes").select(
    pl.lit("erro_provado.csv").alias("arquivo"), "company_id", "ano_mes", "camada", "data_prova", pl.lit("3").alias("documentos_datados"), pl.lit("").alias("ids_sem_data"),
    pl.struct("documento", "sha256", "motivo").map_elements(lambda s: cap.sha_linha_erro_provado(s["documento"], s["sha256"], s["motivo"]), return_dtype=pl.String).alias("sha_linha"))
datas.write_csv(saida / "erro_provado_datas_proposto_e6e.csv")
out = {"linhas": reg.height, "camada": CAMADA, "tabela_do_antes": "v2_24_bruta (igual à v15.3 nesses meses)", "meses": MESES}
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    for f in master.iterdir():
        if f.is_file():
            shutil.copy(f, t / f.name)
    base = pl.read_csv(master / "erro_provado.csv", infer_schema_length=0)
    troca = (c("company_id") == CID) & c("ano_mes").is_in(MESES)
    out["linhas_do_master_trocadas"] = base.filter(troca).select("ano_mes", "camada").rows()
    pl.concat([base.filter(~troca), reg.select(base.columns)], how="vertical").write_csv(t / "erro_provado.csv")
    dt = pl.read_csv(master / "erro_provado_datas.csv", infer_schema_length=0)
    troca_d = troca & (c("arquivo") == "erro_provado.csv")
    pl.concat([dt.filter(~troca_d), datas.select(dt.columns)], how="vertical").write_csv(t / "erro_provado_datas.csv")
    ep, epd = cap.ler_erro_provado(t), cap.ler_erro_provado_dezembro(t)
    cap.ler_erro_provado_datas(t, ep, epd)
    out["com_o_registro_do_master"] = f"passa ({base.height} linhas no master, {ep.height} na cópia; ler_erro_provado e ler_erro_provado_datas passam)"
    for nome, f in TAB.items():
        tab = pl.read_parquet(f).filter(c("company_id") == CID)
        fix, ja, div, futuro = cap.erro_provado_base_inteira(tab, ep.filter(c("company_id") == CID))
        novos = fix.filter(c("ano_mes").is_in(MESES))
        out[f"base_inteira_{nome}"] = {"decide": fix.height, "decide_nos_7_meses": novos.height,
                                       "mudam_nos_7_meses": novos.filter((c("@depois") - c("@antes")).abs() > 0.5).height,
                                       "ja_na_base": ja.height, "divergentes": div.select("ano_mes", "caso").rows()}
(saida / "validacao_e6e.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1))
print(pl.DataFrame(comp_out))
