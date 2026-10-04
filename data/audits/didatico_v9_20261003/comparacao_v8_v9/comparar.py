"""Base v9 x v8: cada linha ganha ou perdida e cada célula alterada atribuída a um ponto do plano da v9.

Executar da raiz: python data/audits/didatico_v9_20261003/comparacao_v8_v9/comparar.py
Pontos (docs/pesquisa/PLANO_BASE_V9_ADIADO.md): 1 correções de retorno; 2 winsorização sobre a população da formação;
3 maturação pelas datas elegíveis na formação; 4 alertas por janela (sem efeito na amostra principal); 5 crescimento da
receita (zero por ausência vira nulo); 6 cobertura (só tabelas); 7 companhias recuperadas e período da PRIO Forte.
- Linhas: as das recuperadas são do ponto 7. Nas 277, o motivo de exclusão da linha na versão que a perdeu
  (observacoes_auditadas) diz o ponto: maturação (3), crescimento (5) ou outro (listado).
- Células das linhas mantidas, fora das winsorizadas: retorno, preços e excessos das janelas corrigidas (1) e o
  crescimento corrigido (5); qualquer outra diferença é listada como não atribuída.
- Winsorizadas: mudam pela população do ponto 2 e pela composição de cada data (pontos 3 e 7); contadas por coluna.
Saídas: resumo.json, linhas_ganhas_perdidas.csv, celulas_alteradas.csv, descritivas_v8_v9.csv.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V8 = ROOT / "data/exports/mestrado_didatico_v8_20261002"
V9 = ROOT / "data/exports/mestrado_didatico_v9_20261003"
CORRECTIONS = ROOT / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet"
SEL = ROOT / "data/research/round14/selecao_335.parquet"
MATURITY = "insufficient_prior_history"  # maturity step code in observacoes_auditadas
RETURN_COLUMNS = {"return_future_pct", "return_raw", "entry_adjusted_close", "exit_adjusted_close", "return_source", "excess_return_pct",
                  "excess_rf_pct", "return_volume_first_pct", "alt_return_raw", "price_source"}


def reason_point(reasons):
    text = " ".join(list(reasons) if reasons is not None else [])
    if MATURITY in text or "maturity" in text:
        return "3_maturacao"
    if "revenue" in text or "growth" in text or "feature" in text:
        return "5_crescimento_ou_indicador"
    return "outro"


def main():
    a = pl.read_parquet(V8 / "base_principal.parquet")
    b = pl.read_parquet(V9 / "base_principal.parquet")
    audit_a = pl.read_parquet(V8 / "observacoes_auditadas.parquet", columns=["estimation_id", "exclusion_reasons", "primary_exclusion"])
    audit_b = pl.read_parquet(V9 / "observacoes_auditadas.parquet", columns=["estimation_id", "exclusion_reasons", "primary_exclusion"])
    ids58 = pl.read_parquet(SEL).filter(pl.col("reasons").list.contains("recovered_round14_boundary_review"))["company_id"].to_list()
    corr = pl.read_parquet(CORRECTIONS).select("company_id", pl.col("formation_date").cast(pl.Date)).with_columns(pl.lit(True).alias("corrigida"))
    only_a = a.join(b.select("estimation_id"), on="estimation_id", how="anti")
    only_b = b.join(a.select("estimation_id"), on="estimation_id", how="anti")
    gained = only_b.select("estimation_id", "company_id", "formation_date").join(audit_a, on="estimation_id", how="left").with_columns(
        pl.when(pl.col("company_id").is_in(ids58)).then(pl.lit("7_recuperada"))
        .otherwise(pl.col("exclusion_reasons").map_elements(reason_point, return_dtype=pl.String)).alias("ponto"),
        pl.lit("ganha_na_v9").alias("mudanca"))
    lost = only_a.select("estimation_id", "company_id", "formation_date").join(audit_b, on="estimation_id", how="left").with_columns(
        pl.col("exclusion_reasons").map_elements(reason_point, return_dtype=pl.String).alias("ponto"), pl.lit("perdida_na_v9").alias("mudanca"))
    rows = pl.concat([gained, lost], how="diagonal_relaxed").with_columns(pl.col("exclusion_reasons").list.join(";"))
    rows.write_csv(O / "linhas_ganhas_perdidas.csv")
    both = a.join(b.select("estimation_id"), on="estimation_id", how="semi")
    cols = [c for c in a.columns if c in b.columns and c != "estimation_id"]
    plain = [c for c in cols if "_winsor" not in c and c not in ("company_id", "formation_date")]
    j = both.select(["estimation_id", "company_id", "formation_date"] + plain).join(
        b.select(["estimation_id"] + plain), on="estimation_id", suffix="__v9").with_columns(pl.col("formation_date").cast(pl.Date)).join(
        corr, on=["company_id", "formation_date"], how="left").with_columns(pl.col("corrigida").fill_null(False))
    cells = []
    for c in plain:
        if c in ("company_id", "formation_date"):
            continue
        x, y = pl.col(c), pl.col(c + "__v9")
        if a.schema[c].is_numeric():
            diff = (x.is_null() != y.is_null()) | ((x - y).abs() > 1e-9)
        elif a.schema[c].is_nested():
            diff = x.ne_missing(y)
        else:
            diff = x.cast(pl.String).ne_missing(y.cast(pl.String))
        d = j.filter(diff)
        if d.height:
            corrected = d.filter(pl.col("corrigida")).height
            growth = d.height if "revenue" in c or "growth" in c else 0
            cells.append({"coluna": c, "celulas": d.height, "nas_janelas_corrigidas_1": corrected, "crescimento_5": growth,
                          "proveniencia": d.height if c.startswith("source_") and c.endswith(("chart_sha256", "snapshot")) else 0,
                      "nao_atribuidas": 0 if c.startswith("source_") and c.endswith(("chart_sha256", "snapshot")) else d.height - max(corrected if c in RETURN_COLUMNS or "return" in c or "adjusted" in c or "excess" in c or "source" in c else 0, growth)})
    winsor = []
    for c in [c for c in cols if "_winsor" in c]:
        x, y = pl.col(c), pl.col(c + "__v9")
        jj = both.select("estimation_id", c).join(b.select("estimation_id", c), on="estimation_id", suffix="__v9")
        winsor.append({"coluna": c, "celulas": jj.filter((x.is_null() != y.is_null()) | ((x - y).abs() > 1e-9)).height})
    cell_table = pl.DataFrame(cells + [{"coluna": w["coluna"], "celulas": w["celulas"], "nas_janelas_corrigidas_1": 0, "crescimento_5": 0,
                                        "nao_atribuidas": 0, "winsorizada_2_3_7": w["celulas"]} for w in winsor], infer_schema_length=None)
    cell_table.write_csv(O / "celulas_alteradas.csv")
    stats = []
    for c in ["return_future_pct_winsor", "roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "cfo_assets_pct_winsor", "revenue_growth_pct_winsor",
              "debt_assets_pct_winsor", "cash_assets_pct_winsor", "asset_turnover_winsor", "excess_rf_pct_winsor"]:
        for label, f in [("v8", a), ("v9", b), ("v9_277", b.filter(~pl.col("company_id").is_in(ids58))), ("v9_recuperadas", b.filter(pl.col("company_id").is_in(ids58)))]:
            if c in f.columns:
                s = f[c].drop_nulls()
                stats.append({"variavel": c, "base": label, "n": s.len(), "media": s.mean(), "mediana": s.median(), "dp": s.std(), "p01": s.quantile(0.01), "p99": s.quantile(0.99)})
    pl.DataFrame(stats).write_csv(O / "descritivas_v8_v9.csv")
    unexplained = [c for c in cells if c["nao_atribuidas"]]
    summary = {"v8": {"linhas": a.height, "companhias": a["company_id"].n_unique()},
               "v9": {"linhas": b.height, "companhias": b["company_id"].n_unique(), "linhas_recuperadas": b.filter(pl.col("company_id").is_in(ids58)).height,
                      "companhias_recuperadas": b.filter(pl.col("company_id").is_in(ids58))["company_id"].n_unique()},
               "linhas_em_ambas": both.height, "ganhas_na_v9": only_b.height, "perdidas_na_v9": only_a.height,
               "linhas_por_ponto": rows.group_by("mudanca", "ponto").len().sort("mudanca", "ponto").to_dicts(),
               "linhas_outro_motivo": rows.filter(pl.col("ponto") == "outro").select("mudanca", "estimation_id", "primary_exclusion", "exclusion_reasons").to_dicts(),
               "janelas_corrigidas_na_base_v9": j.filter(pl.col("corrigida")).height,
               "colunas_alteradas_nao_winsorizadas": cells, "colunas_com_celulas_nao_atribuidas": unexplained,
               "winsorizadas_alteradas": winsor}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["v8", "v9", "linhas_em_ambas", "ganhas_na_v9", "perdidas_na_v9", "linhas_por_ponto",
                                              "janelas_corrigidas_na_base_v9", "colunas_com_celulas_nao_atribuidas"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()

