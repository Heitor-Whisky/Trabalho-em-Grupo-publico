"""E9l, passo 7: as substituições de D por prefixo antigo em que ficou outro documento e não há linha do próprio período no mesmo escopo
(consolidado/individual). Para cada par (zero, candidato que ficou): a linha do próprio período no outro escopo (mesma conta e janela,
data de referência = fim da janela, entregue até o corte, sem marca MECHANICAL_ZERO_), o valor dela e se é igual ao do candidato que ficou.
Uso: python e9l_7_outros.py <pasta e9l>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
base = Path(sys.argv[1]); comp = base / "comparacao"
marcadas = set(pl.read_csv(base / "linhas_marcadas_por_prefixo.csv")["canonical_id"].to_list())
V = Path("C:/motor_execucoes/vivo_rodada5/insumos")
res, todas = {}, []
for visao in ("pit", "restated"):
    suf = "" if visao == "pit" else "_reapresentado"
    s = pl.read_csv(comp / f"substituicoes_{visao}_D.csv", infer_schema_length=0).filter(
        c("prefixo_zero").str.contains("COMPARATIVE|WINDOW") & c("classe").is_in(["outro_documento", "outro_zero_nao_marcado"]))
    emp = s["company_id"].unique().to_list()
    a = pl.concat([pl.scan_parquet(V / f"{x}_candidate_accounts_v17{suf}.parquet").filter(c("company_id").is_in(emp)).select(
        "canonical_id", "company_id", "document_key", "reference_date", "filing_version", "filing_date", "statement_type", "account_code", "consolidated", "start_date", "end_date", "analytic_value").collect()
        for x in ("basic", "legacy", "current")]).unique("canonical_id")
    por_id = {r["canonical_id"]: r for r in a.iter_rows(named=True)}
    linhas = []
    for r in s.unique(["company_id", "reference_date", "variable", "zero", "ganhou"]).iter_rows(named=True):
        w = por_id[r["ganhou"]]
        outro = a.filter((c("company_id") == w["company_id"]) & (c("statement_type") == w["statement_type"]) & (c("account_code") == w["account_code"])
                         & (c("consolidated") != w["consolidated"]) & c("start_date").eq_missing(w["start_date"]) & (c("end_date") == w["end_date"])
                         & (c("reference_date") == w["end_date"]) & (c("filing_date") <= r["corte"]) & ~c("canonical_id").is_in(list(marcadas))).sort("filing_date", "filing_version")
        p = outro.row(-1, named=True) if outro.height else None
        mesmo = a.filter((c("company_id") == w["company_id"]) & (c("statement_type") == w["statement_type"]) & (c("account_code") == w["account_code"])
                         & (c("consolidated") == w["consolidated"]) & c("start_date").eq_missing(w["start_date"]) & (c("end_date") == w["end_date"]) & (c("reference_date") == w["end_date"]))
        vg = float(w["analytic_value"]) if w["analytic_value"] is not None else None
        vp = float(p["analytic_value"]) if p and p["analytic_value"] is not None else None
        linhas.append({"visao": visao, **{k: r[k] for k in ("company_id", "reference_date", "variable", "corte", "doc_zero", "doc_ganhou", "conta", "janela")}, "valor_ganhou": vg,
                       "proprio_mesmo_escopo_existe": mesmo.height > 0, "proprio_mesmo_escopo_marcado": bool(mesmo.height) and all(x in marcadas for x in mesmo["canonical_id"]),
                       "doc_proprio_outro_escopo": p["document_key"] if p else None, "escopo_proprio": None if not p else ("C" if p["consolidated"] else "I"),
                       "valor_proprio_outro_escopo": vp, "igual": vg == vp if p else None})
    t = pl.DataFrame(linhas, infer_schema_length=None); todas.append(t)
    res[visao] = {"pares": t.height, "celulas": t.select("company_id", "reference_date", "variable").unique().height,
                  "proprio_mesmo_escopo_existe": int(t["proprio_mesmo_escopo_existe"].sum()), "proprio_mesmo_escopo_so_marcado": int(t["proprio_mesmo_escopo_marcado"].sum()),
                  "com_proprio_no_outro_escopo": t.filter(c("doc_proprio_outro_escopo").is_not_null()).height,
                  "igual_ao_proprio_no_outro_escopo": t.filter(c("igual") == True).height, "diferente": t.filter(c("igual") == False).height,
                  "sem_proprio_em_escopo_algum": t.filter(c("doc_proprio_outro_escopo").is_null()).height,
                  "por_companhia": {f"{a_}|{b}|{d}": n for a_, b, d, n in t.group_by("company_id", "doc_ganhou", "escopo_proprio").len().sort("company_id").iter_rows()},
                  "diferentes": t.filter(c("igual") == False).select("company_id", "conta", "janela", "valor_ganhou", "valor_proprio_outro_escopo").unique().rows()}
pl.concat(todas, how="diagonal_relaxed").write_csv(comp / "outros_documentos_D.csv")
(comp / "outros_documentos_D.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
