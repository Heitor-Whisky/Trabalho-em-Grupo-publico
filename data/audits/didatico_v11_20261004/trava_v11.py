"""Trava da base v11 contra o marco v11-a: toda diferença tem de vir da rodada contábil, das companhias novas ou de uma regra da
parte B do plano (docs/pesquisa/PLANO_V11.md, Verificação).

Executar da raiz: python data/audits/didatico_v11_20261004/trava_v11.py
Compara data/exports/mestrado_didatico_v11_20261004/base_principal.parquet com data/audits/didatico_v11_20261004/marco_v11a por
(company_id, formation_date). Causas (a primeira que se aplica):
- companhia_nova_v11 / fictor_periodo: companhias que só existem no painel v11;
- contabil_documentada: companhia com mudança contábil documentada no painel v11 (data/exports/v11_20261004/mudancas_vs_v10g.parquet,
  fora a política de escopo);
- liquidez_cotahist: linha cuja liquidez, papel ou retorno muda com a regra E14 (formacao_v11_20261004/efeito_liquidez_cotahist);
- correcao_e16: janela corrigida ou suspensa pelo tema E16;
- maturacao: uma data anterior da companhia passou a ser utilizável, a ter papel elegível ou a ser elegível na formação (efeito em
  cascata de uma das causas acima);
- sem_causa: falha da trava.
Nas linhas comuns, as colunas originais (não winsorizadas) que mudam, por coluna, com as linhas explicadas pelas mesmas causas e pelos
alertas de comparabilidade novos (E13b); as medidas de liquidez (LIQUIDITY_COLUMNS) mudam por construção da regra E14. Saídas: trava_v11a.json e trava_v11a_linhas.csv na pasta da base v11.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
A = ROOT / "data/audits/didatico_v11_20261004/marco_v11a"
B = ROOT / "data/exports/mestrado_didatico_v11_20261004"
KEY = ["company_id", "formation_date"]
FICTOR = "BR_CVM_015423"
# Liquidity measures that the E14 rule changes by construction (B3 trades and B3 financial volume instead of the provider volume),
# and the columns derived from them (volume ranking of classes, the volume-first alternative instrument and its return).
LIQUIDITY_COLUMNS = {"presence", "traded_sessions", "mean_daily_volume", "eligible_count", "best_other_class_ticker", "best_other_class_volume_ratio",
                     "alt_ticker", "alt_share_class", "alt_provider_symbol", "alt_instrument_id", "alt_differs", "alt_selection_reason",
                     "return_volume_first_pct", "volume_basis"}


def day(frame):
    return frame.with_columns(pl.col("formation_date").cast(pl.Date))


def main():
    a, b = day(pl.read_parquet(A / "base_principal.parquet")), day(pl.read_parquet(B / "base_principal.parquet"))
    sa, sb = day(pl.read_parquet(A / "estado_empresa_data.parquet")), day(pl.read_parquet(B / "estado_empresa_data.parquet"))
    universe = pl.read_parquet(ROOT / "data/research/round15/universo_v11.parquet")
    new_ids = set(universe.filter(pl.col("new_v11"))["company_id"].to_list())
    changes = pl.read_parquet(ROOT / "data/exports/v11_20261004/mudancas_vs_v10g.parquet")
    accounting = set(changes.filter(pl.col("causa") != "politica_de_escopo_v11")["company_id"].to_list())
    liquidity = day(pl.read_csv(ROOT / "data/audits/formacao_v11_20261004/efeito_liquidez_cotahist/diferencas.csv", try_parse_dates=True)).select(KEY)
    e16 = pl.read_csv(ROOT / "data/audits/revisao_v11_20261004/retornos/decisoes_retorno_v11.csv", infer_schema_length=0).filter(
        pl.col("fonte") == "E16").select("company_id", pl.col("formation_date").str.to_date())
    states = ["accounting_usable", "security_eligible", "formation_eligible"]
    became = (sa.select(KEY + [pl.col(c).alias(c + "_a") for c in states]).join(sb.select(KEY + [pl.col(c).alias(c + "_b") for c in states]), on=KEY)
              .filter(pl.any_horizontal([pl.col(c + "_a").ne_missing(pl.col(c + "_b")) for c in states])).group_by("company_id")
              .agg(pl.col("formation_date").min().alias("_first_change")))
    keyset = lambda f: set(zip(f["company_id"].to_list(), f["formation_date"].to_list()))
    liq, cor = keyset(liquidity), keyset(e16)

    def cause(r):
        k = (r["company_id"], r["formation_date"])
        if r["company_id"] in new_ids:
            return "companhia_nova_v11"
        if r["company_id"] == FICTOR:
            return "fictor_periodo"
        if r["company_id"] in accounting:
            return "contabil_documentada"
        if k in liq:
            return "liquidez_cotahist"
        if k in cor:
            return "correcao_e16"
        if r["_first_change"] is not None and r["_first_change"] < r["formation_date"]:
            return "maturacao"
        return "sem_causa"

    added = b.join(a.select(KEY), on=KEY, how="anti").select(KEY).join(sa.select(KEY + [pl.col("primary_exclusion").alias("motivo_outro_lado")]), on=KEY, how="left")
    removed = a.join(b.select(KEY), on=KEY, how="anti").select(KEY).join(sb.select(KEY + [pl.col("primary_exclusion").alias("motivo_outro_lado")]), on=KEY, how="left")
    rows = []
    for side, frame in [("entra_na_v11", added), ("sai_na_v11", removed)]:
        for r in frame.join(became, on="company_id", how="left").iter_rows(named=True):
            rows.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], lado=side, motivo_outro_lado=r["motivo_outro_lado"], causa=cause(r)))
    lines = pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.Date, "lado": pl.String, "motivo_outro_lado": pl.String, "causa": pl.String})
    common = a.join(b, on=KEY, how="inner", suffix="__v11").join(became, on="company_id", how="left")
    explained_rows = common.with_columns(pl.struct(KEY + ["_first_change"]).map_elements(
        lambda s: cause(s) != "sem_causa", return_dtype=pl.Boolean).alias("_explained"))
    if "quebra_comparabilidade__v11" in explained_rows.columns:
        explained_rows = explained_rows.with_columns((pl.col("_explained") | pl.col("quebra_comparabilidade__v11").fill_null(False)
                                                      | pl.col("quebra_comparabilidade").fill_null(False)).alias("_explained"))
    original = [c for c in a.columns if c not in KEY and "winsor" not in c and c + "__v11" in common.columns and not a.schema[c].is_nested()]
    changed = {}
    for c in original:
        diff = explained_rows.filter(pl.col(c).ne_missing(pl.col(c + "__v11")))
        if diff.height:
            changed[c] = dict(linhas=diff.height, explicadas=int(diff["_explained"].sum()), companhias=diff["company_id"].n_unique())
    unexplained_columns = {c: v for c, v in changed.items() if v["explicadas"] < v["linhas"] and c not in LIQUIDITY_COLUMNS
                           and not c.startswith(("source_", "n_firm", "company_rows"))}
    summary = {"v11a": {"linhas": a.height, "companhias": a["company_id"].n_unique()}, "v11": {"linhas": b.height, "companhias": b["company_id"].n_unique()},
               "entram": added.height, "saem": removed.height,
               "causas": {f"{r['lado']}:{r['causa']}": r["len"] for r in lines.group_by("lado", "causa").len().sort("lado", "causa").iter_rows(named=True)},
               "sem_causa": lines.filter(pl.col("causa") == "sem_causa").with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
               "linhas_comuns": common.height, "colunas_originais_alteradas": changed, "colunas_com_linhas_sem_causa": unexplained_columns}
    lines.sort("lado", "causa", *KEY).write_csv(B / "trava_v11a_linhas.csv")
    (B / "trava_v11a.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "colunas_originais_alteradas"}, ensure_ascii=False, indent=1, default=str)[:5000])


if __name__ == "__main__":
    main()
