"""E9i: os falsos NA depois da data da regra. A regra curada não tem fim: vale de data_regra em diante. Se uma versão do documento do próprio
período entregue depois de data_regra volta a ter zero em todas as contas do bloco que ela traz, o próprio período passa a confirmar o zero, e o
NA de dali em diante seria falso. Para cada bloco da E9i: os estados do próprio período depois de data_regra (em cada entrega, a versão mais
recente entregue até ela, de qualquer documento do próprio período, como no gerador) e, em cada um, quantas contas do bloco traz e quantas não
zero. Caso = um estado com contas do bloco e nenhuma não zero. Também: estados sem nenhuma conta do bloco (a versão não traz a demonstração).
Uso: python e9i_reversao.py <worktree> <dir_e9i> <saida>"""
import json, runpy, sys
from pathlib import Path
import polars as pl
wt = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(wt))
from marketdata.live import zero_comparativo as zc  # noqa: E402
from marketdata.utils.paths import project_root  # noqa: E402
c = pl.col
e9i, saida = Path(sys.argv[2]), Path(sys.argv[3])
gen = runpy.run_path(str(wt / "versionado/audits/fase_e_20261213/e9h/e9h_regras_zero_comparativo.py"), run_name="e9i")
rule = json.loads((wt / "versionado/live/zero_comparativo.json").read_text("utf8"))
lin = pl.read_csv(e9i / "e9h_linhas.csv", infer_schema_length=0)
JAN = ["company_id", "statement_type", "consolidated", "currency", "start_date", "end_date"]
BLOCO = ["document_id", "filing_version", *JAN, "exercise_order"]
blocos = lin.group_by(BLOCO).agg(c("account_code").unique().alias("contas"), c("data_regra").first(), c("proprio_documento").first())
cias = blocos["company_id"].unique().to_list()
paths = gen["released"](project_root())
rows = pl.concat([pl.scan_parquet(p).filter(c("company_id").is_in(cias) & c("statement_type").is_in(rule["statements"])).select(zc.COLUMNS)
                  .with_columns(c("document_id").cast(pl.String), c("filing_version").cast(pl.Int64)).collect() for p in paths], how="vertical_relaxed")
rows = zc._shaped(rows.unique("canonical_id", keep="first", maintain_order=True))
own = (rows.filter(c("equity_column").fill_null("").eq("") & ~c("account_code").str.starts_with("3.99") & c("analytic_value").is_not_null()
                   & (c("exercise_order") == zc.CURRENT) & (c("reference_date") == c("end_date")) & (c("quality_status") == "available"))
       .with_columns(c("consolidated").cast(pl.String).str.to_lowercase(), c("start_date", "end_date").fill_null("")))
blocos = blocos.with_columns(c("consolidated").str.to_lowercase(), c("start_date", "end_date").fill_null(""))
casos, sem_contas, estados_total, diag = [], [], 0, []
for b in blocos.iter_rows(named=True):
    w = own.filter((c("company_id") == b["company_id"]) & (c("statement_type") == b["statement_type"]) & (c("consolidated") == b["consolidated"])
                   & (c("currency") == b["currency"]) & (c("start_date") == b["start_date"]) & (c("end_date") == b["end_date"])
                   & (c("document_id") != b["document_id"]))
    versoes = w.select("document_id", "filing_version", "filing_date").unique().sort("filing_date", "filing_version", "document_id")
    contas = set(b["contas"])
    diag.append((b["company_id"], b["document_id"], b["statement_type"], w.height, versoes.height, versoes["filing_date"].max() if versoes.height else None, b["data_regra"]))
    for f in sorted(d for d in versoes["filing_date"].unique().to_list() if d > b["data_regra"]):
        v = versoes.filter(c("filing_date") <= f).row(-1, named=True)
        estados_total += 1
        x = w.filter((c("document_id") == v["document_id"]) & (c("filing_version") == v["filing_version"]) & c("account_code").is_in(list(contas)))
        reg = {k: b[k] for k in BLOCO} | {"data_regra": b["data_regra"], "estado_em": f, "versao_doc": v["document_id"], "versao": v["filing_version"],
                                         "versao_entrega": v["filing_date"], "contas_do_bloco": len(contas), "contas_na_versao": x.height,
                                         "nao_zero": int((x["analytic_value"] != 0).sum())}
        if x.height == 0:
            sem_contas.append(reg)
        elif reg["nao_zero"] == 0:
            casos.append(reg)
res = {"blocos": blocos.height, "estados_do_proprio_depois_da_data_regra": estados_total, "casos_volta_a_zero": len(casos),
       "blocos_com_caso": len({(r["document_id"], r["filing_version"], r["statement_type"], r["consolidated"], r["start_date"], r["end_date"]) for r in casos}),
       "estados_sem_contas_do_bloco": len(sem_contas),
       "versoes_do_proprio_por_bloco": dict(pl.DataFrame(diag, schema=["company_id", "document_id", "statement_type", "linhas", "versoes", "ultima_entrega", "data_regra"],
                                                         orient="row").group_by("versoes").len().sort("versoes").iter_rows()),
       "blocos_com_versao_do_proprio_entregue_depois_da_data_regra": sum(1 for d in diag if d[5] and d[5] > d[6]), "casos": casos, "sem_contas": sem_contas[:50]}
pl.DataFrame(casos or None).write_csv(saida / "reversao_casos.csv") if casos else (saida / "reversao_casos.csv").write_text("nenhum caso\n", "utf8")
(saida / "reversao.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: v for k, v in res.items() if k not in ("casos", "sem_contas")}, ensure_ascii=False, indent=1, default=str))
print(casos[:10])
