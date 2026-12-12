"""Trava da base v15.5 contra a v15.4: cada célula alterada tem uma das duas causas da v15.5.

Executar da raiz, depois da base v15.5: python data/audits/didatico_v15_5_20261028/trava_v15_5.py
Causas (as linhas vêm de fora da base, para a trava não se confirmar sozinha):
- beta: as linhas da formação v15.5 com beta alterado (linhas_alteradas_formacao_v15_5.csv, sucessões ELPL3 e PCAR3). Mudam nelas as
  colunas de beta e de retorno ajustado por fatores (beta_*, ret_capm_*, ret_ff3_*); as cópias winsorizadas dessas colunas também
  mudam nas mesmas datas em outras linhas (limites por data);
- crescimento: as linhas da v15.4 com revenue_growth_period_irregular. Nelas o crescimento deixa de ser admissível (cópias
  winsorizadas NA, _components_consistent e _admissible falsos) e saem dos conjuntos que o usam (complete_ampliado, complete_opcional,
  complete_mercado); as cópias winsorizadas do crescimento mudam nas mesmas datas em outras linhas (os limites não as usam mais), e
  company_rows_common (linhas da companhia na amostra comum) muda em todas as linhas das companhias dessas linhas.
Confere em base_principal.parquet: as mesmas chaves, colunas e tipos; cada célula diferente dentro de uma causa (números com tolerância
relativa de 1e-12 e absoluta de 1e-14). Nos limites de winsorização, só as variáveis das causas nas datas delas. No dicionário, só as
entradas reescritas e as três retiradas. Nos cenários, as contagens que mudam são de cenários que usam os conjuntos alterados. O Gretl
(base_gretl.csv) confere célula a célula com a base v15.5, com as máscaras de NA da exportação. Falha com qualquer outra diferença.
Saídas nesta pasta: trava_v15_5.json e celulas_alteradas_v15_5.csv.
"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v15_4_20261028"
B = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
BETA_ROWS = ROOT / "data/audits/formacao_v15_5_20261028/linhas_alteradas_formacao_v15_5.csv"
KEY = ["company_id", "formation_date"]
BETA_PREFIXES = ("beta_", "ret_capm_", "ret_ff3_")
GROWTH_PREFIX = "revenue_growth_pct"
GROWTH_SETS = {"complete_ampliado", "complete_opcional", "complete_mercado"}
DICTIONARY_CHANGES = {"ret_capm_pct", "return_future_pct", "revenue_growth_pct", "revenue_growth_period_irregular", "beta_capm"}
DICTIONARY_REMOVED = {"b3_both_endpoints", "ebit_margin_pct_known_at_signal", "ebit_margin_pct_mixed_scope"}


def day(c):
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def diff(x, y):
    if x.dtype in (pl.Float64, pl.Float32) and y.dtype == x.dtype:
        same = (x.is_null() & y.is_null()) | (x == y).fill_null(False) | (x.is_nan() & y.is_nan()).fill_null(False) | \
               ((x - y).abs() <= 1e-12 * (x.abs() + y.abs()) + 1e-14).fill_null(False)
        return ~same
    if x.dtype.is_nested():
        x, y = (s.map_elements(repr, return_dtype=pl.String, skip_nulls=False) for s in (x, y))
    elif x.dtype != y.dtype:
        x, y = x.cast(pl.String), y.cast(pl.String)
    return ~((x == y).fill_null(False) | (x.is_null() & y.is_null()))


def main():
    a = pl.read_parquet(A / "base_principal.parquet").with_columns(day("formation_date").alias("_fd")).sort("company_id", "_fd")
    b = pl.read_parquet(B / "base_principal.parquet").with_columns(day("formation_date").alias("_fd")).sort("company_id", "_fd")
    beta = pl.read_csv(BETA_ROWS, infer_schema_length=0).select("company_id", pl.col("formation_date").alias("_fd"))
    res = {"base_principal.parquet": {"linhas": {"v15_4": a.height, "v15_5": b.height}, "companhias": {"v15_4": a["company_id"].n_unique(),
                                      "v15_5": b["company_id"].n_unique()}, "chaves_iguais": a.select("company_id", "_fd").equals(b.select("company_id", "_fd")),
                                      "colunas_iguais": a.columns == b.columns, "tipos_iguais": a.schema == b.schema}}
    base = res["base_principal.parquet"]
    cells = []
    if base["chaves_iguais"] and base["colunas_iguais"]:
        beta_row = pl.struct("company_id", "_fd").is_in(beta.rows(named=True))
        a = a.with_columns(beta_row.alias("_beta_row"), pl.col("revenue_growth_period_irregular").fill_null(False).alias("_growth_row"))
        beta_dates = set(a.filter("_beta_row")["_fd"].to_list())
        growth_dates = set(a.filter("_growth_row")["_fd"].to_list())
        base["linhas_beta_na_base"] = int(a["_beta_row"].sum())
        base["linhas_crescimento_irregular"] = int(a["_growth_row"].sum())
        changed, outside = {}, {}
        for c in [c for c in a.columns if c not in ("_fd", "_beta_row", "_growth_row")]:
            m = diff(a[c], b[c])
            if not m.any():
                continue
            changed[c] = int(m.sum())
            rows = a.filter(m).with_columns(pl.Series("v15_5", b[c].filter(m).cast(pl.String)), pl.col(c).cast(pl.String).alias("v15_4"))
            winsor = "_winsor" in c
            if c.startswith(BETA_PREFIXES):
                ok = pl.col("_beta_row") | (pl.lit(winsor) & pl.col("_fd").is_in(sorted(beta_dates)))
                cause = "beta"
            elif c.startswith(GROWTH_PREFIX):
                ok = pl.col("_growth_row") | (pl.lit(winsor) & pl.col("_fd").is_in(sorted(growth_dates)))
                cause = "crescimento"
            elif c == "company_rows_common":
                ok = pl.col("company_id").is_in(sorted(set(a.filter("_growth_row")["company_id"].to_list())))
                cause = "crescimento"
            elif c in GROWTH_SETS:
                ok = pl.col("_growth_row") & (pl.col("v15_5") == "false")
                cause = "crescimento"
            else:
                ok, cause = pl.lit(False), "outra"
            bad = rows.filter(~ok)
            if bad.height:
                outside[c] = [f"{r[0]}|{r[1]}" for r in bad.select("company_id", "_fd").head(10).rows()]
            cells.append(rows.select("company_id", "_fd", pl.lit(c).alias("coluna"), pl.lit(cause).alias("causa"), "v15_4", "v15_5"))
        base["celulas_diferentes"] = changed
        base["fora_das_causas"] = outside
        flags = {s: {"v15_4": int(a[s].sum()), "v15_5": int(b[s].sum())} for s in sorted(GROWTH_SETS | {"complete_basico"}) if s in a.columns}
        base["conjuntos"] = flags
        base["ok"] = base["tipos_iguais"] and not outside and flags["complete_basico"]["v15_4"] == flags["complete_basico"]["v15_5"]
    else:
        base["ok"] = False
    if cells:
        pl.concat(cells).rename({"_fd": "formation_date"}).write_csv(O / "celulas_alteradas_v15_5.csv")
    for name in ("limites_winsorizacao.parquet", "limites_winsorizacao_w25.parquet"):
        la, lb = pl.read_parquet(A / name), pl.read_parquet(B / name)
        k = ["variable", "signal_date", "scope", "population"]
        la, lb = la.with_columns(day("signal_date")), lb.with_columns(day("signal_date"))
        j = la.join(lb, on=k, suffix="__b", how="inner")
        m = pl.any_horizontal([diff(j[c], j[c + "__b"]) for c in ("lower", "upper")]).fill_null(False) if j.height else pl.lit(False)
        ch = j.filter(m)
        allowed = ch.filter(((pl.col("variable") == "beta_capm") | pl.col("variable").str.starts_with("ret_capm") | pl.col("variable").str.starts_with("ret_ff3"))
                            & pl.col("signal_date").is_in(sorted(beta_dates)) |
                            (pl.col("variable") == GROWTH_PREFIX) & pl.col("signal_date").is_in(sorted(growth_dates)))
        res[name] = {"linhas": {"v15_4": la.height, "v15_5": lb.height}, "alterados": sorted(f"{r[0]}|{r[1]}" for r in ch.select("variable", "signal_date").rows()),
                     "fora_das_causas": ch.height - allowed.height, "chaves_iguais": la.height == lb.height == j.height}
        res[name]["ok"] = res[name]["chaves_iguais"] and res[name]["fora_das_causas"] == 0
    da, db = (pl.read_csv(p / "dicionario.csv", infer_schema_length=0) for p in (A, B))
    j = da.join(db, on="variable", suffix="__b")
    alt = j.filter(pl.any_horizontal([pl.col(c).fill_null("") != pl.col(c + "__b").fill_null("") for c in ("definition", "formula", "unit", "limitation", "gretl_name")]))
    res["dicionario"] = {"alteradas": sorted(alt["variable"].to_list()), "retiradas": sorted(set(da["variable"]) - set(db["variable"])),
                         "novas": sorted(set(db["variable"]) - set(da["variable"]))}
    res["dicionario"]["ok"] = (set(res["dicionario"]["alteradas"]) <= DICTIONARY_CHANGES | {"revenue_growth_pct_winsor", "revenue_growth_pct_winsor_w25"}
                               and set(res["dicionario"]["retiradas"]) == DICTIONARY_REMOVED and not res["dicionario"]["novas"])
    sa, sb = (pl.read_csv(p / "sensibilidade.csv", infer_schema_length=0) for p in (A, B))
    col = sa.columns[0]
    s = sa.join(sb, on=col, suffix="__b", how="full", coalesce=True)
    res["cenarios"] = {"contagens_alteradas": {r[col]: [r["observations"], r["observations__b"]] for r in s.iter_rows(named=True)
                                               if r["observations"] != r["observations__b"]},
                       "novos": sorted(set(sb[col]) - set(sa[col])), "retirados": sorted(set(sa[col]) - set(sb[col]))}
    res["cenarios"]["ok"] = not res["cenarios"]["novos"] and not res["cenarios"]["retirados"]
    # Gretl against base v15.5 with the export's NA masks
    cfg = json.loads((B / "config_used.json").read_text("utf8"))
    g = pl.read_csv(B / "base_gretl.csv", infer_schema_length=0)
    bb = pl.read_parquet(B / "base_principal.parquet")
    aliases = {k: v for k, v in cfg["gretl_export"]["columns"].items() if k in bb.columns and v in g.columns}
    masked = {}
    for f in cfg["features"]:
        if f["name"] in aliases and f["name"] + "_admissible" in bb.columns:
            masked[f["name"]] = ~bb[f["name"] + "_admissible"].fill_null(False)
    for column, feature in (cfg["gretl_export"].get("source_columns_as_na") or {}).items():
        masked[column] = ~bb[feature + "_known_at_signal"].fill_null(False)
    mismatch, na_masks = {}, {}
    for col_b, col_g in aliases.items():
        x = bb[col_b]
        if x.dtype == pl.Boolean:
            x = x.cast(pl.Int64)
        y = g[col_g]
        if x.dtype.is_temporal():  # Gretl CSV writes the dates with the time (2022-03-31T00:00:00.000)
            x, y = x.cast(pl.String).str.slice(0, 10), y.str.slice(0, 10)
        if x.dtype.is_numeric():
            xf, yf = x.cast(pl.Float64), y.cast(pl.Float64, strict=False)
            if col_b in masked:
                na_masks[col_g] = int((masked[col_b] & xf.is_not_null()).sum())
                xf = pl.Series(np.where(masked[col_b].to_numpy(), np.nan, xf.to_numpy()))
                xf = xf.fill_nan(None)
            bad = ((xf - yf).abs() > 1e-6 * (1 + xf.abs())).fill_null(False) | (xf.is_null() != yf.is_null())
        else:
            bad = (x.cast(pl.String).fill_null("") != y.fill_null("")) & ~(x.is_null() & (y.is_null() | (y == "")))
        if bad.any():
            mismatch[col_g] = int(bad.sum())
    res["gretl"] = {"linhas": {"base": bb.height, "gretl": g.height}, "colunas_conferidas": len(aliases), "diferentes_da_base": mismatch,
                    "mascaras_na": {k: v for k, v in na_masks.items() if v}}
    res["gretl"]["ok"] = g.height == bb.height and not mismatch
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict) and "ok" in v)
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_v15_5.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a v15.5 difere da v15.4 além das duas causas (trava_v15_5.json)")


if __name__ == "__main__":
    main()
