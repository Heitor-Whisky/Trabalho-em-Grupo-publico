"""E9g, passo 4: resumo das células atingidas (passo 3) por tipo de zero, e dos zeros sem documento do próprio período: se o próprio período
tem documento nos insumos (só a conta falta) ou não tem documento nenhum (janela anterior ao painel, por exemplo 2009). Também confere as 4
células da E9b. Saídas: e9g_resumo.json, e9g_desmentidos_<visao>.csv (as chaves com zero desmentido). Uso: python e9g_4_resumo.py <trilha> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
res = {}
for visao, suf in (("pit", ""), ("restated", "_reapresentado")):
    docs = pl.read_parquet(trilha / "insumos" / f"documents_v16{suf}.parquet").select("company_id", c("reference_date").cast(pl.Utf8).str.slice(0, 10)).unique()
    z = pl.read_parquet(saida / f"e9g_zeros_{visao}.parquet").filter(c("confirmacao") != "confirmado")
    z = z.join(docs.with_columns(pl.lit(True).alias("proprio_tem_documento")), left_on=["company_id", "end_date"], right_on=["company_id", "reference_date"], how="left")
    z = z.with_columns(c("proprio_tem_documento").fill_null(False))
    tipo = dict(z.select("canonical_id", pl.when(c("confirmacao") == "desmentido").then(pl.lit("desmentido"))
                         .when(c("proprio_tem_documento")).then(pl.lit("sem_proprio_conta_ausente")).otherwise(pl.lit("sem_proprio_sem_documento"))).iter_rows())
    # o passo 3 rodou com a versão do passo 2 sem nulls_equal (balanço todo "sem_proprio"): o conjunto de células dele contém o correto;
    # aqui cada zero é reclassificado pelo passo 2 corrigido e sai a célula cujos zeros são todos confirmados
    d = pl.read_parquet(saida / f"e9g_celulas_{visao}.parquet").with_columns(
        c("zeros").list.eval(pl.element().replace_strict(tipo, default=None)).list.drop_nulls().alias("t"))
    d = d.filter(c("t").list.len() > 0)
    d = d.with_columns(pl.when(c("t").list.contains("desmentido")).then(pl.lit("desmentido"))
                       .when(c("t").list.contains("sem_proprio_conta_ausente")).then(pl.lit("sem_proprio_conta_ausente"))
                       .otherwise(pl.lit("sem_proprio_sem_documento")).alias("pior"))
    des = d.filter(c("pior") == "desmentido").select("company_id", "reference_date", "knowledge_date", "variable", "value", "formula",
                                                      c("zeros").list.join(" "), "controle_existente_marcou")
    des.write_csv(saida / f"e9g_desmentidos_{visao}.csv")
    e9b = d.filter(c("company_id").is_in(["BR_CVM_020540", "BR_CVM_023140"]) & c("variable").is_in(["equity_total", "equity_controlling"]))
    res[visao] = {"celulas": d.height, "companhias": d["company_id"].n_unique(), "celulas_por_tipo": dict(d.group_by("pior").len().iter_rows()),
                  "companhias_por_tipo": dict(d.group_by("pior").agg(c("company_id").n_unique()).iter_rows()),
                  "desmentido_valor_nulo": des.filter(c("value").is_null()).height, "desmentido_valor_zero": des.filter(c("value") == 0).height,
                  "desmentido_ja_marcado_por_controle": int(des["controle_existente_marcou"].sum()),
                  "zeros_sem_proprio_por_ano_da_janela": dict(sorted(z.filter(c("confirmacao") == "sem_proprio").group_by(c("end_date").str.slice(0, 4)).len().iter_rows())),
                  "celulas_e9b_achadas": e9b.select("reference_date", "variable", "pior").rows()}
    print(visao, json.dumps(res[visao], ensure_ascii=False, default=str))
(saida / "e9g_resumo.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
