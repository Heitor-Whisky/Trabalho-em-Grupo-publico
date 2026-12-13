"""Mede, para as barras fortes, o retorno documental da janela e as formacoes de momento que contem a barra. Nao muda dado. Escreve medidas_barras_fortes.parquet."""
import json, sys
from pathlib import Path
import polars as pl
ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
F = ROOT / "data/audits/formacao_v16_2_20261030"
cfg = json.loads((F / "formacao_v16_2.json").read_text("utf8"))
paths = [(F / p).resolve() for p in cfg["inputs"]["signal_reference_series"]]
q = pl.read_parquet(HERE / "fila_barras.parquet").filter(pl.col("ln_yahoo").abs() > 0.10)
RATIO = {("CTSA3.B3", "2022-11-17"): .25, ("JFEN3.B3", "2018-04-05"): .1, ("JFEN3.B3", "2023-02-22"): .2, ("LUPA3.B3", "2015-06-18"): .002, ("NEXP3.B3", "2018-09-18"): .1, ("OIBR3.B3", "2014-12-22"): .1,
         ("OIBR3.B3", "2024-06-17"): .1, ("PDGR3.B3", "2023-03-06"): .01, ("PDGR3.B3", "2025-02-28"): .008, ("RCSL4.B3", "2015-08-10"): 1 / 75, ("RCSL4.B3", "2017-10-25"): .4, ("RCSL4.B3", "2018-01-26"): 1 / 3,
         ("RSID3.B3", "2014-11-21"): .2, ("VIVR3.B3", "2016-05-02"): .01, ("VIVR3.B3", "2019-04-15"): .1, ("DXCO3.B3", "2014-04-23"): 1.1, ("DEXP3.B3", "2011-08-09"): 2.0}
syms = q["b3_symbol"].unique().to_list()
s = pl.concat([pl.scan_parquet(p).filter(pl.col("provider_symbol").is_in(syms)).select("provider_symbol", "date", "close_raw", "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason").collect() for p in paths])
ret = pl.read_parquet(F / "resultado/retornos_formacao.parquet").filter(pl.col("horizon_months") == 3)
pan = pl.read_parquet(F / "resultado/painel_formacao.parquet").select("company_id", "formation_date", "ticker", "provider_symbol", "mom_12_1", "mom_start_date", "mom_end_date", "mom_adjustment")
base = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id", "formation_date"]).with_columns(pl.col("formation_date").cast(pl.Date), pl.lit(True).alias("b"))
pan = pan.join(base, on=["company_id", "formation_date"], how="left")
rows = []
for r in q.iter_rows(named=True):
    w = ret.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"])).row(0, named=True)
    b = s.filter(pl.col("provider_symbol") == r["b3_symbol"])
    e0 = b.filter(pl.col("date") == r["entry"])["close_raw"]; e1 = b.filter(pl.col("date") == r["exit"])["close_raw"]
    inside = b.filter((pl.col("date") > r["entry"]) & (pl.col("date") <= r["exit"])).sort("date")
    doc = RATIO.get((r["b3_symbol"], str(r["date"])))
    factor = 1.0; cash = 0.0
    for x in inside.iter_rows(named=True):
        if x["date"] == r["date"] and doc:
            factor *= doc
        elif x["share_ratio"] and x["share_ratio"] != 1.0:
            factor *= x["share_ratio"]
        if x["cash_per_share"]:
            cash += x["cash_per_share"] * factor
    outras = inside.filter(pl.col("break_reason").is_not_null() & (pl.col("date") != r["date"])).height
    Rdoc = ((e1[0] * factor + cash) / e0[0] - 1) if e0.len() and e1.len() and e0[0] and e1[0] else None
    m = pan.filter((pl.col("company_id") == r["company_id"]) & pl.col("mom_12_1").is_not_null() & (pl.col("mom_start_date") < r["date"]) & (pl.col("mom_end_date") >= r["date"]))
    mb = m.filter(pl.col("b").fill_null(False))
    rows.append(dict(b3=r["b3_symbol"], company_id=r["company_id"], data=str(r["date"]), f=str(r["formation_date"]), entry=str(r["entry"]), exit=str(r["exit"]), base=r["na_base"], r_atual=w["return_yahoo_adj"], r_orig=w["return_original"], e0=e0[0] if e0.len() else None, e1=e1[0] if e1.len() else None,
                     fator=factor, caixa=cash, outras_quebras=outras, r_doc=Rdoc, n_mom=m.height, n_mom_base=mb.height, mom_f=";".join(str(d) for d in m.sort("formation_date")["formation_date"].to_list()), mom_sem_ajuste=mb.filter(pl.col("mom_adjustment").is_null()).height))
out = pl.DataFrame(rows, infer_schema_length=None)
out.write_parquet(HERE / "medidas_barras_fortes.parquet")
for r in out.iter_rows(named=True):
    print(r["b3"], r["data"], "f", r["f"], "base" if r["base"] else "fora", "e0", r["e0"], "e1", r["e1"], "fat %.4f cx %.3f" % (r["fator"], r["caixa"]), "out", r["outras_quebras"], "atual %.4f" % r["r_atual"], "doc", None if r["r_doc"] is None else round(r["r_doc"], 4), "dif_pp", None if r["r_doc"] is None else round(100 * (r["r_doc"] - r["r_atual"]), 2), "mom", r["n_mom"], r["n_mom_base"], r["mom_sem_ajuste"])
