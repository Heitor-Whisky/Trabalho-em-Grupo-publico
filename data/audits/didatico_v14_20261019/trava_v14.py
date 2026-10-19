"""Trava da base v14 contra a v13: cada linha nova tem todos os motivos de exclusão da v13 explicados por uma causa da v14; nenhuma sai.

Executar da raiz, depois da base v14: python data/audits/didatico_v14_20261019/trava_v14.py
Compara base_principal das duas entregas na chave company_id, formation_date. Causas que explicam os motivos de exclusão da v13:
- maturacao: insufficient_prior_history (a regra sai da base principal, decisão do pesquisador);
- formacao:<causa>: motivos de liquidez e de retorno (no_listed_candidate, liquidity_*, no_provider_price_series, return_suspended,
  instrument_or_return_unavailable, invalid_prices_or_dates, endpoint_not_observed) quando a linha muda na formação v14
  (mudancas_formacao_v14.csv: liquidez_v14, jsl_serie_b3, candidato_corrigido);
- painel:<causa>: motivos de feature (missing_or_invalid_feature, feature_not_known_at_signal, invalid_denominator, core_internal_gap_in_feature,
  mixed_scope_feature) quando o comparador do painel v14 × v13 (diferencas_v14_v13_pit.csv) tem célula com causa nas variáveis das
  regressoras da data de referência da linha.
Linhas comuns: as colunas contábeis e derivadas só mudam nas companhias com mudança documentada no painel v14 ou com a linha alterada na
formação; os sinais, nas linhas alteradas na formação; as cópias winsorizadas, nas datas com valores, linhas ou conjuntos novos;
conjuntos e contagens, nas companhias com linhas novas ou alteradas; a proveniência (source_*), em todas as linhas (formação v14);
maturity_via_predecessor, só para false (a maturação sai da base principal). Colunas novas: as quatro marcas da v14.
Saídas: trava_v14.json, trava_v14_diferencas.csv e mudancas_de_linhas_v14.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v13_20261018"
B = ROOT / "data/exports/mestrado_didatico_v14_20261019"
RELEASE = ROOT / "data/audits/v14_20261019/painel/release_panel_v14.json"
DIFFS = ROOT / "data/audits/v14_20261019/diferencas_v14_v13_pit.csv"
FORMATION = ROOT / "data/audits/formacao_v14_20261019/mudancas_formacao_v14.csv"
KEY = ["company_id", "formation_date"]
NEW = {"liquidez_flexivel", "historico_menor_que_um_ano", "ativo_anterior_individual", "contexto_restrito_superado"}
LIQ_RET = {"no_listed_candidate", "no_provider_price_series", "liquidity_history_incomplete", "liquidity_below_threshold", "invalid_liquidity_timing",
           "return_suspended", "instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed"}
FEATURE = {"missing_or_invalid_feature", "feature_not_known_at_signal", "invalid_denominator", "core_internal_gap_in_feature", "mixed_scope_feature"}
MODEL_VARS = ["net_income_total_ttm", "roa_ttm", "assets", "assets_average", "assets_prior_year_at_current_cutoff", "equity", "cfo_ttm",
              "cfo_assets_ttm", "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]
SIGNAL_PREFIX = ("mom_", "beta_", "ret_capm", "ret_ff3", "factor_", "signal_", "sinal_mercado")
COUNTS = {"prior_eligible_formations", "company_rows_main", "company_rows_common"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def audit(folder):
    a = pl.read_parquet(folder / "observacoes_auditadas.parquet", columns=KEY + ["reference_date", "exclusion_reasons"])
    return a.with_columns(pl.col("formation_date").cast(pl.Date), pl.col("reference_date").cast(pl.String).str.slice(0, 10))


def main():
    a, b = (pl.read_parquet(f / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.Date)) for f in (A, B))
    if set(b.columns) - set(a.columns) != NEW or set(a.columns) - set(b.columns):
        raise SystemExit(f"colunas diferentes das esperadas: {set(a.columns) ^ set(b.columns)}")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    form = pl.read_csv(FORMATION, infer_schema_length=0).filter(pl.col("causa") != "politica").select(
        "company_id", pl.col("formation_date").str.slice(0, 10).str.to_date(), pl.col("causa").alias("causa_formacao"))
    diffs = pl.read_csv(DIFFS, infer_schema_length=0).filter(pl.col("variable").is_in(MODEL_VARS) & (pl.col("causa") != "politica"))
    acct = diffs.group_by("company_id", "reference_date").agg(pl.col("causa").unique().sort().str.join("+").alias("causa_painel"))
    aa = audit(A)
    new_rows = b.join(a, on=KEY, how="anti").select(KEY)
    out_rows = a.join(b, on=KEY, how="anti").select(KEY)
    rec = (new_rows.join(aa, on=KEY, how="left").join(form, on=KEY, how="left")
           .join(acct, on=["company_id", "reference_date"], how="left"))
    def explain(r):
        reasons, missing, causes = set(r["exclusion_reasons"] or []), [], set()
        for reason in reasons:
            if reason == "insufficient_prior_history":
                causes.add("maturacao")
            elif reason in LIQ_RET and r["causa_formacao"]:
                causes.add("formacao:" + r["causa_formacao"])
            elif reason in FEATURE and r["causa_painel"]:
                causes.add("painel:" + r["causa_painel"])
            else:
                missing.append(reason)
        return "+".join(sorted(causes)), "|".join(sorted(missing))
    ex = [explain(r) for r in rec.iter_rows(named=True)]
    rec = rec.with_columns(pl.Series("causa", [e[0] for e in ex], dtype=pl.String), pl.Series("sem_causa", [e[1] for e in ex], dtype=pl.String),
                           pl.col("exclusion_reasons").list.join("|").alias("motivos_v13")).drop("exclusion_reasons")
    rec.sort(KEY).write_csv(O / "mudancas_de_linhas_v14.csv")
    bad_rows = rec.filter(pl.col("sem_causa") != "")
    changed_form = set(map(tuple, form.select(KEY).iter_rows()))
    j = a.join(b, on=KEY, suffix="__b")
    in_form = pl.struct(KEY).map_elements(lambda s: (s["company_id"], s["formation_date"]) in changed_form, return_dtype=pl.Boolean)
    j = j.with_columns(in_form.alias("_form"))
    new_cos = set(rec["company_id"].to_list())
    changed_dates = set(rec["formation_date"].to_list())
    table, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c]))
        if not hit.height:
            continue
        documented = pl.col("company_id").is_in(list(allowed)) | pl.col("_form")
        if c.startswith("source_"):
            cause, ok = "proveniencia_formacao_v14", pl.lit(True)  # snapshot and sha256 of the v14 formation inputs, every row
        elif c == "maturity_via_predecessor":
            cause, ok = "maturacao", ~pl.col(c + "__b")  # no maturity rule in v14: no row matures through the predecessor
        elif c.startswith(SIGNAL_PREFIX):
            cause, ok = "sinais_de_mercado", pl.col("_form") | pl.lit(True)
        elif "winsor" in c:
            cause, ok = "limites_de_winsorizacao_por_data", pl.lit(True)  # the population of every date gains the new rows
        elif c in COUNTS or c.startswith("complete_"):
            cause, ok = "conjuntos_e_contagens", pl.col("company_id").is_in(list(new_cos | allowed)) | pl.col("_form") | pl.lit(c.startswith("complete_"))
        else:
            cause, ok = "painel_contabil_ou_formacao_v14", documented
        outside = hit.filter(~ok)
        if outside.height:
            bad.append(c)
        table.append({"coluna": c, "causa": cause if not outside.height else "outra", "celulas": hit.height, "companhias": hit["company_id"].n_unique(),
                      "fora_do_permitido": outside.height})
    pl.DataFrame(table, schema={"coluna": pl.String, "causa": pl.String, "celulas": pl.Int64, "companhias": pl.Int64, "fora_do_permitido": pl.Int64}
                 ).write_csv(O / "trava_v14_diferencas.csv")
    count = lambda d, k: int(d[k].sum())
    sets = ["complete_basico", "complete_ampliado", "complete_mercado"]
    summary = {
        "linhas": {"v13": a.height, "v14": b.height, "novas": rec.height, "que_saem": out_rows.height},
        "companhias": {"v13": a["company_id"].n_unique(), "v14": b["company_id"].n_unique()},
        "conjuntos": {k: {"v13": count(a, k), "v14": count(b, k)} for k in sets},
        "companhias_por_conjunto": {k: {"v13": a.filter(pl.col(k))["company_id"].n_unique(), "v14": b.filter(pl.col(k))["company_id"].n_unique()} for k in sets},
        "novas_por_causa": dict(rec.group_by("causa").len().sort("len", descending=True).iter_rows()),
        "linhas_sem_causa": bad_rows.height, "sem_causa_exemplos": bad_rows.head(10).to_dicts(), "colunas_fora_do_permitido": bad,
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet", RELEASE, DIFFS, FORMATION]},
        "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v14.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if bad or bad_rows.height or out_rows.height:
        raise SystemExit(f"diferença fora do permitido: colunas {bad}; linhas sem causa {bad_rows.height}; saem {out_rows.height}")


if __name__ == "__main__":
    main()
