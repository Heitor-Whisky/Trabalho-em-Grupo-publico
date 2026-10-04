"""Trava do marco v11-a contra a base v9: toda diferença tem de ter uma causa da lista permitida (plano v11, Verificação).

Executar da raiz: python data/audits/didatico_v11_20261004/trava_v11a.py [pasta_do_marco]
(padrão: data/audits/didatico_v11_20261004/marco_v11a). Compara base_principal.parquet do marco com a da v9
(data/exports/mestrado_didatico_v9_20261003) por (company_id, formation_date):
- linhas que entram ou saem, com o motivo de exclusão do outro lado (estado_empresa_data.parquet) e a causa atribuída:
  correcao_retorno (janela em decisoes_retorno_v11a.csv), sucessao_gol_azul, disponibilidade_ate_a_formacao (D3: motivo
  contábil ou de defasagem na v9 e linha com marca de corte na v11), maturacao (motivo de maturação, efeito em cascata de uma
  linha nova da mesma companhia), suspensao (retorno suspenso na v11) ou sem_causa (falha da trava);
- nas linhas comuns, as colunas originais (não winsorizadas) que mudam, por coluna, com a causa: retorno corrigido, valor com
  rota diferente pela regra D3 (marca de corte), correção de valor (NA documentado), cenários/contagens. As colunas winsorizadas
  mudam por construção (máscara de admissibilidade, D8) e só têm os limites registrados.
Saídas na pasta do marco: trava_v9.json e trava_v9_linhas.csv.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
V9 = ROOT / "data/exports/mestrado_didatico_v9_20261003"
DECISIONS = ROOT / "data/audits/revisao_v11_20261004/retornos/decisoes_retorno_v11a.csv"
KEY = ["company_id", "formation_date"]
SUCCESSIONS = {"BR_CVM_019569", "BR_CVM_024112"}
RETURN_COLUMNS = ["return_future_pct", "excess_return_pct", "return_known_date", "return_status_3m", "entry_price_source_3m"]
FEATURES = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct", "cash_assets_pct", "asset_turnover"]


def day(frame):
    return frame.with_columns(pl.col("formation_date").cast(pl.Date))


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/audits/didatico_v11_20261004/marco_v11a"
    a, b = day(pl.read_parquet(V9 / "base_principal.parquet")), day(pl.read_parquet(folder / "base_principal.parquet"))
    sa, sb = day(pl.read_parquet(V9 / "estado_empresa_data.parquet")), day(pl.read_parquet(folder / "estado_empresa_data.parquet"))
    decisions = pl.read_csv(DECISIONS, infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date()).filter(
        pl.col("correction_type") != "mantido").select(KEY + ["fonte", "correction_type"]).unique(KEY)
    marks = [c for c in b.columns if c.endswith("_cutoff_mark")]
    # Companies with an earlier formation that became usable (D3: a statement now known at the signal counts toward maturity).
    eligibility = sa.select(KEY + [pl.col("accounting_usable").alias("_e9")]).join(sb.select(KEY + [pl.col("accounting_usable").alias("_e11")]), on=KEY)
    became = eligibility.filter(~pl.col("_e9").fill_null(False) & pl.col("_e11").fill_null(False)).group_by("company_id").agg(
        pl.col("formation_date").min().alias("_first_new_eligible"))
    added = (b.join(a.select(KEY), on=KEY, how="anti").select(KEY + marks)
             .join(sa.select(KEY + [pl.col("primary_exclusion").alias("motivo_v9")]), on=KEY, how="left")
             .join(decisions, on=KEY, how="left").join(became, on="company_id", how="left"))
    removed = (a.join(b.select(KEY), on=KEY, how="anti").select(KEY)
               .join(sb.select(KEY + [pl.col("primary_exclusion").alias("motivo_v11")]), on=KEY, how="left")
               .join(decisions, on=KEY, how="left"))
    def cause_added(r):
        if r["company_id"] in SUCCESSIONS and r["formation_date"].year >= 2025:
            return "sucessao_gol_azul"
        if r["correction_type"]:
            return "correcao_retorno"
        if r["motivo_v9"] in ("insufficient_prior_history",) or (r["motivo_v9"] and "matur" in r["motivo_v9"]):
            # maturity: an earlier formation of the company became eligible (D3 or a corrected return upstream)
            return "maturacao" if r["_first_new_eligible"] is not None and r["_first_new_eligible"] < r["formation_date"] else "sem_causa"
        if any(r[m] is False for m in marks) or (r["motivo_v9"] or "") in ("sem_demonstracao", "demonstracao_defasada", "contabil_incompleta",
                                                                                "accounting_unusable", "sem_variaveis_obrigatorias"):
            return "disponibilidade_ate_a_formacao"
        return "sem_causa"
    def cause_removed(r):
        if r["correction_type"] == "suspend" or (r["motivo_v11"] or "").startswith("retorno_suspenso") or r["motivo_v11"] == "return_suspended":
            return "suspensao"
        if r["correction_type"]:
            return "correcao_retorno"
        if r["motivo_v11"] and "matur" in r["motivo_v11"]:
            return "maturacao"
        return "sem_causa"
    rows = ([dict(**{k: r[k] for k in KEY}, lado="entra_na_v11a", motivo_outro_lado=r["motivo_v9"], causa=cause_added(r)) for r in added.iter_rows(named=True)]
            + [dict(**{k: r[k] for k in KEY}, lado="sai_na_v11a", motivo_outro_lado=r["motivo_v11"], causa=cause_removed(r)) for r in removed.iter_rows(named=True)])
    lines = pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.Date, "lado": pl.String, "motivo_outro_lado": pl.String, "causa": pl.String})
    common = a.join(b, on=KEY, how="inner", suffix="__v11")
    original = [c for c in a.columns if c not in KEY and "winsor" not in c and c + "__v11" in common.columns]
    changed = {}
    corrected = common.join(decisions, on=KEY, how="semi")
    for c in original:
        if a.schema[c].is_nested():
            continue
        diff = common.filter(pl.col(c).ne_missing(pl.col(c + "__v11")))
        if diff.height:
            feature = next((f for f in FEATURES if c == f or c.startswith(f + "_")), None)
            explained = (diff.join(decisions, on=KEY, how="semi").height if c in RETURN_COLUMNS or c.startswith("return") or c.startswith("excess")
                         else diff.filter(~pl.col(feature + "_cutoff_mark") | pl.col("value_corrections").is_not_null()).height
                         if feature and feature + "_cutoff_mark" in diff.columns
                         else diff.filter(pl.col("value_corrections").is_not_null()).height if "value_corrections" in diff.columns else None)
            changed[c] = dict(linhas=diff.height, explicadas_pela_causa_da_coluna=explained, companhias=diff["company_id"].n_unique())
    winsor = {c: dict(v9=[a[c].min(), a[c].max()], v11a=[b[c].min(), b[c].max()]) for c in a.columns if c.endswith("_winsor") and c in b.columns}
    summary = {"v9": {"linhas": a.height, "companhias": a["company_id"].n_unique()}, "v11a": {"linhas": b.height, "companhias": b["company_id"].n_unique()},
               "entram": added.height, "saem": removed.height,
               "causas": {f"{r['lado']}:{r['causa']}": r["len"] for r in lines.group_by("lado", "causa").len().sort("lado", "causa").iter_rows(named=True)},
               "sem_causa": lines.filter(pl.col("causa") == "sem_causa").select(KEY + ["lado", "motivo_outro_lado"]).with_columns(
                   pl.col("formation_date").cast(pl.String)).to_dicts(),
               "linhas_comuns": common.height, "janelas_corrigidas_nas_comuns": corrected.height,
               "colunas_originais_alteradas": changed, "limites_winsorizados": winsor}
    lines.sort("lado", "causa", *KEY).write_csv(folder / "trava_v9_linhas.csv")
    (folder / "trava_v9.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("limites_winsorizados",)}, ensure_ascii=False, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
