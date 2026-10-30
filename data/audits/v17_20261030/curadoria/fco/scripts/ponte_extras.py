"""Extras da ponte: dif_nova (mesma base do ano anterior), companhias sem exercício em dezembro, distribuição de |dif| e receita TTM negativa. Não muda dado."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
d = pd.read_parquet(HERE / "ponte_linhas.parquet")
x = pd.read_parquet(HERE / "ponte_operandos.parquet")
x["fy_novo"] = x.fy_comp_next.fillna(x.cfo_exercicio_anterior)
x["ponte_nova"] = x.cfo_ytd_same_doc + x.fy_novo - x.cfo_ytd_same_doc_prior_year
x["dif_nova"] = (x.cfo_ttm - x.ponte_nova) / x.assets_average
x.to_parquet(HERE / "ponte_operandos.parquet")
y = x[x.dif_media.abs() > .05].sort_values(["company_id", "_ref"])
print("dif_nova |<=3pp| e revf>=1pp:", int(((y.dif_nova.abs() <= .03) & (y.rev_fy.abs() >= .01)).sum()))

# distribuicao
a = d.dif_media.abs().dropna()
print("n", len(a), "quantis", {q: round(float(a.quantile(q)) * 100, 2) for q in [.5, .75, .9, .95, .975, .99, .995, .999]})
print("exato zero (<1e-6):", int((a < 1e-6).sum()), " >0.1pp:", int((a > .001).sum()))
bins = [.001, .005, .01, .02, .03, .04, .05, .06, .08, .10, .15, .20, .5, 100]
print(pd.cut(a, bins).value_counts().sort_index().to_string())
for t in [.03, .05, .08, .10]:
    s = d[d.dif_media.abs() > t]
    print(t, "linhas", len(s), "cias", s.company_id.nunique(), "ampl", int(s.complete_ampliado.sum()), "merc", int(s.complete_mercado.sum()), "basico", int(s.complete_basico.sum()), "fim", s.formation_date.astype(str).str[:4].value_counts().head(3).to_dict())
b = d[d.complete_ampliado]
print("sd cfo_assets_pct_winsor ampl", round(b.cfo_assets_pct_winsor.std(), 2), "iqr", round(b.cfo_assets_pct_winsor.quantile(.75) - b.cfo_assets_pct_winsor.quantile(.25), 2), "dp por data", round(b.groupby("formation_date").cfo_assets_pct_winsor.std().median(), 2))
# 3 a 5 pp: mesma assinatura?
band = x[(x.dif_media.abs() > .03) & (x.dif_media.abs() <= .05)]
print("banda 3-5pp", len(band), "cias", band.company_id.nunique(), "revf>=1pp", int((band.rev_fy.abs() >= .01).sum()), "dif_nova<=3pp e revf", int(((band.dif_nova.abs() <= .03) & (band.rev_fy.abs() >= .01)).sum()), "route", band.cfo_ttm__route_class.value_counts().to_dict())
# nao dezembro
pc = ["company_id", "reference_date", "document_type", "cfo_ttm", "cfo_ytd_same_doc", "cfo_ytd_same_doc_prior_year", "revenue_ttm", "assets_average"]
p = pd.read_parquet(ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet", columns=[c for c in pc if c != "assets_average"])
p["_ref"] = pd.to_datetime(p.reference_date)
dfp = p[p.document_type.eq("DFP")]
nd = dfp[dfp._ref.dt.month != 12].company_id.unique()
print("companhias com DFP fora de dezembro", len(nd))
rows = []
for c, g in d[d.company_id.isin(nd) & d.document_type.eq("ITR")].rename(columns={"_ref": "ref_d"}).groupby("company_id"):
    f = dfp[dfp.company_id.eq(c) & dfp.cfo_ytd_same_doc.notna()].sort_values("_ref")
    for r in g.itertuples():
        prev = f[f._ref < r.ref_d]
        if prev.empty or pd.isna(r.cfo_ytd_same_doc) or pd.isna(r.cfo_ytd_same_doc_prior_year):
            continue
        fy = prev.iloc[-1]
        if (r.ref_d - fy._ref).days > 370:
            continue
        pon = r.cfo_ytd_same_doc + fy.cfo_ytd_same_doc - r.cfo_ytd_same_doc_prior_year
        rows.append(dict(company_id=c, name=r.name, ticker=r.ticker, formation_date=str(r.formation_date)[:10], reference_date=str(r.reference_date)[:10], ttm=r.cfo_ttm, ponte=pon, fy=fy.cfo_ytd_same_doc, ytd=r.cfo_ytd_same_doc, comp=r.cfo_ytd_same_doc_prior_year, ativo=r.assets_average, dif=(r.cfo_ttm - pon) / r.assets_average,
                         ampl=r.complete_ampliado, merc=r.complete_mercado))
n = pd.DataFrame(rows)
n.to_parquet(HERE / "ponte_nao_dezembro.parquet")
print("linhas nao dez", len(n), ">5pp", int((n.dif.abs() > .05).sum()))
pd.set_option("display.width", 200, "display.max_columns", 20, "display.max_colwidth", 22)
print((n[n.dif.abs() > .05].assign(ttm=lambda v: v.ttm / 1e6, ponte=lambda v: v.ponte / 1e6, dif=lambda v: v.dif * 100)[["ticker", "formation_date", "reference_date", "ttm", "ponte", "dif", "ampl", "merc"]]).to_string(float_format=lambda v: f"{v:,.1f}", index=False))
# receita TTM negativa
d["rev_ponte"] = d.revenue_ytd_same_doc + d.rev_exercicio_anterior - d.revenue_ytd_same_doc_prior_year
g = d[d.revenue_ttm.lt(0)].sort_values(["company_id", "formation_date"])
print("receita ttm negativa", len(g), g.company_id.nunique())
print(g.assign(fd=g.formation_date.astype(str).str[:10], ref=g.reference_date.astype(str).str[:10], rt=g.revenue_ttm / 1e6, rp=g.rev_ponte / 1e6, ry=g.revenue_ytd_same_doc / 1e6, rc=g.revenue_ytd_same_doc_prior_year / 1e6, fy=g.rev_exercicio_anterior / 1e6)[["ticker", "fd", "ref", "document_type", "rt", "rp", "ry", "rc", "fy", "complete_ampliado", "complete_mercado"]].to_string(float_format=lambda v: f"{v:,.1f}", index=False))
g.to_parquet(HERE / "receita_negativa.parquet")
