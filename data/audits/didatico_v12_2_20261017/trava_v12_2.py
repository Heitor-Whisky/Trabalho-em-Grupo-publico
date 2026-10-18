"""Trava da base v12.2 contra a v12.1: o núcleo (linhas, retornos, fundamentos, marcas e cenários anteriores) não muda.

Executar da raiz, depois da base v12.2: python data/audits/didatico_v12_2_20261017/trava_v12_2.py
Compara base_principal das duas entregas na chave company_id, formation_date. Exige:
- as mesmas 9.317 linhas;
- toda coluna da v12.1 idêntica, salvo as do conjunto de mercado (momento, betas, retornos ajustados e suas cópias winsorizadas, metadados de
  disponibilidade e admissibilidade dessas regressoras, complete_mercado, factor_status_3m), ln_me, bm e market_value só na Copel de
  31/03/2026 (bm_winsor também, pelos limites da data) e a identificação do arquivo de origem (source_entry/exit_snapshot);
- colunas novas: mom_adjustment, beta_months_replaced, beta_months_excluded, sinal_mercado_ajustado, capitalizacao_pos_documento e
  prior_eligible_formations.
Qualquer outra diferença faz o script falhar. Saídas: trava_v12_2.json e trava_v12_2_diferencas.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v12_1_20261017"
B = ROOT / "data/exports/mestrado_didatico_v12_2_20261017"
KEY = ["company_id", "formation_date"]
NEW = {"mom_adjustment", "beta_months_replaced", "beta_months_excluded", "sinal_mercado_ajustado", "capitalizacao_pos_documento", "prior_eligible_formations"}
MARKET_PREFIX = ("mom_", "beta_", "ret_capm", "ret_ff3", "factor_status_3m", "complete_mercado")
COPEL_ONLY = {"ln_me", "bm", "market_value", "bm_winsor", "bm_winsor_w25"}
SOURCE = {"source_entry_snapshot", "source_exit_snapshot"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    a, b = pl.read_parquet(A / "base_principal.parquet"), pl.read_parquet(B / "base_principal.parquet")
    if set(b.columns) - set(a.columns) != NEW or set(a.columns) - set(b.columns):
        raise SystemExit("colunas diferentes das esperadas")
    if a.height != b.height or a.join(b, on=KEY, how="anti").height:
        raise SystemExit("linhas diferentes")
    j = a.join(b, on=KEY, suffix="__b")
    copel = (pl.col("company_id") == "BR_CVM_014311") & (pl.col("formation_date").cast(pl.Date) == pl.date(2026, 3, 31))
    rows, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c]))
        if not hit.height:
            continue
        if c.startswith(MARKET_PREFIX):
            cause = "sinais_mercado_v12_2"
        elif c in SOURCE:
            cause = "insumo_formacao_v12_2"
        elif c in COPEL_ONLY and (c.startswith("bm_winsor") or hit.select(copel.all()).item()):
            cause = "capitalizacao_copel"
        else:
            cause = "outra"
            bad.append(c)
        rows.append({"column": c, "cause": cause, "celulas": hit.height})
    table = pl.DataFrame(rows)
    table.write_csv(O / "trava_v12_2_diferencas.csv")
    by = lambda col: b.group_by(col).len().sort(col).to_dicts()
    summary = {"linhas": b.height, "companhias": b["company_id"].n_unique(), "celulas_por_causa": dict(table.group_by("cause").agg(pl.col("celulas").sum()).sort("cause").iter_rows()),
               "colunas_por_causa": {c: table.filter(pl.col("cause") == c)["column"].to_list() for c in table["cause"].unique().sort().to_list()},
               "outra": bad, "complete_mercado": {"v12_1": int(a["complete_mercado"].sum()), "v12_2": int(b["complete_mercado"].sum())},
               "sinal_mercado_ajustado": int(b["sinal_mercado_ajustado"].sum()), "mom_adjustment": by("mom_adjustment"),
               "beta_nulo_novo": j.filter(pl.col("beta_capm").is_not_null() & pl.col("beta_capm__b").is_null()).height,
               "momento_nulo_novo": j.filter(pl.col("mom_pct").is_not_null() & pl.col("mom_pct__b").is_null()).height,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet"]},
               "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v12_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "colunas_por_causa")}, ensure_ascii=False, indent=1, default=str))
    if bad:
        raise SystemExit(f"diferença fora do conjunto de mercado: {bad}")


if __name__ == "__main__":
    main()
