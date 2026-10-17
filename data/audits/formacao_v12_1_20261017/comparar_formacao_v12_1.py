"""Trava da formação v12.1 contra a v12: cada célula diferente tem causa classificada.

Executar da raiz, depois da formação v12.1: python data/audits/formacao_v12_1_20261017/comparar_formacao_v12_1.py
Compara painel_formacao.parquet e retornos_formacao.parquet de resultado/ com os da v12 (data/audits/formacao_v12_20261017/resultado), na
chave company_id, formation_date (e horizon_months nos retornos). Causas (preparar_formacao_v12_1.py):
- rumo_d1: linhas da Rumo (BR_CVM_017450), pelo corte do RAIL3 no próprio ISIN e pelo ALLL3 novo;
- linhagem_sinqia: linhas da Sinqia (BR_CVM_022799), pelo SNSL3M e pela sucessão de liquidez SNSL3M > SQIA3;
- linhagem_somos: linhas da Somos (BR_CVM_022551), pela sucessão de liquidez ABRE11 > SEDU3;
- contax_tipo: Contax 31/12/2019, o tipo da correção (documental > succession_documental_rights) e a fonte de preço que o tipo dá
  (documental_reconstruction > documental_code_succession), com o mesmo retorno;
- insumo_v12_1: identificação do arquivo de séries B3 da formação (entry/exit_snapshot e entry/exit_chart_sha256), que passa a ser
  series_b3_formacao_v12_1.parquet (as séries da v12 intactas mais as duas novas), nas janelas cujo retorno não muda;
- outra: o resto. Tem de ser zero; o script falha se houver.
Em cada companhia das três primeiras causas, as janelas que já tinham retorno observado na v12 têm de ficar com o mesmo papel e o mesmo
retorno, salvo as da Rumo que perdem o instrumento pelo corte (listadas).
Saídas: trava_formacao_v12_1.json e diferencas_formacao_v12_1.csv (causa, coluna, células).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v12_20261017/resultado"
B = O / "resultado"
KEY = ["company_id", "formation_date"]
COMPANY_CAUSE = {"BR_CVM_017450": "rumo_d1", "BR_CVM_022799": "linhagem_sinqia", "BR_CVM_022551": "linhagem_somos"}
CONTAX = ("BR_CVM_019100", "2019-12-31")
CONTAX_COLUMNS = {"return_correction_type_3m", "return_correction_type", "entry_price_source_3m", "entry_price_source", "exit_price_source"}
SNAPSHOT_COLUMNS = ["entry_snapshot", "exit_snapshot", "entry_chart_sha256", "exit_chart_sha256"]


def cell_diffs(a, b, key):
    if a.height != b.height or set(a.columns) != set(b.columns):
        raise ValueError(f"linhas ou colunas diferentes: {a.height} x {b.height}")
    j = a.join(b, on=key, how="full", suffix="__b", coalesce=True, nulls_equal=True)
    if j.height != a.height:
        raise ValueError("chaves diferentes entre as versões")
    rows = []
    for c in [c for c in a.columns if c not in key]:
        x, y = pl.col(c), pl.col(c + "__b")
        differs = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
        if a.schema[c] in (pl.Float64, pl.Float32):
            differs = differs & ~(x.is_nan() & y.is_nan()).fill_null(False)
        hit = j.filter(differs).select(key)
        if hit.height:
            rows.append(hit.with_columns(pl.lit(c).alias("column")))
    return pl.concat(rows) if rows else pl.DataFrame(schema={**{k: j.schema[k] for k in key}, "column": pl.String})


def classify(d):
    contax = (pl.col("company_id") == CONTAX[0]) & (pl.col("formation_date").cast(pl.String) == CONTAX[1]) & pl.col("column").is_in(sorted(CONTAX_COLUMNS))
    snapshot = pl.col("column").is_in(SNAPSHOT_COLUMNS) & ~pl.col("company_id").is_in(list(COMPANY_CAUSE))
    return d.with_columns(pl.when(contax).then(pl.lit("contax_tipo")).when(snapshot).then(pl.lit("insumo_v12_1"))
                          .otherwise(pl.col("company_id").replace_strict(COMPANY_CAUSE, default="outra")).alias("cause"))


def main():
    pa, pb = pl.read_parquet(A / "painel_formacao.parquet"), pl.read_parquet(B / "painel_formacao.parquet")
    ra, rb = pl.read_parquet(A / "retornos_formacao.parquet"), pl.read_parquet(B / "retornos_formacao.parquet")
    panel = classify(cell_diffs(pa, pb, KEY))
    rkey = KEY + ["horizon_months"]
    returns = classify(cell_diffs(ra, rb, rkey).drop("horizon_months"))
    every = pl.concat([panel.with_columns(pl.lit("painel_formacao").alias("table")), returns.with_columns(pl.lit("retornos_formacao").alias("table"))])
    other = every.filter(pl.col("cause") == "outra")
    # insumo_v12_1 only where the return is the same
    snap = returns.filter(pl.col("cause") == "insumo_v12_1").select(KEY).unique()
    r = lambda f: f.filter(pl.col("horizon_months") == 3).select(KEY + ["return_yahoo_adj", "entry_adjusted", "exit_adjusted"])
    same = snap.join(r(ra), on=KEY).join(r(rb), on=KEY, suffix="_b")
    moved = same.filter(pl.any_horizontal([((pl.col(c) - pl.col(c + "_b")).abs() > 1e-12).fill_null(pl.col(c).is_null() != pl.col(c + "_b").is_null())
                                           for c in ["return_yahoo_adj", "entry_adjusted", "exit_adjusted"]]))
    if moved.height:
        raise SystemExit(f"insumo_v12_1 com retorno alterado: {moved.head(5).to_dicts()}")
    # returns already observed in v12 keep the instrument and the value, except the Rumo windows that lose the instrument by the cut
    cols = KEY + ["provider_symbol", "return_status_3m", "return_yahoo_adj_3m"]
    before = pa.filter(pl.col("company_id").is_in(list(COMPANY_CAUSE)) & (pl.col("return_status_3m") == "observed")).select(cols)
    after = pb.select(cols)
    kept = before.join(after, on=KEY, suffix="_v12_1")
    changed = kept.filter((pl.col("provider_symbol") != pl.col("provider_symbol_v12_1")).fill_null(True)
                          | (pl.col("return_status_3m") != pl.col("return_status_3m_v12_1")).fill_null(True)
                          | ((pl.col("return_yahoo_adj_3m") - pl.col("return_yahoo_adj_3m_v12_1")).abs() > 1e-12).fill_null(True))
    unexpected = changed.filter(pl.col("company_id") != "BR_CVM_017450")
    rows_by = lambda frame: (frame.select(KEY + ["cause"]).unique().group_by("cause").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias"))
                             .sort("cause").to_dicts())
    status = lambda f, cid: (f.filter(pl.col("company_id") == cid).group_by("return_status_3m").len().sort("return_status_3m").to_dicts())
    gained = (pb.filter(pl.col("company_id").is_in(list(COMPANY_CAUSE)) & (pl.col("return_status_3m") == "observed")).select(KEY)
              .join(before.select(KEY), on=KEY, how="anti").sort(KEY))
    result = {
        "linhas": pa.height, "colunas_painel": len(pa.columns),
        "celulas_por_causa": every.group_by("table", "cause").len().sort("table", "cause").to_dicts(),
        "linhas_por_causa_painel": rows_by(panel),
        "outra": other.height,
        "retornos_observados": {"v12": int((pa["return_status_3m"] == "observed").sum()), "v12_1": int((pb["return_status_3m"] == "observed").sum())},
        "situacao_por_companhia": {cid: {"v12": status(pa, cid), "v12_1": status(pb, cid)} for cid in COMPANY_CAUSE},
        "janelas_que_ganham_retorno": gained.with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
        "janelas_observadas_na_v12_alteradas": changed.with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                   [A / "painel_formacao.parquet", A / "retornos_formacao.parquet", B / "painel_formacao.parquet", B / "retornos_formacao.parquet"]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    every.group_by("table", "cause", "column").len().rename({"len": "celulas"}).sort("table", "cause", "column").write_csv(O / "diferencas_formacao_v12_1.csv")
    (O / "trava_formacao_v12_1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if other.height or unexpected.height:
        raise SystemExit(f"diferença sem causa: {other.head(10).to_dicts()} {unexpected.head(10).to_dicts()}")


if __name__ == "__main__":
    main()
