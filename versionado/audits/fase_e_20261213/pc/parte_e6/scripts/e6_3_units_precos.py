"""E6, item 3: controle pelos preços das units que o registro deixou sem conferência ou na curadoria (CTAX11 1 ON + 4 PN; KROT11 1 ON + 6 PN),
com a composição lida nos estatutos (pasta própria dos downloads). Por ano: pregões em que a unit e as duas classes negociam no lote padrão,
desvio mediano de (ON + n×PN)/unit − 1, e a parte da unit no volume do emissor.
Uso: python e6_3_units_precos.py <cotahist_parquet> <saida>"""
import sys
from pathlib import Path
import polars as pl
c = pl.col
cot = pl.read_parquet(sys.argv[1], columns=["data", "codbdi", "codneg", "preult", "totneg", "voltot"]).filter(c("codbdi") == "02", c("totneg") > 0)
out = []
for raiz, n in (("CTAX", 4), ("KROT", 6)):
    p = {k: cot.filter(c("codneg") == f"{raiz}{k}").select("data", c("preult").alias(f"p{k}"), c("voltot").alias(f"v{k}")) for k in ("3", "4", "11")}
    j = p["11"].join(p["3"], on="data").join(p["4"], on="data").with_columns(((c("p3") + n * c("p4")) / c("p11") - 1).alias("desvio"))
    vol = cot.filter(c("codneg").is_in([f"{raiz}3", f"{raiz}4", f"{raiz}11"])).group_by(c("data").dt.year().alias("ano")).agg(
        (c("voltot").filter(c("codneg") == f"{raiz}11").sum() / c("voltot").sum()).alias("parte_unit_no_volume"))
    a = j.group_by(c("data").dt.year().alias("ano")).agg(pl.len().alias("pregoes_os_tres"), c("desvio").median().alias("desvio_mediano"),
                                                         c("desvio").abs().median().alias("desvio_abs_mediano")).join(vol, on="ano", how="left")
    for r in a.sort("ano").iter_rows(named=True):
        out.append({"unit": f"{raiz}11", "composicao": f"1 ON + {n} PN"} | r)
o = pl.DataFrame(out)
o.write_csv(Path(sys.argv[2]) / "e6_3_units_precos.csv")
for r in o.rows():
    print(r)
