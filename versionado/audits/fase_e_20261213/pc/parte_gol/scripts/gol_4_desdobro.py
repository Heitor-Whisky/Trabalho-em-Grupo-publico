"""GOL (019569), passo 4: as 13 linhas mensais de 2015-03 a 2016-03, em que a tabela ainda tem a quantidade de ON de antes do desdobramento de
23/03/2015 (141.711.479 ON líquidas, FRE 37332), embora a ata da AGE de 23/03/2015 desdobre cada ON em 35. A regra direitos_economicos desde a
entrega (23/03/2015) dividiria por 35 o preço de uma quantidade não desdobrada: a ME cairia à metade sem documento que diga isso. A linha certa
leva a quantidade desdobrada (q_ON × 35, a tesouraria desdobra junto) ao preço da PN vezes 1/35, o que dá o mesmo valor de hoje: depois = antes.
A linha do erro provado com depois igual ao antes decide a linha (a base inteira a conta entre as decididas) e a estrutura não passa de novo por
ela. Proposta separada, para o pesquisador decidir junto com a entrada. Valida com os leitores do master, somada ao registro e às 4 linhas do
passo 3. Uso: python gol_4_desdobro.py <saida>"""
import json, shutil, sys, tempfile
from pathlib import Path
import polars as pl
from marketdata.live import capitalizacao as cap
c = pl.col
saida = Path(sys.argv[1])
R = Path("versionado/live/capitalizacao")
TAB = {"v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet",
       "v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"}
DOC = ("Ata da AGE de 23/03/2015, item (i): desdobramento de cada ON em 35 (143.858.204 para 5.035.037.140 ON) (IPE 460478, RAD, entregue em 2015-03-23; "
       "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=460478&numSequencia=3225&numVersao=1)"
       " | Estatuto Social da AGE de 23/03/2015, art. 5º (5.035.037.140 ON e 139.318.357 PN; PN com 35 vezes os direitos econômicos da ON) (IPE 460568, RAD, "
       "entregue em 2015-03-23; https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=460568&numSequencia=3315&numVersao=1)")
SHA = "dc5673a06207839c22b32427ba7f3d764406fb978dfcb9a610cbdad95bc2e31d | 22321fce4898942188953df899236b01f54e7e0ea6f4d2d601bdb0e5a6d4cde9"
CAMADA = "conferencia_gol_20261214"


def n(x) -> str:
    return f"{round(x):,}".replace(",", ".")


tabs = {k: pl.read_parquet(f).filter((c("company_id") == "BR_CVM_019569") & (c("finalidade") == "mensal")).sort("ano_mes") for k, f in TAB.items()}
t = tabs["v2_24_bruta"]
alvo = t.filter((c("a") >= pl.date(2015, 3, 23)) & (c("q_ON") < 1e9))
reg = []
for r in alvo.iter_rows(named=True):
    v15 = tabs["v15_3"].filter(c("ano_mes") == r["ano_mes"]).row(0, named=True)
    if abs(v15["me_documental"] - r["me_documental"]) > 0.5 or r["p_ON"] is not None or abs(r["me_ON"] - r["q_ON"] * r["p_PN"]) > 0.5:
        raise SystemExit(f"{r['ano_mes']}: as duas tabelas diferem ou a ON não está ao preço da PN")
    q_des = r["q_ON"] * 35
    depois = round(r["me_documental"] - r["me_ON"] + q_des * r["p_PN"] / 35, 2)
    motivo = (f"quantidade_de_antes_do_desdobramento (conferência GOL, 14/12/2026): a linha leva {n(r['q_ON'])} ON (documento {r['doc_ON']}), a "
              f"quantidade de antes do desdobramento de 1 ON em 35 aprovado na AGE de 23/03/2015; desdobrada (a tesouraria junto) são {n(q_des)} ON. "
              f"Com a ON a 1/35 do preço da PN (estatuto de 23/03/2015; cartão \"Fração do estatuto\", 14/12/2026): {n(q_des)} × {r['p_PN']} / 35 = "
              f"{n(r['q_ON'])} × {r['p_PN']}, o mesmo valor da linha. Depois igual ao antes: a linha fica como está e a regra direitos_economicos "
              f"não divide de novo a quantidade não desdobrada.")
    reg.append({"company_id": "BR_CVM_019569", "ano_mes": r["ano_mes"], "antes": repr(r["me_documental"]), "depois": repr(depois), "documento": DOC,
                "sha256": SHA, "motivo": motivo, "camada": CAMADA})
reg = pl.DataFrame(reg)
cap.validar_erro_provado(reg)
reg.write_csv(saida / "erro_provado_desdobro_proposto_gol.csv")
datas = reg.select(pl.lit("erro_provado.csv").alias("arquivo"), "company_id", "ano_mes", "camada", pl.lit("2015-03-23").alias("data_prova"),
                   pl.lit("2").alias("documentos_datados"), pl.lit("").alias("ids_sem_data"),
                   pl.struct("documento", "sha256", "motivo").map_elements(lambda s: cap.sha_linha_erro_provado(s["documento"], s["sha256"], s["motivo"]),
                                                                          return_dtype=pl.String).alias("sha_linha"))
datas.write_csv(saida / "erro_provado_datas_desdobro_proposto_gol.csv")
quatro = pl.read_csv(saida / "erro_provado_proposto_gol.csv", infer_schema_length=0)
quatro_d = pl.read_csv(saida / "erro_provado_datas_proposto_gol.csv", infer_schema_length=0)
out = {"linhas": reg.height, "meses": reg["ano_mes"].to_list(), "data_prova": "2015-03-23",
       "maior_diferenca_depois_menos_antes": max(abs(float(a) - float(b)) for a, b in reg.select("antes", "depois").iter_rows())}
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for f in R.iterdir():
        if f.is_file():
            shutil.copy(f, tmp / f.name)
    base = pl.read_csv(R / "erro_provado.csv", infer_schema_length=0)
    pl.concat([base, quatro.select(base.columns), reg.select(base.columns)], how="vertical").write_csv(tmp / "erro_provado.csv")
    dt = pl.read_csv(R / "erro_provado_datas.csv", infer_schema_length=0)
    pl.concat([dt, quatro_d.select(dt.columns), datas.select(dt.columns)], how="vertical").write_csv(tmp / "erro_provado_datas.csv")
    ep, epd = cap.ler_erro_provado(tmp), cap.ler_erro_provado_dezembro(tmp)
    cap.ler_erro_provado_datas(tmp, ep, epd)
    out["com_o_registro_e_as_4_linhas"] = f"passa ({ep.height} linhas mensais; ler_erro_provado_datas passa)"
    for nome, f in TAB.items():
        tab = pl.read_parquet(f).filter(c("company_id") == "BR_CVM_019569")
        fix, ja, div, futuro = cap.erro_provado_base_inteira(tab, ep.filter(c("company_id") == "BR_CVM_019569"))
        out[f"base_inteira_{nome}"] = {"decide": fix.height, "decide_sem_mudar": fix.filter((c("@depois") - c("@antes")).abs() <= 0.5).height,
                                       "ja_na_base": ja.height, "divergentes": div.height, "divergencias": div.select("ano_mes", "caso").rows()}
(saida / "validacao_desdobro_gol.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1))
