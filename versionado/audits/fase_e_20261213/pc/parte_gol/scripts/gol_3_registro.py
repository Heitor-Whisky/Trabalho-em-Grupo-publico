"""GOL (019569), passo 3: as linhas mensais de 2025-07 a 2025-10 para o erro_provado.csv, com a ON a PN/35 (cartão "Fração do estatuto",
14/12/2026) e a quantidade pela regra "Contar desde a entrega" (as ações novas da capitalização de 06/06/2025 entraram no pregão em
14/07/2025; a 2025-06 fica como está). antes = a linha da 2.24 bruta, a linha-base do FF3 que a base inteira confere
(erro_provado_base_inteira); a v15.3 vai ao lado, para comparação. depois = 8.196.784.980.878 ON vezes p_PN/35 mais 969.160.400.803 PN vezes
p_PN (quantidades do ITR 2T25, ON já sem as 2.109 em tesouraria; preço da linha). Valida com os leitores do master (validar_erro_provado,
ler_erro_provado, ler_erro_provado_datas, erro_provado_base_inteira) numa cópia do registro em pasta temporária.
Uso: python gol_3_registro.py <saida>"""
import json, shutil, sys, tempfile
from pathlib import Path
import polars as pl
from marketdata.live import capitalizacao as cap
c = pl.col
saida = Path(sys.argv[1])
R = Path("versionado/live/capitalizacao")
TAB = {"v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet",
       "v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"}
Q_ON, Q_PN, RAZAO = 8_196_784_980_878, 969_160_400_803, 35
def n(x) -> str:
    """número inteiro com ponto de milhar, sem mexer nas vírgulas do texto"""
    return f"{round(x):,}".replace(",", ".")


MESES = ["2025-07", "2025-08", "2025-09", "2025-10"]
DOC = ("Ata da RCA de 06/06/2025, item (j) (IPE 1387960, RAD, entregue em 2025-06-06; https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1387960&numSequencia=912672&numVersao=1)"
       " | Fato Relevante de 16/07/2025, aumento de capital e fim do prazo de preferência em 14/07/2025 (IPE 1401527, RAD, entregue em 2025-07-16; https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1401527&numSequencia=926239&numVersao=1)"
       " | ITR 151438 de 30/06/2025, entregue em 2025-08-15, composição do capital (itr_cia_aberta_composicao_capital_2025.csv em data/raw/safras/20261207/itr/itr_cia_aberta_2025.zip)"
       " | Estatuto Social da AGE de 23/03/2015, art. 5º, §3º, alínea c (IPE 460568, RAD, entregue em 2015-03-23; https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=460568&numSequencia=3315&numVersao=1)")
SHA = ("6fde520407db39423895ce208cce01ef64c766f5aff13fa362f8859dfa14f9e2 | 5ea9f28a38d4a39bc5498203a35844292331a53b0535b90db33db42444035d05 | "
       "6df2922b90783a5e65314c3e48f3acde34564854f050ea7dd0433bffb0a99f1b | 22321fce4898942188953df899236b01f54e7e0ea6f4d2d601bdb0e5a6d4cde9")
CAMADA = "conferencia_gol_20261214"
linhas = {k: pl.read_parquet(f).filter((c("company_id") == "BR_CVM_019569") & (c("finalidade") == "mensal") & c("ano_mes").is_in(MESES))
          .select("ano_mes", "me_documental", "q_ON", "q_PN", "p_PN", "p_ON").sort("ano_mes") for k, f in TAB.items()}
reg, comp = [], []
for r in linhas["v2_24_bruta"].iter_rows(named=True):
    p = r["p_PN"]
    depois = round(Q_ON * p / RAZAO + Q_PN * p, 2)
    v15 = linhas["v15_3"].filter(c("ano_mes") == r["ano_mes"]).row(0, named=True)
    motivo = (f"quantidade_desmentida_pelo_documento e direitos_economicos (conferência GOL, 14/12/2026): a RCA de 06/06/2025 aprova a capitalização "
              f"de créditos do Plano do Chapter 11 (8.193.921.300.487 ON e 968.821.806.468 PN); o Fato Relevante de 16/07/2025 diz que o prazo de "
              f"preferência terminou em 14/07/2025, e a COTAHIST mostra o volume de GOLL54 acima de 1 bilhão de ações a partir de 15/07/2025 "
              f"(conferência E8; regra \"Contar desde a entrega\", 13/12/2026: a 2025-06 fica como está); o ITR 2T25 dá {n(Q_ON)} ON (sem as 2.109 "
              f"em tesouraria) e {n(Q_PN)} PN. A ON não tem pregão próprio e vale o preço da PN vezes 1/35 (estatuto de 23/03/2015; cartão "
              f"\"Fração do estatuto\", 14/12/2026). A linha manteve {n(r['q_ON'])} ON e {n(r['q_PN'])} PN (FRE 148193). "
              f"Depois = {n(Q_ON)} × {p} / 35 + {n(Q_PN)} × {p}; antes = a linha da 2.24 bruta (ON ao preço da PN, sem a razão).")
    reg.append({"company_id": "BR_CVM_019569", "ano_mes": r["ano_mes"], "antes": repr(r["me_documental"]), "depois": repr(depois), "documento": DOC,
                "sha256": SHA, "motivo": motivo, "camada": CAMADA})
    comp.append({"ano_mes": r["ano_mes"], "p_PN": p, "antes_2_24_bruta": r["me_documental"], "antes_v15_3": v15["me_documental"], "depois": depois,
                 "depois_sobre_2025_11_v15_3": None})
reg = pl.DataFrame(reg)
cap.validar_erro_provado(reg)
reg.write_csv(saida / "erro_provado_proposto_gol.csv")
pl.DataFrame(comp).drop("depois_sobre_2025_11_v15_3").write_csv(saida / "gol_antes_depois.csv")
datas = reg.select(pl.lit("erro_provado.csv").alias("arquivo"), "company_id", "ano_mes", "camada", pl.lit("2025-08-15").alias("data_prova"),
                   pl.lit("4").alias("documentos_datados"), pl.lit("").alias("ids_sem_data"),
                   pl.struct("documento", "sha256", "motivo").map_elements(lambda s: cap.sha_linha_erro_provado(s["documento"], s["sha256"], s["motivo"]),
                                                                          return_dtype=pl.String).alias("sha_linha"))
datas.write_csv(saida / "erro_provado_datas_proposto_gol.csv")
# validação somada ao registro do master, numa cópia
out = {"linhas": reg.height, "camada": CAMADA, "data_prova": "2025-08-15", "tabela_do_antes": "v2_24_bruta (linha-base do FF3 da base inteira)",
       "nota_data_prova": "2025-08-15 é a entrega do ITR 2T25, posterior ao fim de 2025-07: prova_posterior na linha de julho",
       "nota_v15_3": "as 4 divergências na v15.3 são esperadas: o antes é o da 2.24 bruta; a v15.3 já tem a ON a 1/35 com a quantidade antiga"}
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    for f in R.iterdir():
        if f.is_file():
            shutil.copy(f, t / f.name)
    base = pl.read_csv(R / "erro_provado.csv", infer_schema_length=0)
    if base.join(reg, on=["company_id", "ano_mes"], how="semi").height:
        out["aviso"] = "chave já no registro"
    pl.concat([base, reg.select(base.columns)], how="vertical").write_csv(t / "erro_provado.csv")
    dt = pl.read_csv(R / "erro_provado_datas.csv", infer_schema_length=0)
    pl.concat([dt, datas.select(dt.columns)], how="vertical").write_csv(t / "erro_provado_datas.csv")
    ep, epd = cap.ler_erro_provado(t), cap.ler_erro_provado_dezembro(t)
    cap.ler_erro_provado_datas(t, ep, epd)
    out["com_o_registro"] = f"passa ({ep.height} linhas mensais; ler_erro_provado_datas passa)"
    for nome, f in TAB.items():
        tab = pl.read_parquet(f).filter(c("company_id") == "BR_CVM_019569")
        fix, ja, div, futuro = cap.erro_provado_base_inteira(tab, ep.filter(c("company_id") == "BR_CVM_019569"))
        out[f"base_inteira_{nome}"] = {"aplica": fix.height, "ja_na_base": ja.height, "divergentes": div.height,
                                       "divergencias": div.select("ano_mes", "me_linha_base", "caso").rows()}
(saida / "validacao_gol.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(out, ensure_ascii=False, indent=1))
print(pl.DataFrame(comp).drop("depois_sobre_2025_11_v15_3"))
