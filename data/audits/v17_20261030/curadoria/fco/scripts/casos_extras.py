"""Leitura direta nos ZIPs da CVM de casos fora da ponte de dezembro (Pettenati, Agro, Estrela) e da receita negativa (AES Tiete, Gafisa). Nao muda dado."""
import io, json, zipfile
from pathlib import Path
import pandas as pd, polars as pl
ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/research/round3/raw"
b = pd.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id", "ticker", "formation_date", "reference_date", "revenue_ttm", "revenue_growth_pct", "revenue_growth_pct_winsor", "asset_turnover", "complete_ampliado", "complete_mercado", "assets_average", "quebra_comparabilidade_crescimento"])
ids = {t: b[b.ticker == t].company_id.iloc[0] for t in ["PTNT4", "AGRO3", "ESTR4", "TIET11", "GFSA3"]}
print(ids)
def rd(kind, y, stmt):
    z = zipfile.ZipFile(RAW / f"{kind}_cia_aberta_{y}.zip")
    out = []
    for n in z.namelist():
        if any(s in n for s in stmt) and ("_con_" in n or "_ind_" in n):
            d = pl.read_csv(io.BytesIO(z.read(n)), separator=";", encoding="latin1", infer_schema_length=0, truncate_ragged_lines=True, quote_char=None)
            out.append(d.with_columns(pl.lit(n).alias("m")))
    return pl.concat(out, how="diagonal")
def show(tag, d, cvm, ref, conta):
    x = d.filter((pl.col("CD_CVM").cast(pl.Int64) == cvm) & (pl.col("DT_REFER") == ref) & pl.col("CD_CONTA").is_in(conta) & pl.col("m").str.contains("_con_"))
    print(tag, cvm, ref, [(c, o[:3], i, f, v, e[:3], m.split("_")[-3]) for c, o, i, f, v, e, m in x.select("CD_CONTA", "ORDEM_EXERC", "DT_INI_EXERC", "DT_FIM_EXERC", "VL_CONTA", "ESCALA_MOEDA", "m").iter_rows()])
t = int(ids["TIET11"].split("_")[-1]); g = int(ids["GFSA3"].split("_")[-1]); pt = int(ids["PTNT4"].split("_")[-1]); ag = int(ids["AGRO3"].split("_")[-1]); es = int(ids["ESTR4"].split("_")[-1])
for y, r in [(2015, "2015-06-30"), (2016, "2016-06-30")]:
    show("TIET", rd("itr", y, ["DRE"]), t, r, ["3.01"])
show("TIET dfp", rd("dfp", 2015, ["DRE"]), t, "2015-12-31", ["3.01"])
for y, r in [(2016, "2016-09-30"), (2017, "2017-09-30")]:
    show("GFSA", rd("itr", y, ["DRE"]), g, r, ["3.01"])
show("GFSA dfp", rd("dfp", 2016, ["DRE"]), g, "2016-12-31", ["3.01"])
for y, refs in [(2024, ["2024-12-31"]), (2025, ["2025-12-31", "2025-03-31", "2025-09-30"])]:
    d = rd("itr", y, ["DFC"])
    for r in refs:
        show("PTNT", d, pt, r, ["6.01", "6.02", "6.03"])
for y in (2024, 2025):
    d = rd("dfp", y, ["DFC"])
    show("PTNT dfp", d, pt, f"{y}-06-30", ["6.01", "6.02", "6.03"])
for y, refs in [(2012, ["2012-09-30", "2012-12-31"]), (2013, ["2013-09-30", "2013-12-31"]), (2014, ["2014-03-31"])]:
    d = rd("itr", y, ["DFC"])
    for r in refs:
        show("AGRO", d, ag, r, ["6.01", "6.02", "6.03"])
b["fd"] = b.formation_date.astype(str).str[:10]
for tk, a, z in [("TIET11", "2016-03-31", "2017-12-31"), ("GFSA3", "2017-06-30", "2018-12-31")]:
    x = b[(b.ticker == tk) & (b.fd >= a) & (b.fd <= z)]
    print(x[["ticker", "fd", "reference_date", "revenue_ttm", "revenue_growth_pct", "revenue_growth_pct_winsor", "asset_turnover", "complete_ampliado", "quebra_comparabilidade_crescimento"]].assign(reference_date=lambda v: v.reference_date.astype(str).str[:10], revenue_ttm=lambda v: v.revenue_ttm / 1e6).round(2).to_string(index=False))
n = pd.read_parquet(HERE / "ponte_nao_dezembro.parquet")
print(len(n), int((n.dif.abs() > .05).sum()), n[n.dif.abs() > .05][["ticker", "reference_date", "ttm", "ponte", "ytd", "comp", "fy", "dif"]].assign(ttm=lambda v: v.ttm / 1e6, ponte=lambda v: v.ponte / 1e6, ytd=lambda v: v.ytd / 1e6, comp=lambda v: v.comp / 1e6, fy=lambda v: v.fy / 1e6, dif=lambda v: v.dif * 100).round(1).to_string(index=False))
c = json.loads((ROOT / "data/exports/mestrado_didatico_v16_2_20261030/config_used.json").read_text("utf8"))
print([f for f in c["features"] if f.get("name") in ("revenue_growth_pct", "asset_turnover")][:2])
