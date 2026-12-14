"""E9k, passo 5: em que etapa a chave age com o b958e45 (na E9j, só na basic), e por que as células ficam NA em C.
(1) hash das partições de cada companhia por etapa, B (E9j) contra C (E9k), nas duas visões; (2) hash de cada partição de C contra o
regeneration_checkpoints.json; (3) células de A para C por etapa de origem (integration_source: current = etapas legacy/current; round7 = basic),
e as NA documented_window_not_reported em C por origem e por grupo (same_doc, 020540 antes de 2011, outras).
Uso: python e9k_5_etapas.py <estados E9j> <estados E9k> <integracao E9k> <comparacao E9k> <saida.json>"""
import hashlib, json, sys
from pathlib import Path
import polars as pl
c = pl.col
estj, estk, integ, comp, saida = (Path(a) for a in sys.argv[1:6])
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
res = {}
K = ["company_id", "reference_date", "variable"]
for v in ("pit", "restated"):
    for etapa in ("basic", "legacy", "current"):
        b = {f.stem: h(f) for f in (estj / f"B_{v}/regeneracao/{etapa}/companies").glob("*.parquet")}
        cc = {f.stem: h(f) for f in (estk / f"C_{v}/regeneracao/{etapa}/companies").glob("*.parquet")}
        res[f"{v}_{etapa}_B_igual_C"] = {"companhias": len(b), "iguais": sum(b[k] == cc.get(k) for k in b), "diferentes": sorted(k for k in b if b[k] != cc.get(k))}
        pasta = estk / f"C_{v}/regeneracao/{etapa}"
        ck = json.loads((pasta / "regeneration_checkpoints.json").read_text())
        res.setdefault("checkpoints_conferem", {})[f"C_{v}_{etapa}"] = {"companhias": len(ck), "hash_diferente": [k for k, x in ck.items() if h(pasta / "companies" / f"{k}.parquet") != x["hash"]]}
    r = estk / f"C_{v}/regeneracao/analytical_long.parquet"
    fonte = r if r.exists() else sorted((integ / f"C_{v}/integration_partitions").glob("*.parquet"))
    src = pl.scan_parquet(fonte, missing_columns="insert").select(*K, "integration_source").collect()
    t = pl.read_csv(comp / f"celulas_{v}_A_para_C.csv", infer_schema_length=0).join(src, on=K, how="left")
    res[f"{v}_A_para_C_por_origem"] = dict(t.group_by("integration_source").len().iter_rows())
    na = t.filter(c("value_b").is_null() & c("reasons_b").str.contains("documented_window_not_reported")).with_columns(
        pl.when(c("variable").str.contains("same_doc")).then(pl.lit("same_doc")).when(c("company_id") == "BR_CVM_020540").then(pl.lit("020540")).otherwise(pl.lit("outra")).alias("grupo"))
    res[f"{v}_na_em_C"] = na.height
    res[f"{v}_na_em_C_por_origem_e_grupo"] = {f"{a}|{b}": n for a, b, n in na.group_by("integration_source", "grupo").len().sort("integration_source", "grupo").iter_rows()}
    na.write_csv(saida.parent / f"na_em_C_{v}.csv")
saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps({k: (v if "B_igual_C" not in k else (v["iguais"], v["diferentes"])) for k, v in res.items() if k != "checkpoints_conferem"}, ensure_ascii=False, indent=1))
print("checkpoints ok:", all(not x["hash_diferente"] for x in res["checkpoints_conferem"].values()))
