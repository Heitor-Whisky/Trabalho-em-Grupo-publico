"""Trava da formação v14 contra a v13: cada linha cuja escolha de instrumento, liquidez ou retorno muda tem uma causa da v14.

Executar da raiz, depois da formação v14: python data/audits/formacao_v14_20261019/comparar_formacao_v14.py
Compara painel_formacao.parquet de resultado/ com o da v13 (data/audits/formacao_v13_20261018/resultado), na chave company_id,
formation_date (as mesmas linhas). Causas, por linha:
- jsl_serie_b3: JSL (BR_CVM_022020), intervalo 2011-2020 pela série JSLG3.B3;
- candidato_corrigido: o papel candidato teve a censura de 2011 ou o fim de cobertura de 2026 corrigidos (candidatos_v14.csv);
- liquidez_v14: a linha passa a selecionada pelo nível flexível (selection_tier = fallback: presença de 0,90 ou 6 meses de histórico);
- painel_contabil_v14: só colunas contábeis mudam, numa companhia com mudança documentada no painel v14 (release_panel_v14.json);
- politica: só a identificação da política de comparabilidade (todas as linhas).
Nas linhas sem nenhuma dessas causas, todas as colunas têm de ser idênticas. Coluna nova: selection_tier. Invariantes: nas linhas
selecionadas nas duas versões, o papel (provider_symbol) não muda, salvo jsl_serie_b3 e candidato_corrigido; nenhuma linha deixa de ser
selecionada; toda linha nova selecionada fora dessas causas vem do nível flexível. Saídas: trava_formacao_v14.json e mudancas_formacao_v14.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v13_20261018/resultado/painel_formacao.parquet"
B = O / "resultado/painel_formacao.parquet"
RELEASE = ROOT / "data/audits/v14_20261019/painel/release_panel_v14.json"
RECEIPT = O / "preparar_formacao_v14.json"
KEY = ["company_id", "formation_date"]
POLICY = {"comparability_policy", "comparability_policy_version", "comparability_policy_sha256"}
SELECTION = ["selection_status", "selection_reason", "provider_symbol", "ticker", "instrument_id"]
LIQUIDITY = ["presence", "coverage_fraction", "full_history", "calculable", "expected_sessions", "covered_sessions", "traded_sessions",
             "mean_daily_volume", "liquidity_95", "occurrence_start", "occurrence_end", "window_start", "candidate_count", "eligible_count"]


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    a, b = pl.read_parquet(A), pl.read_parquet(B)
    if set(b.columns) - set(a.columns) != {"selection_tier"} or set(a.columns) - set(b.columns) or a.height != b.height:
        raise SystemExit(f"colunas ou linhas diferentes: {set(a.columns) ^ set(b.columns)}, {a.height} x {b.height}")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    receipt = json.loads(RECEIPT.read_text("utf8"))["correcoes"]["candidates"]
    fixed = {(r["company_id"], r["ticker"]) for r in receipt["censura_2011"] + receipt["reabertos_2026"]}
    j = a.join(b, on=KEY, how="inner", suffix="__b")
    cols = [c for c in a.columns if c not in KEY]
    j = j.with_columns(pl.col("selection_tier").alias("selection_tier__b"))
    changed_cols = {c: differs(pl.col(c), pl.col(c + "__b"), a.schema[c]) for c in cols}
    j = j.with_columns(
        pl.any_horizontal([changed_cols[c] for c in SELECTION if c in a.columns]).alias("_sel"),
        pl.any_horizontal([changed_cols[c] for c in LIQUIDITY if c in a.columns]).alias("_liq"),
        pl.any_horizontal([changed_cols[c] for c in cols if c not in POLICY]).alias("_any"))
    tick = pl.struct(["company_id", pl.coalesce("candidate_ticker", "ticker")]).map_elements(lambda s: (s["company_id"], s["candidate_ticker"]) in fixed, return_dtype=pl.Boolean)
    tick_b = pl.struct(["company_id", pl.coalesce("candidate_ticker__b", "ticker__b").alias("candidate_ticker")]).map_elements(
        lambda s: (s["company_id"], s["candidate_ticker"]) in fixed, return_dtype=pl.Boolean)
    cause = (pl.when(~pl.col("_any")).then(pl.lit("politica"))
             .when(pl.col("company_id") == "BR_CVM_022020").then(pl.lit("jsl_serie_b3"))
             .when((pl.col("_sel") | pl.col("_liq")) & (tick | tick_b)).then(pl.lit("candidato_corrigido"))
             .when(pl.col("_sel") | pl.col("_liq")).then(pl.lit("liquidez_v14"))
             .when(pl.col("company_id").is_in(list(allowed))).then(pl.lit("painel_contabil_v14"))
             .otherwise(pl.lit("outra")))
    j = j.with_columns(cause.alias("causa"))
    # rows changed only by liquidity must have a liquidity reason: selected in v14 under the new rule, or measures changed
    j.filter(pl.col("causa") != "politica").select(KEY + ["causa", "selection_status", "selection_status__b", "selection_reason", "selection_reason__b",
                                                          "ticker", "ticker__b", "selection_tier__b", "presence", "presence__b", "return_status_3m", "return_status_3m__b"]
                                                   ).sort(KEY).write_csv(O / "mudancas_formacao_v14.csv")
    # accounting-only rows: no selection, liquidity or return column may differ
    returns = [c for c in cols if c.endswith("_3m") or c.startswith("return")]
    acct_bad = j.filter((pl.col("causa") == "painel_contabil_v14") & pl.any_horizontal([changed_cols[c] for c in returns]))
    by = dict(j.group_by("causa").len().sort("causa").iter_rows())
    both = (pl.col("selection_status") == "selected") & (pl.col("selection_status__b") == "selected")
    swapped = j.filter(both & (pl.col("provider_symbol") != pl.col("provider_symbol__b")) & ~pl.col("causa").is_in(["jsl_serie_b3", "candidato_corrigido"]))
    gained = (pl.col("selection_status") != "selected") & (pl.col("selection_status__b") == "selected")
    not_fallback = j.filter(gained & (pl.col("causa") == "liquidez_v14") & (pl.col("selection_tier__b") != "fallback"))
    sel = j.filter(pl.col("causa").is_in(["liquidez_v14", "jsl_serie_b3", "candidato_corrigido"]))
    result = {"linhas": b.height, "por_causa": by, "outra": by.get("outra", 0), "contabeis_com_retorno_alterado": acct_bad.height,
              "selecionadas": {"v13": int((a["selection_status"] == "selected").sum()), "v14": int((b["selection_status"] == "selected").sum())},
              "passam_a_selecionadas": sel.filter((pl.col("selection_status") != "selected") & (pl.col("selection_status__b") == "selected")).height,
              "deixam_de_ser_selecionadas": sel.filter((pl.col("selection_status") == "selected") & (pl.col("selection_status__b") != "selected")).height,
              "papel_trocado_sem_causa": swapped.height, "novas_sem_nivel_flexivel": not_fallback.height,
              "selecao_por_nivel_v14": dict(b.group_by("selection_tier").len().sort("selection_tier").iter_rows()),
              "retorno_observado": {"v13": int((a["return_status_3m"] == "observed").sum()), "v14": int((b["return_status_3m"] == "observed").sum())},
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A, B, RELEASE]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_formacao_v14.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if result["outra"] or acct_bad.height or result["deixam_de_ser_selecionadas"] or swapped.height or not_fallback.height:
        raise SystemExit("diferença fora do permitido")


if __name__ == "__main__":
    main()
