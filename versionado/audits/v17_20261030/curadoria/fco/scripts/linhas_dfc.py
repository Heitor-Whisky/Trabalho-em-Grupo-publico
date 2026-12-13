"""Para cada linha da triagem (>5 pp), compara na fonte CVM o comparativo do documento corrente com o original do ano anterior: total das tres atividades e maiores linhas. Nao muda dado."""
from pathlib import Path
import numpy as np, pandas as pd, polars as pl
HERE = Path(__file__).resolve().parents[1]
x = pd.read_parquet(HERE / "ponte_operandos.parquet")
x = x[x.dif_media.abs() > .05].rename(columns={"_ref": "ref_d"}).copy()
x["cvm"] = x.company_id.str.split("_").str[-1].astype(int)
d = (pl.read_parquet(HERE / "dfc_triagem.parquet").with_columns(pl.col("CD_CVM").cast(pl.Int64), pl.col("VL_CONTA").cast(pl.Float64, strict=False),
     pl.when(pl.col("ESCALA_MOEDA").str.to_uppercase().str.starts_with("MIL")).then(1000.0).otherwise(1.0).alias("esc"), pl.col("membro").str.contains("_con_").alias("con"), pl.col("membro").str.contains("DFC_MD").alias("md"))
     .with_columns((pl.col("VL_CONTA") * pl.col("esc") / 1e6).alias("v")))
d = d.to_pandas()
def pick(cvm, ref, ordem, kind):
    g = d[(d.CD_CVM == cvm) & (d.DT_REFER == ref) & (d.kind == kind) & (d.ORDEM_EXERC.str.startswith(ordem))]
    for con in (True, False):
        h = g[g.con == con]
        if len(h):
            h = h[h.VERSAO.astype(int) == h.VERSAO.astype(int).max()]
            if ordem == "PEN":
                pass
            return h.drop_duplicates("CD_CONTA", keep="last").set_index("CD_CONTA"), con
    return None, None
rows = []
for r in x.itertuples():
    ref = r.ref_d.strftime("%Y-%m-%d"); ref0 = r.ref12.strftime("%Y-%m-%d"); dec0 = f"{r.ref_d.year-1}-12-31"; dec1 = f"{r.ref_d.year}-12-31"
    a, ca = pick(r.cvm, ref, "PEN", "itr")     # comparativo no ITR corrente
    b, cb = pick(r.cvm, ref0, "ÚLT", "itr")    # original no ITR do ano anterior
    fy0, _ = pick(r.cvm, dec0, "ÚLT", "dfp")   # DFP do ano anterior
    fy1, _ = pick(r.cvm, dec1, "PEN", "dfp")   # comparativo da DFP seguinte
    o = dict(company_id=r.company_id, ticker=r.ticker, ref=ref, tem_comp=a is not None, tem_orig=b is not None, con_comp=ca, con_orig=cb)
    tot = lambda t, c: float(t.loc[c, "v"]) if t is not None and c in t.index else np.nan
    for c, n in (("6.01", "cfo"), ("6.02", "cfi"), ("6.03", "cff")):
        o[n + "_comp"], o[n + "_orig"] = tot(a, c), tot(b, c)
        o[n + "_fy0"], o[n + "_fy1"] = tot(fy0, c), tot(fy1, c)
    tops = ""
    if a is not None and b is not None:
        j = pd.concat([a.v.rename("c"), b.v.rename("o"), a.DS_CONTA], axis=1).dropna(subset=["c"])
        j = j[j.index.str.startswith("6.01.") & (j.index.str.count(r"\.") >= 2)]
        j["o"] = j.o.fillna(0); j["d"] = j.c - j.o
        j = j[~j.index.isin(["6.01.01", "6.01.02", "6.01.03"])]
        k = j.reindex(j.d.abs().sort_values(ascending=False).index).head(3)
        tops = " | ".join(f"{i} {str(s)[:38]}: {o_:,.0f}>{c_:,.0f}" for i, c_, o_, s in zip(k.index, k.c, k.o, k.DS_CONTA))
    o["maiores_linhas"] = tops
    rows.append(o)
t = pd.DataFrame(rows)
t.to_parquet(HERE / "fonte_cvm_triagem.parquet")
t["dn"] = (t.cfo_comp + t.cfi_comp + t.cff_comp) - (t.cfo_orig + t.cfi_orig + t.cff_orig)
for r in t.itertuples():
    print(r.ticker, r.ref[:7], f"cfo {r.cfo_orig:,.0f}>{r.cfo_comp:,.0f} cfi {r.cfi_orig:,.0f}>{r.cfi_comp:,.0f} cff {r.cff_orig:,.0f}>{r.cff_comp:,.0f} net {r.dn:,.0f}", "| FY", f"{r.cfo_fy0:,.0f}>{r.cfo_fy1:,.0f} cfi {r.cfi_fy0:,.0f}>{r.cfi_fy1:,.0f}", "|", r.maiores_linhas[:150])
