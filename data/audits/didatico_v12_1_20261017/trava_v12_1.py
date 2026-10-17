"""Trava da base v12.1 contra a v12: cada linha que entra, sai ou muda tem causa classificada.

Executar da raiz, depois da base v12.1: python data/audits/didatico_v12_1_20261017/trava_v12_1.py
Compara base_principal de data/exports/mestrado_didatico_v12_1_20261017 com a de data/exports/mestrado_didatico_v12_20261017 (chave
company_id, formation_date). Causas (docs/pesquisa/PROXIMA_ETAPA_V12.md e os scripts da formação e da base v12.1):
- linhas novas: rumo_d1 (Rumo com a ação própria ALLL3), maturacao_antecessora (maturity_via_predecessor: Ambev S.A., IMC e AES Tietê
  Energia, que só completam as quatro formações anteriores com as da antecessora do D1), linhagem_somos e linhagem_sinqia (sucessões de
  liquidez), contax_tipo (Contax 31/12/2019, succession_documental_rights);
- linhas que saem: rumo_d1 (o RAIL3 sem um ano de negociação própria em 06, 09 e 12/2017);
- linhas comuns, por coluna:
  - insumo_v12_1: source_entry/exit_snapshot e source_entry/exit_chart_sha256, a identificação do arquivo de séries B3 da formação
    (series_b3_formacao_v12_1.parquet, as séries da v12 intactas mais as duas novas), com retorno e pontas iguais;
  - winsorizacao: cópias winsorizadas (_winsor, _winsor_w25) cujo valor original não mudou (os limites são por data e a população da
    data muda com as linhas novas);
  - contagem_da_companhia: company_rows_main e company_rows_common;
  - rumo_d1, linhagem_somos, linhagem_sinqia: qualquer coluna dessas companhias (início da ocorrência e da liquidez, linhagem, primeira
    barra e, na Rumo, os betas e retornos ajustados, que deixam de usar o histórico do RUMO3 da Rumo Logística);
  - curadoria_cur09: colunas de comparabilidade (e o salto de ativo da marca de qualidade) na OGPar, pelo CUR09;
  - outra: o resto. Tem de ser zero.
Colunas novas: transicao_ifrs16 e maturity_via_predecessor.
Saídas: trava_v12_1.json e trava_v12_1_diferencas.csv (coluna, causa, células) nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v12_20261017"
B = ROOT / "data/exports/mestrado_didatico_v12_1_20261017"
KEY = ["company_id", "formation_date"]
COMPANY = {"BR_CVM_017450": "rumo_d1", "BR_CVM_022551": "linhagem_somos", "BR_CVM_022799": "linhagem_sinqia"}
CONTAX = ("BR_CVM_019100", "2019-12-31")
OGPAR = "BR_CVM_020168"
SNAPSHOT = ["source_entry_snapshot", "source_exit_snapshot", "source_entry_chart_sha256", "source_exit_chart_sha256"]
COMPARABILITY = ["quebra_comparabilidade", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao",
                 "data_evento_economico", "evento_societario", "evento_ids", "datas_eventos_economicos", "data_conhecimento_evento", "nota_crescimento",
                 "origem", "salto_ativo"]
SAME_RETURN = ["return_future_pct", "entry_adjusted_close", "exit_adjusted_close", "entry_date", "exit_date"]


def differs(a, c):
    x, y = pl.col(c), pl.col(c + "__b")
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if a.schema[c] in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False) & ~(x.is_nan() & y.is_nan()).fill_null(False)
    return d


def main():
    a, b = pl.read_parquet(A / "base_principal.parquet"), pl.read_parquet(B / "base_principal.parquet")
    new_cols = [c for c in b.columns if c not in a.columns]
    if set(new_cols) != {"transicao_ifrs16", "maturity_via_predecessor"} or [c for c in a.columns if c not in b.columns]:
        raise SystemExit(f"colunas diferentes das esperadas: {new_cols}")
    date_str = pl.col("formation_date").cast(pl.Date).cast(pl.String)
    added, gone = b.join(a, on=KEY, how="anti"), a.join(b, on=KEY, how="anti")
    row_cause = lambda f, extra: f.with_columns(
        pl.when((pl.col("company_id") == CONTAX[0]) & (date_str == CONTAX[1])).then(pl.lit("contax_tipo"))
        .when(extra).then(pl.lit("maturacao_antecessora"))
        .otherwise(pl.col("company_id").replace_strict(COMPANY, default="outra")).alias("cause"))
    added = row_cause(added, pl.col("maturity_via_predecessor").fill_null(False))
    gone = row_cause(gone, pl.lit(False))
    gone = gone.with_columns(pl.when(pl.col("cause") != "rumo_d1").then(pl.lit("outra")).otherwise(pl.col("cause")).alias("cause"))
    j = a.join(b, on=KEY, suffix="__b")
    cols = [c for c in a.columns if c not in KEY]
    parts = []
    for c in cols:
        hit = j.filter(differs(a, c))
        if hit.height:
            parts.append(hit.select(KEY).with_columns(pl.lit(c).alias("column")))
    cells = pl.concat(parts)
    # original value per row for the winsorized copies
    original = {c: c.split("_winsor")[0] for c in set(cells["column"].to_list()) if "_winsor" in c}
    unchanged = {}
    for copy, base_col in original.items():
        if base_col in a.columns:
            same = j.filter(~differs(a, base_col)).select(KEY).with_columns(pl.lit(copy).alias("column"))
            unchanged[copy] = same
    same_original = pl.concat(list(unchanged.values())) if unchanged else cells.clear()
    same_return = j.filter(~pl.any_horizontal([differs(a, c) for c in SAME_RETURN])).select(KEY)
    cells = (cells.join(same_original.with_columns(pl.lit(True).alias("_orig_same")), on=KEY + ["column"], how="left")
             .join(same_return.with_columns(pl.lit(True).alias("_ret_same")), on=KEY, how="left"))
    cause = (pl.when(pl.col("company_id").is_in(list(COMPANY))).then(pl.col("company_id").replace_strict(COMPANY, default="outra"))
             .when(pl.col("column").is_in(SNAPSHOT) & pl.col("_ret_same").fill_null(False)).then(pl.lit("insumo_v12_1"))
             .when(pl.col("column").str.contains("_winsor") & pl.col("_orig_same").fill_null(False)).then(pl.lit("winsorizacao"))
             .when(pl.col("column").str.starts_with("company_rows_")).then(pl.lit("contagem_da_companhia"))
             .when(pl.col("column").is_in(COMPARABILITY) & (pl.col("company_id") == OGPAR)).then(pl.lit("curadoria_cur09"))
             .otherwise(pl.lit("outra")))
    cells = cells.with_columns(cause.alias("cause")).drop("_orig_same", "_ret_same")
    # contagem_da_companhia only in companies that gained or lost rows
    moved = set(added["company_id"].to_list()) | set(gone["company_id"].to_list())
    bad_count = cells.filter((pl.col("cause") == "contagem_da_companhia") & ~pl.col("company_id").is_in(sorted(moved)))
    other = cells.filter(pl.col("cause") == "outra")
    summary = {
        "linhas": {"v12": a.height, "v12_1": b.height, "companhias_v12": a["company_id"].n_unique(), "companhias_v12_1": b["company_id"].n_unique()},
        "linhas_novas": added.group_by("cause").agg(pl.len().alias("linhas"), pl.col("company_id").unique().sort().alias("companhias")).sort("cause").to_dicts(),
        "linhas_que_saem": gone.group_by("cause").agg(pl.len().alias("linhas"), pl.col("company_id").unique().sort().alias("companhias")).sort("cause").to_dicts(),
        "linhas_novas_lista": added.select(KEY + ["cause", "provider_symbol"]).with_columns(date_str).sort(KEY).to_dicts(),
        "linhas_que_saem_lista": gone.select(KEY + ["cause", "provider_symbol"]).with_columns(date_str).sort(KEY).to_dicts(),
        "celulas_por_causa": dict(cells.group_by("cause").len().sort("cause").iter_rows()),
        "colunas_novas": {"transicao_ifrs16": int(b["transicao_ifrs16"].sum()), "maturity_via_predecessor": int(b["maturity_via_predecessor"].sum())},
        "outra": other.height + int((added["cause"] == "outra").sum()) + int((gone["cause"] == "outra").sum()) + bad_count.height,
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet"]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    cells.group_by("column", "cause").len().rename({"len": "celulas"}).sort("cause", "column").write_csv(O / "trava_v12_1_diferencas.csv")
    (O / "trava_v12_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "linhas_novas_lista", "linhas_que_saem_lista")}, ensure_ascii=False, indent=1, default=str))
    if summary["outra"]:
        print(other.group_by("column").agg(pl.len(), pl.col("company_id").unique().head(5)).sort("len", descending=True))
        raise SystemExit("diferença sem causa")


if __name__ == "__main__":
    main()
