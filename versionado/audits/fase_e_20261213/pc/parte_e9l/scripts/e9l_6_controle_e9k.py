"""E9l, controle: o estado C da E9l (master 49c129a, em 3 lotes) contra o estado C da E9k (b958e45, as 33 companhias da E9i juntas), nas 33
companhias comuns. O código do motor é o mesmo (o squash do PR 107 não muda marketdata/ entre b958e45 e 49c129a); as células têm de ser iguais.
Uso: python e9l_6_controle_e9k.py <pasta e9l> <pasta e9k> <saida.json>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
base, e9k, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
K = ["company_id", "reference_date", "variable"]
res = {}
for visao in ("pit", "restated"):
    out = {}
    for lote in sorted((base / "estados").glob(f"C_{visao}_l*")):
        p = lote / "regeneracao/integration_partitions" if (lote / "regeneracao/analytical_long.parquet").exists() else base / "integracao" / lote.name / "integration_partitions"
        out.update({f.stem: f for f in p.glob("BR_CVM_*.parquet")})
    r = e9k / f"estados/C_{visao}/regeneracao/analytical_long.parquet"
    k = pl.scan_parquet(r) if r.exists() else pl.scan_parquet(sorted((e9k / f"integracao/C_{visao}/integration_partitions").glob("*.parquet")), missing_columns="insert")
    k = k.select(*K, "value", "status", c("reasons").list.sort().list.join(",").alias("reasons")).collect()
    comuns = sorted(set(k["company_id"].unique().to_list()) & set(out))
    l = pl.concat([pl.scan_parquet(out[x]).select(*K, "value", "status", c("reasons").list.sort().list.join(",").alias("reasons")).collect() for x in comuns], how="vertical_relaxed")
    k = k.filter(c("company_id").is_in(comuns))
    j = k.join(l, on=K, how="full", coalesce=True, suffix="_l")
    dif = j.filter(~((c("value") == c("value_l")) | (c("value").is_null() & c("value_l").is_null())).fill_null(False) | (c("status") != c("status_l")).fill_null(True) | (c("reasons") != c("reasons_l")).fill_null(True))
    res[visao] = {"companhias_comuns": len(comuns), "celulas_e9k": k.height, "celulas_e9l": l.height, "diferentes": dif.height,
                  "exemplos": dif.head(10).rows(), "por_variavel": dict(dif.group_by("variable").len().sort("len", descending=True).head(20).iter_rows())}
saida.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1, default=str)[:3000])
