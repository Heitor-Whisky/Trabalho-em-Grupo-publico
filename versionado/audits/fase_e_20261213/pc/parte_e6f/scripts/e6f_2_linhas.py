"""E6f, passo 2: as 13 linhas do erro provado da GOL de 2015-03 a 2016-03 com ON e PN em circulação do documento (valor sem documento não entra).
A linha do FF3 leva 141.711.479 ON (143.858.204 menos 2.146.725 em tesouraria do ITR 1T14, documento 37633) e 139.318.357 PN sem tirar a
tesouraria; os documentos de 2015 em diante trazem a ON desdobrada (5.035.037.140) com tesouraria de ON zero e a tesouraria na PN.
Para cada mês: a composição do capital do documento cuja data de referência é a última até o fim do mês (posição), na primeira versão entregue
(as versões seguintes trazem a mesma composição); ON em circulação = ON do capital menos a tesouraria de ON (× 35 se o documento fosse anterior
ao desdobramento de 23/03/2015, o que não acontece: o primeiro documento usado é o ITR 1T15); PN em circulação = PN do capital menos a tesouraria
de PN, com as PN novas homologadas em 04/09/2015 (regra "Contar desde a entrega"), que o ITR 3T15 já traz.
depois = ON em circulação × p_PN / 35 + PN em circulação × p_PN, preço da linha; antes = a linha da 2.24 bruta (igual à v15.3 nesses meses).
data_prova = entrega do último documento citado; quando é posterior ao fim do mês, diz qual documento já estava entregue no fim do mês.
As 13 linhas substituem as da camada conferencia_gol_20261214 nesses meses. Valida com os leitores do master sobre uma cópia do registro com
essas linhas trocadas, e com erro_provado_base_inteira nas duas tabelas.
Uso: python e6f_2_linhas.py <composicao_capital_gol_2014_2016.csv> <pasta capitalizacao do master> <saida>"""
import json, shutil, sys, tempfile
from datetime import date
from pathlib import Path
import polars as pl
from marketdata.live import capitalizacao as cap
c = pl.col
comp_csv, master, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
TAB = {"v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet",
       "v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"}
CAMADA, CID = "conferencia_e6e_20261214", "BR_CVM_019569"
RAD_IPE = "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo={}&numSequencia={}&numVersao=1"
RAD_DOC = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
AGE = (f"Ata da AGE de 23/03/2015, item (i): desdobramento de cada ON em 35 (143.858.204 para 5.035.037.140 ON) (IPE 460478, RAD, entregue em 2015-03-23; "
       f"{RAD_IPE.format(460478, 3225)})", "dc5673a06207839c22b32427ba7f3d764406fb978dfcb9a610cbdad95bc2e31d")
EST = (f"Estatuto Social da AGE de 23/03/2015, art. 5º, §3º, alínea c: dividendos da PN iguais a 35 vezes os da ON (IPE 460568, RAD, entregue em 2015-03-23; "
       f"{RAD_IPE.format(460568, 3315)})", "22321fce4898942188953df899236b01f54e7e0ea6f4d2d601bdb0e5a6d4cde9")
RCA = (f"Ata da RCA de 04/09/2015: homologação do aumento de capital, 64.065.611 PN novas; capital de 5.035.037.140 ON e 203.383.968 PN (IPE 483559, RAD, "
       f"entregue em 2015-09-04; {RAD_IPE.format(483559, 26306)})", "e1c6f28712142dccabf7f27a6e6aede4e8b8fbdfa7d9509b169353a15ccd9f9f")
DESDOBRO, HOMOLOGACAO = date(2015, 3, 23), date(2015, 9, 4)


def n(x) -> str:
    return f"{round(x):,}".replace(",", ".")


def br(d: str) -> str:
    return f"{d[8:]}/{d[5:7]}/{d[:4]}"


comp = pl.read_csv(comp_csv, infer_schema_length=0).with_columns(c("data_referencia", "entrega").str.to_date(), c("versao").cast(pl.Int64),
                                                                  *[c(x).cast(pl.Int64) for x in ("on_capital", "pn_capital", "on_tesouraria", "pn_tesouraria")])
primeira = comp.sort("data_referencia", "versao").group_by("data_referencia", maintain_order=True).first()  # primeira versão de cada posição
tabs = {k: pl.read_parquet(f).filter((c("company_id") == CID) & (c("finalidade") == "mensal") & c("ano_mes").is_between(pl.lit("2015-03"), pl.lit("2016-03"))).sort("ano_mes")
        for k, f in TAB.items()}
reg, saida_meses = [], []
for r in tabs["v2_24_bruta"].iter_rows(named=True):
    v15 = tabs["v15_3"].filter(c("ano_mes") == r["ano_mes"]).row(0, named=True)
    if abs(v15["me_documental"] - r["me_documental"]) > 0.5 or abs(r["me_documental"] - (r["q_ON"] + r["q_PN"]) * r["p_PN"]) > 1:
        raise SystemExit(f"{r['ano_mes']}: a linha não é a esperada")
    fim = r["a"]
    d = primeira.filter(c("data_referencia") <= fim).row(-1, named=True)
    conhecido = comp.filter(c("entrega") <= fim).sort("entrega", "versao").row(-1, named=True)
    fator = 35 if d["data_referencia"] < DESDOBRO else 1
    on = (d["on_capital"] - d["on_tesouraria"]) * fator
    pn = d["pn_capital"] - d["pn_tesouraria"]
    p = r["p_PN"]
    depois = round(on * p / 35 + pn * p, 2)
    rotulo = f"{d['tipo']} {d['documento']} v{d['versao']} de {br(str(d['data_referencia']))}"
    citados = [AGE, EST] + ([RCA] if fim >= HOMOLOGACAO else [])
    pos = (f"{rotulo}, composição do capital: {n(d['on_capital'])} ON ({n(d['on_tesouraria'])} em tesouraria) e {n(d['pn_capital'])} PN "
           f"({n(d['pn_tesouraria'])} em tesouraria) (RAD, entregue em {d['entrega']}; {RAD_DOC.format(d['documento'])})")
    documento = " | ".join([x[0] for x in citados] + [pos])
    sha = " | ".join([x[1] for x in citados] + [d["sha256_zip_rad"]])
    motivo = (f"quantidade_desmentida_pelo_documento (conferência E6f, 14/12/2026; valor sem documento não entra): a linha leva {n(r['q_ON'])} ON, que é "
              f"a quantidade de antes do desdobramento de 1 em 35 líquida das 2.146.725 ON em tesouraria do ITR 1T14 (documento 37633), e {n(r['q_PN'])} PN "
              f"sem tirar a tesouraria. Na posição do mês ({rotulo}) o documento traz {n(on)} ON em circulação (tesouraria de ON {n(d['on_tesouraria'])}) e "
              f"{n(pn)} PN em circulação ({n(d['pn_capital'])} menos {n(d['pn_tesouraria'])} em tesouraria)"
              + ("; as PN novas homologadas na RCA de 04/09/2015 contam desde a homologação (regra \"Contar desde a entrega\", 13/12/2026)" if fim >= HOMOLOGACAO else "")
              + f". A ON vale o preço da PN vezes 1/35 (estatuto de 23/03/2015). Depois = {n(on)} × {p} / 35 + {n(pn)} × {p}.")
    reg.append({"company_id": CID, "ano_mes": r["ano_mes"], "antes": repr(r["me_documental"]), "depois": repr(depois), "documento": documento,
                "sha256": sha, "motivo": motivo, "camada": CAMADA})
    saida_meses.append({"ano_mes": r["ano_mes"], "p_PN": p, "documento": d["documento"], "tipo": d["tipo"], "versao": d["versao"], "data_referencia": str(d["data_referencia"]),
                        "entrega": str(d["entrega"]), "sha256_zip_rad": d["sha256_zip_rad"], "q_ON_linha": r["q_ON"], "q_PN_linha": r["q_PN"],
                        "on_capital_doc": d["on_capital"], "on_tesouraria_doc": d["on_tesouraria"], "q_ON_doc": on,
                        "pn_capital_doc": d["pn_capital"], "pn_tesouraria_doc": d["pn_tesouraria"], "q_PN_doc": pn,
                        "antes": r["me_documental"], "depois": depois, "variacao_pct": round((depois / r["me_documental"] - 1) * 100, 2),
                        "data_prova": str(d["entrega"]), "prova_posterior": d["entrega"] > fim,
                        "conhecido_no_fim_do_mes": f"{conhecido['tipo']} {conhecido['documento']} v{conhecido['versao']} de {conhecido['data_referencia']} (entregue {conhecido['entrega']})"})
reg = pl.DataFrame(reg)
cap.validar_erro_provado(reg)
reg.write_csv(saida / "erro_provado_proposto_e6f.csv")
meses = pl.DataFrame(saida_meses)
meses.write_csv(saida / "gol_on_pn_antes_depois_e6f.csv")
datas = reg.join(meses.select("ano_mes", "data_prova"), on="ano_mes").select(
    pl.lit("erro_provado.csv").alias("arquivo"), "company_id", "ano_mes", "camada", "data_prova",
    pl.when(c("ano_mes") >= "2015-09").then(pl.lit("4")).otherwise(pl.lit("3")).alias("documentos_datados"), pl.lit("").alias("ids_sem_data"),
    pl.struct("documento", "sha256", "motivo").map_elements(lambda s: cap.sha_linha_erro_provado(s["documento"], s["sha256"], s["motivo"]), return_dtype=pl.String).alias("sha_linha"))
datas.write_csv(saida / "erro_provado_datas_proposto_e6f.csv")
MESES = reg["ano_mes"].to_list()
out = {"linhas": reg.height, "camada": CAMADA, "tabela_do_antes": "v2_24_bruta (igual à v15.3 nesses meses)", "meses": MESES,
       "prova_posterior": meses.filter(c("prova_posterior")).select("ano_mes", "data_prova", "conhecido_no_fim_do_mes").rows()}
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
    pl.concat([dt.filter(~(troca & (c("arquivo") == "erro_provado.csv"))), datas.select(dt.columns)], how="vertical").write_csv(t / "erro_provado_datas.csv")
    ep, epd = cap.ler_erro_provado(t), cap.ler_erro_provado_dezembro(t)
    cap.ler_erro_provado_datas(t, ep, epd)
    out["com_o_registro_do_master"] = f"passa ({base.height} linhas no master, {ep.height} na cópia; ler_erro_provado e ler_erro_provado_datas passam)"
    for nome, f in TAB.items():
        tab = pl.read_parquet(f).filter(c("company_id") == CID)
        fix, ja, div, futuro = cap.erro_provado_base_inteira(tab, ep.filter(c("company_id") == CID))
        novos = fix.filter(c("ano_mes").is_in(MESES))
        out[f"base_inteira_{nome}"] = {"decide": fix.height, "decide_nos_13_meses": novos.height,
                                       "mudam_nos_13_meses": novos.filter((c("@depois") - c("@antes")).abs() > 0.5).height,
                                       "ja_na_base": ja.height, "divergentes": div.select("ano_mes", "caso").rows()}
(saida / "validacao_e6f.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
pl.Config.set_tbl_rows(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_cols(12)
print(meses.select("ano_mes", "documento", "entrega", "q_ON_doc", "q_PN_doc", "antes", "depois", "variacao_pct", "prova_posterior"))
