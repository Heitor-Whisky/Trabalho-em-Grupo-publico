"""Independent re-implementation of the round14 impact estimate, plus endpoint (entry/exit traded) flags."""
import sys, calendar as cal
from bisect import bisect_left
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import polars as pl
from common import ROOT, R14, full_sheet, cache, selection

OUT = Path(__file__).parent
pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40)
pl.Config.set_tbl_formatting("ASCII_MARKDOWN"); pl.Config.set_tbl_hide_column_data_types(True)
SAME = ["02", "05", "06", "07", "08", "58"]

sel = selection()
sixty = sel.filter(~pl.col("included"))["company_id"].to_list()
s277 = sel.filter(pl.col("included"))["company_id"].to_list()
rec = [c for c in sixty if c not in ("BR_CVM_021725", "BR_CVM_015423")]
assert len(rec) == 58
sh = full_sheet().filter(pl.col("cid").is_in(sixty + s277))
q = cache()
kq = sh.select("cid", "ticker", "isin").unique().join(q, on=["ticker", "isin"]).filter(pl.col("bdi").is_in(SAME))
# inside original intervals
iv = sh.select("cid", "ticker", "isin", "primeiro_pregao", "ultimo_pregao")
kq = kq.with_row_index("r")
ins = kq.join(iv, on=["cid", "ticker", "isin"]).filter(pl.col("date").is_between("primeiro_pregao", "ultimo_pregao"))["r"].unique()
kq = kq.with_columns(pl.col("r").is_in(ins.implode()).alias("inside"))

# isolated prints, own implementation
odd = []
for (c, t, i), g in kq.sort("date").group_by(["cid", "ticker", "isin"], maintain_order=True):
    ds, cl = g["date"].to_list(), g["close"].to_list()
    runs, cur = [], [0]
    for k in range(1, len(ds)):
        if (ds[k] - ds[k - 1]).days > 180:
            runs.append(cur); cur = []
        cur.append(k)
    runs.append(cur)
    med = [sorted(cl[k] for k in r)[len(r) // 2] if len(r) % 2 else sum(sorted(cl[k] for k in r)[len(r) // 2 - 1:len(r) // 2 + 1]) / 2 for r in runs]
    for n, r in enumerate(runs):
        if len(r) > 2 or len(runs) == 1:
            continue
        gb = (ds[r[0]] - ds[runs[n - 1][-1]]).days if n > 0 else None
        ga = (ds[runs[n + 1][0]] - ds[r[-1]]).days if n + 1 < len(runs) else None
        nb = med[n - 1] if (ga is None or (gb is not None and gb <= ga)) else med[n + 1]
        if med[n] > 0 and nb > 0 and max(med[n] / nb, nb / med[n]) > 3:
            odd += [(c, t, i, ds[k]) for k in r]
oddf = pl.DataFrame(odd, schema=["cid", "ticker", "isin", "date"], orient="row")
oddf = oddf.join(kq.filter(~pl.col("inside")).select("cid", "ticker", "isin", "date").unique(), on=["cid", "ticker", "isin", "date"], how="semi")
print("isolated prints (outside original intervals):"); print(oddf.with_columns(pl.col("cid").is_in(sixty).alias("is60")))
same = kq.join(oddf, on=["cid", "ticker", "isin", "date"], how="anti")

# windows (gap > 365), all years
w = (same.select("cid", "ticker", "isin", "date").unique().sort("cid", "ticker", "isin", "date")
     .with_columns(((pl.col("date") - pl.col("date").shift().over("cid", "ticker", "isin")).dt.total_days().gt(365).fill_null(True))
                   .cast(pl.Int64).cum_sum().over("cid", "ticker", "isin").alias("w"))
     .group_by("cid", "ticker", "isin", "w").agg(pl.col("date").min().alias("s"), pl.col("date").max().alias("e")))
# compare with intervalos_revisados (2011-2025 only in the file)
rv = pl.read_parquet(R14 / "intervalos_revisados.parquet")
print("intervalos_revisados columns", rv.columns, rv.height)

calendar = sorted(pl.read_parquet(ROOT / "data/audits/formacao_v8_20261002/resultado/calendario.parquet")["date"].to_list())


def ybefore(d):
    return d.replace(year=d.year - 1, day=min(d.day, cal.monthrange(d.year - 1, d.month)[1]))


def qdates():
    out, y, m = [], 2011, 6
    while (y, m) <= (2026, 6):
        out.append(date(y, m, 30 if m in (6, 9) else 31))
        m += 3
        if m > 12:
            y, m = y + 1, 3
    return out


dates = qdates()
nextd = {d: (dates[k + 1] if k + 1 < len(dates) else date(2026, 9, 30)) for k, d in enumerate(dates)}


def first_on_or_after(x):
    k = bisect_left(calendar, x)
    return calendar[k] if k < len(calendar) else None


# statements
docs = []
for p in sorted((ROOT / "data/research/round5/canonical").glob("*.parquet")):
    docs.append(pl.scan_parquet(p).select("company_id", "reference_date", "filing_date").filter(pl.col("filing_date").is_not_null()).unique().collect())
docs = (pl.concat(docs).with_columns(pl.col("reference_date").str.to_date(), pl.col("filing_date").str.slice(0, 10).str.to_date())
        .group_by("company_id", "reference_date").agg(pl.col("filing_date").min()))
print("canonical files:", [p.name for p in sorted((ROOT / "data/research/round5/canonical").glob("*.parquet"))][-4:], "max ref", docs["reference_date"].max())
dk = {c: list(zip(g["filing_date"].to_list(), g["reference_date"].to_list())) for (c,), g in docs.group_by("company_id")}
traded = {k: set(g["date"].to_list()) for k, g in same.group_by(["cid", "ticker", "isin"])}
wins = {}
for r in w.iter_rows(named=True):
    wins.setdefault((r["cid"], r["ticker"], r["isin"]), []).append((r["s"], r["e"]))
last_trade = {c: g["date"].max() for (c,), g in same.group_by("cid")}
# lineage sensitivity: union of a key that stops and a key of the same company that starts within 60 days
kk = w.group_by("cid", "ticker", "isin").agg(pl.col("s").min(), pl.col("e").max())
pp = kk.join(kk, on="cid", suffix="_b").filter(((pl.col("ticker") + pl.col("isin")) != (pl.col("ticker_b") + pl.col("isin_b")))
     & (pl.col("s_b") - pl.col("e")).dt.total_days().is_between(0, 60))
for r in pp.iter_rows(named=True):
    a, b = (r["cid"], r["ticker"], r["isin"]), (r["cid"], r["ticker_b"], r["isin_b"])
    u = (r["cid"], r["ticker"] + ">" + r["ticker_b"], r["isin"] + ">" + r["isin_b"])
    ds = sorted(traded[a] | traded[b]); traded[u] = set(ds)
    ws, st = [], ds[0]
    for x, y in zip(ds, ds[1:]):
        if (y - x).days > 365:
            ws.append((st, x)); st = y
    ws.append((st, ds[-1])); wins[u] = ws
print("lineage unions added:", pp.height)

period = {"BR_CVM_027740": (date(2015, 3, 31), date(2023, 1, 6))}

rows = []
for c in rec + s277:
    known = dk.get(c, [])
    keys = [k for k in wins if k[0] == c]
    before = 0
    for d in dates:
        if c in period and not (period[c][0] <= d <= period[c][1]):
            continue
        st = any(f <= d and 0 <= (d - r).days <= 200 for f, r in known)
        s, e = ybefore(d), d - timedelta(days=1)
        exp = calendar[bisect_left(calendar, s):bisect_left(calendar, e + timedelta(days=1))]
        liq_keys = []
        for k in keys:
            if any(a <= s and b >= e for a, b in wins[k]):
                p = sum(x in traded[k] for x in exp) / len(exp)
                if p >= 0.95:
                    liq_keys.append(k)
        el = st and bool(liq_keys)
        mat = el and before >= 4 and d >= date(2013, 3, 31)
        if mat:
            ent, ext = first_on_or_after(d + timedelta(days=1)), first_on_or_after(nextd[d])
            ends = any(ent in traded[k] and ext is not None and ext in traded[k] for k in liq_keys)
            rows.append(dict(company_id=c, formation_date=d, grp="rec" if c in rec else "277", ends_traded=ends,
                             exit_after_last_trade=(ext is None or ext > last_trade[c]),
                             exit_after_period=(c in period and nextd[d] > period[c][1])))
        before += el
est = pl.DataFrame(rows)
est.write_parquet(OUT / "estimate_rows_lineage.parquet")
print(est.group_by("grp").agg(pl.len(), pl.col("company_id").n_unique().alias("cos"), (~pl.col("ends_traded")).sum().alias("end_not_traded"),
                              pl.col("exit_after_last_trade").sum().alias("exit_after_last"), pl.col("exit_after_period").sum()))

base = pl.read_parquet(OUT / "estimate_rows.parquet")
for g in ["rec", "277"]:
    a = base.filter(pl.col("grp") == g).height; b = est.filter(pl.col("grp") == g).height
    print(g, "base", a, "with lineage", b, "delta", b - a, f"{(b - a) / a:.3%}")
v8 = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v8_20261002/base_principal.parquet", columns=["company_id", "formation_date"]).with_columns(pl.col("formation_date").cast(pl.Date))
e = est.filter(pl.col("grp") == "277").select("company_id", "formation_date")
print("277 lineage: in both", e.join(v8, on=["company_id", "formation_date"]).height, "only est", e.join(v8, on=["company_id", "formation_date"], how="anti").height,
      "only v8", v8.join(e, on=["company_id", "formation_date"], how="anti").height)
d = est.filter(pl.col("grp") == "rec").group_by("company_id").len().join(base.filter(pl.col("grp") == "rec").group_by("company_id").len(), on="company_id", how="full", coalesce=True, suffix="_base").fill_null(0).filter(pl.col("len") != pl.col("len_base"))
print(d)
