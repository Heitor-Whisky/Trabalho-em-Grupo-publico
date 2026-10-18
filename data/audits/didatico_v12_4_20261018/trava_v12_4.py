"""Trava da base v12.4 contra a v12.3: linhas novas só pelas pontas comprovadas na B3; nas comuns, só os sinais e o valor das units.

Executar da raiz, depois da base v12.4: python data/audits/didatico_v12_4_20261018/trava_v12_4.py
Compara base_principal das duas entregas na chave company_id, formation_date. Exige:
- nenhuma linha da v12.3 sai;
- toda linha nova tinha, na v12.3, endpoint_not_observed como único motivo de exclusão (filtros_perdas/auditoria da v12.3) e tem, na
  formação v12.4, uma ponta comprovada pela B3 (entry/exit_traded_b3_3m); a tabela recuperacoes_v12_4.csv dá, para cada uma, o papel, as
  datas, as pontas comprovadas, o retorno e os conjuntos (básico, ampliado, mercado) que ela passa a integrar;
- nas linhas comuns, toda coluna da v12.3 idêntica, salvo
  - sinais de mercado e as suas cópias winsorizadas e metadados (momento, betas, retornos ajustados, factor_status_3m, mom_adjustment,
    beta_months_*), por janelas encerradas e sucessões;
  - market_value, ln_me, bm e metadados nos meses das units (data/research/ff3_capitalizacao_v12_4_20261018), e as cópias winsorizadas do
    B/M (limites das datas);
  - complete_mercado, pelas causas acima;
  - prior_eligible_formations, company_rows_main e company_rows_common só nas companhias com linhas novas (contagens por companhia);
  - as cópias winsorizadas dos retornos só nas datas com linhas novas (a população dos limites inclui as linhas com retorno realizado);
  - a identificação do arquivo da formação;
- colunas novas: preco_bruto_abaixo_1, entry_traded_b3_3m, exit_traded_b3_3m e beta_months_predecessor.
Saídas: trava_v12_4.json, trava_v12_4_diferencas.csv e recuperacoes_v12_4.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v12_3_20261018"
B = ROOT / "data/exports/mestrado_didatico_v12_4_20261018"
FORMATION = ROOT / "data/audits/formacao_v12_4_20261018/resultado/painel_formacao.parquet"
UNITS = ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv"
KEY = ["company_id", "formation_date"]
NEW = {"preco_bruto_abaixo_1", "entry_traded_b3_3m", "exit_traded_b3_3m", "beta_months_predecessor"}
SIGNAL_PREFIX = ("mom_", "beta_", "ret_capm", "ret_ff3", "factor_", "signal_")
CAP_PREFIX = ("market_value", "ln_me", "bm")
COUNTS = {"prior_eligible_formations", "company_rows_main", "company_rows_common"}
SOURCE = {"source_entry_snapshot", "source_exit_snapshot"}
# returns are winsorized over the rows with realized returns of each date: the new rows move the limits of their dates only
RETURN_WINSOR = {f"{c}{s}" for c in ["return_future_pct", "excess_return_pct", "return_volume_first_pct", "excess_rf_pct"] for s in ["_winsor", "_winsor_w25"]}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def exclusions_v12_3():
    a = pl.read_parquet(A / "observacoes_auditadas.parquet", columns=KEY + ["exclusion_reasons"])
    return a.with_columns(pl.col("exclusion_reasons").list.join("|"))


def main():
    a, b = pl.read_parquet(A / "base_principal.parquet"), pl.read_parquet(B / "base_principal.parquet")
    if set(b.columns) - set(a.columns) != NEW or set(a.columns) - set(b.columns):
        raise SystemExit(f"colunas diferentes das esperadas: {set(b.columns) ^ set(a.columns)}")
    out_rows = a.join(b, on=KEY, how="anti")
    new_rows = b.join(a, on=KEY, how="anti")
    f = pl.read_parquet(FORMATION, columns=KEY + ["entry_traded_b3_3m", "exit_traded_b3_3m", "return_status_3m"]).with_columns(pl.col("formation_date").cast(b.schema["formation_date"]))
    audit = exclusions_v12_3()
    reasons = None
    if audit is not None and "exclusion_reasons" in audit.columns:
        reasons = audit.select(KEY + [pl.col("exclusion_reasons").alias("motivos_v12_3")]).with_columns(pl.col("formation_date").cast(b.schema["formation_date"]))
    rec = new_rows.select(KEY + ["name", "ticker", "provider_symbol", "entry_date", "exit_date", "return_future_pct", "price_source", "complete_basico",
                                 "complete_ampliado", "complete_mercado", "preco_bruto_abaixo_1"]).join(f, on=KEY, how="left", suffix="_f")
    if reasons is not None:
        rec = rec.join(reasons, on=KEY, how="left")
    rec = rec.with_columns(pl.lit("ponta sem volume no Yahoo comprovada por negócio do mesmo papel na B3 (endpoint_b3_trades); demais critérios já atendidos").alias("justificativa"))
    bad_new = rec.filter(~(pl.col("entry_traded_b3_3m").fill_null(False) | pl.col("exit_traded_b3_3m").fill_null(False)))
    if reasons is not None:
        bad_new = pl.concat([bad_new, rec.filter(pl.col("motivos_v12_3") != "endpoint_not_observed")], how="diagonal_relaxed").unique(KEY)
    rec.sort(KEY).write_csv(O / "recuperacoes_v12_4.csv")
    units = pl.read_csv(UNITS, infer_schema_length=0).select("company_id", "ano_mes").with_columns(pl.lit(True).alias("_unit"))
    new_cos = set(new_rows["company_id"].to_list())
    new_dates = new_rows["formation_date"].cast(pl.Date).unique().to_list()
    j = a.join(b, on=KEY, suffix="__b").with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes")).join(
        units, on=["company_id", "ano_mes"], how="left").with_columns(pl.col("_unit").fill_null(False))
    rows, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c]))
        if not hit.height:
            continue
        if c.startswith(SIGNAL_PREFIX) or c == "sinal_mercado_ajustado":
            cause, allowed = "sinais_de_mercado_v12_4", pl.lit(True)
        elif c in RETURN_WINSOR:
            cause, allowed = "limites_dos_retornos_nas_datas_com_linhas_novas", pl.col("formation_date").cast(pl.Date).is_in(new_dates)
        elif c in ("bm_winsor", "bm_winsor_w25"):
            cause, allowed = "limites_bm_por_data", pl.lit(True)
        elif c.startswith(CAP_PREFIX):
            cause, allowed = "capitalizacao_units", pl.col("_unit")
        elif c == "complete_mercado":
            cause, allowed = "conjunto_mercado", pl.lit(True)
        elif c in COUNTS:
            cause, allowed = "contagens_da_companhia", pl.col("company_id").is_in(list(new_cos))
        elif c in SOURCE:
            cause, allowed = "insumo_formacao_v12_4", pl.lit(True)
        else:
            cause, allowed = "outra", pl.lit(False)
        outside = hit.filter(~allowed).height
        if outside:
            bad.append(c)
        rows.append({"column": c, "cause": cause if not outside else "outra", "celulas": hit.height, "fora_do_permitido": outside})
    table = pl.DataFrame(rows, schema={"column": pl.String, "cause": pl.String, "celulas": pl.Int64, "fora_do_permitido": pl.Int64})
    table.write_csv(O / "trava_v12_4_diferencas.csv")
    count = lambda d, c: int(d[c].sum())
    summary = {
        "linhas": {"v12_3": a.height, "v12_4": b.height, "novas": new_rows.height, "que_saem": out_rows.height},
        "companhias": {"v12_3": a["company_id"].n_unique(), "v12_4": b["company_id"].n_unique()},
        "conjuntos": {k: {"v12_3": count(a, k), "v12_4": count(b, k)} for k in ["complete_basico", "complete_ampliado", "complete_mercado"]},
        "novas_por_companhia": dict(new_rows.group_by("name").len().sort("len", descending=True).iter_rows()),
        "novas_nos_conjuntos": {k: count(new_rows, k) for k in ["complete_basico", "complete_ampliado", "complete_mercado"]},
        "novas_fora_da_regra": bad_new.height, "celulas_por_causa": dict(table.group_by("cause").agg(pl.col("celulas").sum()).sort("cause").iter_rows()),
        "outra": bad,
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet", FORMATION, UNITS]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    (O / "trava_v12_4.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if bad or out_rows.height or bad_new.height:
        raise SystemExit(f"diferença fora do permitido: {bad}; saem {out_rows.height}; novas fora da regra {bad_new.height}")


if __name__ == "__main__":
    main()
