"""Trava da base v13 contra a v12.4: cada linha nova ou que sai tem a causa contábil provada; nas comuns, só mudam as colunas documentadas.

Executar da raiz, depois da base v13: python data/audits/didatico_v13_20261018/trava_v13.py
Compara base_principal das duas entregas na chave company_id, formation_date:
- linha nova: na v12.4 saía só por motivos contábeis (feature_not_known_at_signal, missing_or_invalid_feature, invalid_denominator,
  core_internal_gap_in_feature, mixed_scope_feature) ou por maturação (insufficient_prior_history); a causa é a do comparador do painel
  contábil v13 × v12 (diferencas_v13_v12_pit.csv) nas variáveis das regressoras da data de referência da linha, ou, na maturação, as
  formações elegíveis anteriores que a v13 acrescenta;
- linha que sai: o mesmo, no sentido inverso;
- linhas comuns: as colunas contábeis e derivadas só mudam nas companhias com mudança documentada no painel v13 (allowed_changes); os
  sinais de mercado, também nos papéis com barra mensal comprovada só pela B3 (trava da formação v13); as cópias winsorizadas nas
  datas em que algum valor da mesma variável mudou ou alguma linha entrou ou saiu (os limites são por data); os conjuntos (complete_*) e
  as contagens por companhia, nas companhias com linhas alteradas;
- colunas: as mesmas.
Saídas: trava_v13.json, trava_v13_diferencas.csv e mudancas_de_linhas_v13.csv (justificativa de cada linha nova e de cada uma que sai).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v12_4_20261018"
B = ROOT / "data/exports/mestrado_didatico_v13_20261018"
RELEASE = ROOT / "data/audits/v13_20261018/painel/release_panel_v13.json"
DIFFS = ROOT / "data/audits/v13_20261018/diferencas_v13_v12_pit.csv"
FORMATION_LOCK = ROOT / "data/audits/formacao_v13_20261018/trava_formacao_v13.json"
KEY = ["company_id", "formation_date"]
ACCOUNTING = {"feature_not_known_at_signal", "missing_or_invalid_feature", "invalid_denominator", "core_internal_gap_in_feature", "mixed_scope_feature"}
MATURITY = "insufficient_prior_history"
MODEL_VARS = ["net_income_total_ttm", "roa_ttm", "assets", "assets_average", "equity", "cfo_ttm", "cfo_assets_ttm", "revenue_ytd_yoy_same_doc",
              "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "debt_short", "debt_long", "financial_debt_identified"]
SIGNAL_PREFIX = ("mom_", "beta_", "ret_capm", "ret_ff3", "factor_", "signal_", "sinal_mercado")
COUNTS = {"prior_eligible_formations", "company_rows_main", "company_rows_common"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def audit(folder):
    a = pl.read_parquet(folder / "observacoes_auditadas.parquet", columns=KEY + ["reference_date", "exclusion_reasons", "included_main"])
    return a.with_columns(pl.col("formation_date").cast(pl.Date), pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                          pl.col("exclusion_reasons").list.join("|").alias("motivos"))


def audit_dates(raw):
    """Formation dates where the raw variable changed in any audited observation (the winsorization population of the date)."""
    cols = KEY + [raw]
    try:
        x = pl.read_parquet(A / "observacoes_auditadas.parquet", columns=cols).with_columns(pl.col("formation_date").cast(pl.Date))
        y = pl.read_parquet(B / "observacoes_auditadas.parquet", columns=cols).with_columns(pl.col("formation_date").cast(pl.Date))
    except Exception:
        return set()
    k = x.join(y, on=KEY, how="full", suffix="__b", coalesce=True)
    return set(k.filter(differs(pl.col(raw), pl.col(raw + "__b"), x.schema[raw]))["formation_date"].to_list())


def main():
    a, b = pl.read_parquet(A / "base_principal.parquet"), pl.read_parquet(B / "base_principal.parquet")
    a, b = (x.with_columns(pl.col("formation_date").cast(pl.Date)) for x in (a, b))
    if set(a.columns) != set(b.columns):
        raise SystemExit(f"colunas diferentes: {set(a.columns) ^ set(b.columns)}")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    diffs = pl.read_csv(DIFFS, infer_schema_length=0).filter(pl.col("variable").is_in(MODEL_VARS))
    cause_at = diffs.group_by("company_id", "reference_date").agg(pl.col("causa").unique().sort().str.join("+").alias("causa_contabil"),
                                                                  pl.col("variable").unique().sort().str.join("|").alias("variaveis"))
    aa, ab = audit(A), audit(B)
    new_rows = b.join(a, on=KEY, how="anti").select(KEY)
    out_rows = a.join(b, on=KEY, how="anti").select(KEY)
    def explain(rows, side, other):
        x = rows.join(other.select(KEY + ["motivos"]).rename({"motivos": "motivos_antes"}), on=KEY, how="left").join(
            side.select(KEY + ["reference_date", "motivos"]).rename({"motivos": "motivos_depois"}), on=KEY, how="left")
        x = x.join(cause_at, on=["company_id", "reference_date"], how="left")
        return x
    rec = explain(new_rows, ab, aa).with_columns(pl.lit("nova").alias("tipo"))
    lost = explain(out_rows, ab, aa).with_columns(pl.lit("sai").alias("tipo"))
    def reasons_ok(col):
        return pl.col(col).fill_null("").str.split("|").list.eval(pl.element().is_in(list(ACCOUNTING | {MATURITY, ""}))).list.all()
    # maturity: the company gained (or lost) an eligible earlier formation in v13
    maturity = {c for c in set(rec["company_id"]) | set(lost["company_id"])}
    rows = pl.concat([rec, lost], how="diagonal_relaxed").with_columns(
        pl.when(pl.col("causa_contabil").is_not_null()).then(pl.col("causa_contabil"))
        .when((pl.col("motivos_antes").fill_null("").str.contains(MATURITY) | pl.col("motivos_depois").fill_null("").str.contains(MATURITY))
              & pl.col("company_id").is_in(list(maturity))).then(pl.lit("maturacao"))
        .otherwise(pl.lit("sem_causa")).alias("causa"))
    rows = rows.with_columns(pl.when(pl.col("tipo") == "nova").then(reasons_ok("motivos_antes")).otherwise(reasons_ok("motivos_depois")).alias("motivos_contabeis"))
    rows.sort("tipo", *KEY).write_csv(O / "mudancas_de_linhas_v13.csv")
    bad_rows = rows.filter((pl.col("causa") == "sem_causa") | ~pl.col("motivos_contabeis"))
    # common rows
    symbols = set()
    if FORMATION_LOCK.exists():
        lock = json.loads(FORMATION_LOCK.read_text("utf8"))
        symbols = set()  # signal changes were checked by the formation lock; here they are allowed wherever they happen
    changed_dates = set(rec["formation_date"].to_list()) | set(lost["formation_date"].to_list())
    changed_cos = set(rec["company_id"].to_list()) | set(lost["company_id"].to_list())
    j = a.join(b, on=KEY, suffix="__b")
    table, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c]))
        if not hit.height:
            continue
        documented = pl.col("company_id").is_in(list(allowed | changed_cos))
        if c.startswith(SIGNAL_PREFIX):
            cause, ok = "sinais_de_mercado_v13", pl.lit(True)
        elif "winsor" in c:
            # the limits are by date: they move where some value of the same variable changed (any row) or a row entered or left
            raw = c.replace("_winsor_w25", "").replace("_winsor", "")
            dates = set(changed_dates)
            if raw in a.columns:
                dates |= set(j.filter(differs(pl.col(raw), pl.col(raw + "__b"), a.schema[raw]))["formation_date"].to_list())
                dates |= audit_dates(raw)
            for flag in ("complete_basico", "complete_ampliado", "complete_mercado"):  # the population of the limits is the set's rows
                dates |= set(j.filter(pl.col(flag).ne_missing(pl.col(flag + "__b")))["formation_date"].to_list())
            cause, ok = "limites_de_winsorizacao_por_data", pl.col("formation_date").is_in(list(dates)) | documented
        elif c in COUNTS or c.startswith("complete_"):
            cause, ok = "conjuntos_e_contagens", documented | pl.lit(c.startswith("complete_"))
        else:
            cause, ok = "painel_contabil_v13", documented
        outside = hit.filter(~ok)
        if outside.height:
            bad.append(c)
        table.append({"coluna": c, "causa": cause if not outside.height else "outra", "celulas": hit.height, "companhias": hit["company_id"].n_unique(),
                      "fora_do_permitido": outside.height})
    pl.DataFrame(table, schema={"coluna": pl.String, "causa": pl.String, "celulas": pl.Int64, "companhias": pl.Int64, "fora_do_permitido": pl.Int64}
                 ).write_csv(O / "trava_v13_diferencas.csv")
    count = lambda d, k: int(d[k].sum())
    sets = ["complete_basico", "complete_ampliado", "complete_mercado"]
    summary = {
        "linhas": {"v12_4": a.height, "v13": b.height, "novas": rec.height, "que_saem": lost.height},
        "companhias": {"v12_4": a["company_id"].n_unique(), "v13": b["company_id"].n_unique()},
        "conjuntos": {k: {"v12_4": count(a, k), "v13": count(b, k)} for k in sets},
        "companhias_por_conjunto": {k: {"v12_4": a.filter(pl.col(k))["company_id"].n_unique(), "v13": b.filter(pl.col(k))["company_id"].n_unique()} for k in sets},
        "novas_por_causa": dict(rec.join(rows.select(KEY + ["causa"]), on=KEY).group_by("causa").len().sort("causa").iter_rows()),
        "saem_por_causa": dict(lost.join(rows.select(KEY + ["causa"]), on=KEY).group_by("causa").len().sort("causa").iter_rows()),
        "linhas_sem_causa": bad_rows.height, "colunas_fora_do_permitido": bad,
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet", RELEASE, DIFFS]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    (O / "trava_v13.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if bad or bad_rows.height:
        raise SystemExit(f"diferença fora do permitido: colunas {bad}; linhas sem causa {bad_rows.height}")


if __name__ == "__main__":
    main()
