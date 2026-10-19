"""Mudanças de conjunto da base v14 contra a v13: cada linha que entra ou sai do básico, do ampliado ou do conjunto mercado, com a
regressora que muda, a causa contábil (comparador v14 × v13) ou de mercado, e a conferência da disponibilidade temporal.

Executar da raiz, depois de trava_v14.py: python data/audits/didatico_v14_20261019/conjuntos_v14.py
Para cada linha com complete_* diferente (ou linha nova), compara as regressoras e confere que a regressora recuperada é conhecida na
formação (<regressora>_available_from <= formation_date e <regressora>_known_at_signal verdadeiro), nas regressoras dos conjuntos em que
a linha fica completa (feature_sets: uma regressora conhecida depois só fecha o conjunto que a usa; ex.: FCO tardio numa linha só do básico). Saídas: mudancas_de_conjunto_v14.csv e
resumo_conjuntos_v14.json. Falha se alguma regressora recuperada não estiver disponível na formação.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v13_20261018/base_principal.parquet"
B = ROOT / "data/exports/mestrado_didatico_v14_20261019/base_principal.parquet"
DIFFS = ROOT / "data/audits/v14_20261019/diferencas_v14_v13_pit.csv"
KEY = ["company_id", "formation_date"]
SETS = ["complete_basico", "complete_ampliado", "complete_mercado"]
FEATURES = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "debt_assets_pct", "revenue_growth_pct", "ln_me", "bm", "mom_pct", "beta_capm"]
BASIC = ["roa_pct", "equity_assets_pct", "ln_assets"]
EXPANDED = BASIC + ["cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct"]
SET_FEATURES = {"complete_basico": BASIC, "complete_ampliado": EXPANDED, "complete_mercado": EXPANDED + ["ln_me", "bm", "mom_pct", "beta_capm"]}
SOURCE = {"roa_pct": ["net_income_total_ttm", "roa_ttm", "assets_average"], "cfo_assets_pct": ["cfo_ttm", "cfo_assets_ttm", "assets_average"],
          "revenue_growth_pct": ["revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"],
          "equity_assets_pct": ["equity", "assets"], "ln_assets": ["assets"], "debt_assets_pct": ["assets", "debt_short", "debt_long"]}


def main():
    a = pl.read_parquet(A).with_columns(pl.col("formation_date").cast(pl.Date))
    b = pl.read_parquet(B).with_columns(pl.col("formation_date").cast(pl.Date))
    diffs = pl.read_csv(DIFFS, infer_schema_length=0)
    j = b.join(a, on=KEY, how="left", suffix="__a")
    j = j.with_columns(*[pl.col(s + "__a").fill_null(False) for s in SETS])
    moved = j.filter(pl.any_horizontal([pl.col(s) != pl.col(s + "__a") for s in SETS]))
    rows = []
    for r in moved.iter_rows(named=True):
        ref = str(r["reference_date"])[:10]
        changed = [f for f in FEATURES if f in b.columns and ((r[f] is None) != (r.get(f + "__a") is None) or
                                                              (r[f] is not None and r.get(f + "__a") is not None and abs(r[f] - r[f + "__a"]) > 1e-9))]
        accounting = [f for f in changed if f in SOURCE]
        d = diffs.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") == ref)
                         & pl.col("variable").is_in(sorted({v for f in accounting for v in SOURCE[f]})))
        causes = sorted(set(d["causa"].to_list()))
        available = {f: (str(r.get(f + "_available_from"))[:10] if r.get(f + "_available_from") is not None else None) for f in accounting}
        known = {f: r.get(f + "_known_at_signal") for f in accounting}
        used = {f for st in SETS if r[st] for f in SET_FEATURES[st]}
        late = [f for f in accounting if f in used and r[f] is not None and (known.get(f) is False or (available[f] and available[f] > str(r["formation_date"])))]
        rows.append({"company_id": r["company_id"], "nome": r["name"], "formacao": str(r["formation_date"]), "referencia": ref,
                     "linha_nova": r.get("company_rows_main__a") is None,
                     **{s.replace("complete_", "") + "_antes": r[s + "__a"] for s in SETS}, **{s.replace("complete_", "") + "_depois": r[s] for s in SETS},
                     "regressoras_alteradas": "|".join(changed), "causa_contabil": "+".join(causes) if causes else None,
                     "disponivel_em": "|".join(f"{f}={v}" for f, v in available.items() if v), "disponibilidade_ok": not late})
    t = pl.DataFrame(rows, infer_schema_length=None).sort("company_id", "formacao")
    t.write_csv(O / "mudancas_de_conjunto_v14.csv")
    summary = {s: {"entram": t.filter(~pl.col(s.replace("complete_", "") + "_antes") & pl.col(s.replace("complete_", "") + "_depois")).height,
                   "saem": t.filter(pl.col(s.replace("complete_", "") + "_antes") & ~pl.col(s.replace("complete_", "") + "_depois")).height} for s in SETS}
    summary["por_regressora"] = dict(t.group_by("regressoras_alteradas").len().sort("len", descending=True).iter_rows())
    summary["por_causa"] = dict(t.group_by("causa_contabil").len().sort("len", descending=True).iter_rows())
    summary["por_companhia"] = dict(t.group_by("nome").len().sort("len", descending=True).iter_rows())
    summary["disponibilidade_falha"] = t.filter(~pl.col("disponibilidade_ok")).height
    (O / "resumo_conjuntos_v14.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    if summary["disponibilidade_falha"]:
        raise SystemExit("regressora recuperada não disponível na formação")


if __name__ == "__main__":
    main()
