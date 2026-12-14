"""E9j, passo 5: em que etapa a chave contradicted_zero_comparative_rules age. O PR 107 passa a chave ao KnowledgeQuarters só em
QuarterlyResearch (etapa basic, integrada como round7); AdvancedResearch.factory (etapas legacy e current) não a passa.
Confere: (1) hash das partições de cada companhia por etapa, B contra C, nas duas visões; (2) hash de cada partição contra o
regeneration_checkpoints.json (as rodadas reapresentadas foram paradas na concatenação); (3) as células NA documented_window_not_reported
de A para C por integration_source (current = etapa que ignora a chave; round7 = basic).
Uso: python e9j_5_etapas.py <pasta estados> <pasta integracao> <pasta comparacao> <saida.json>"""
import hashlib, json, sys
from pathlib import Path
import polars as pl
c = pl.col
est, integ, comp, saida = (Path(a) for a in sys.argv[1:5])
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
res = {}
for v in ("pit", "restated"):
    for etapa in ("basic", "legacy", "current"):
        b = {f.stem: h(f) for f in (est / f"B_{v}/regeneracao/{etapa}/companies").glob("*.parquet")}
        cc = {f.stem: h(f) for f in (est / f"C_{v}/regeneracao/{etapa}/companies").glob("*.parquet")}
        res[f"{v}_{etapa}_B_igual_C"] = {"companhias": len(b), "iguais": sum(b[k] == cc.get(k) for k in b), "diferentes": sorted(k for k in b if b[k] != cc.get(k))}
    for e in ("A", "B", "C", "Cp"):
        for etapa in ("basic", "legacy", "current"):
            pasta = est / f"{e}_{v}/regeneracao/{etapa}"
            ck = json.loads((pasta / "regeneration_checkpoints.json").read_text())
            ruins = [k for k, x in ck.items() if h(pasta / "companies" / f"{k}.parquet") != x["hash"]]
            res.setdefault("checkpoints_conferem", {})[f"{e}_{v}_{etapa}"] = {"companhias": len(ck), "hash_diferente": ruins}
    def fonte(e):
        r = est / f"{e}_{v}/regeneracao/analytical_long.parquet"
        return r if r.exists() else sorted((integ / f"{e}_{v}/integration_partitions").glob("*.parquet"))
    t = pl.read_csv(comp / f"celulas_{v}_A_para_C.csv", infer_schema_length=0)
    na = t.filter(c("value_b").is_null() & c("reasons_b").str.contains("documented_window_not_reported"))
    src = pl.scan_parquet(fonte("C"), missing_columns="insert").select("company_id", "reference_date", "variable", "integration_source").collect()
    na = na.join(src, on=["company_id", "reference_date", "variable"], how="left")
    res[f"{v}_na_em_C_por_origem"] = dict(na.group_by("integration_source").len().iter_rows())
    todas = t.join(src, on=["company_id", "reference_date", "variable"], how="left")
    res[f"{v}_A_para_C_por_origem"] = dict(todas.group_by("integration_source").len().iter_rows())
    b2c = pl.read_csv(comp / f"celulas_{v}_B_para_C.csv", infer_schema_length=0).join(src, on=["company_id", "reference_date", "variable"], how="left")
    res[f"{v}_B_para_C_por_origem"] = dict(b2c.group_by("integration_source").len().iter_rows())
    na.write_csv(saida.parent / f"na_em_C_{v}.csv")
saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1))
