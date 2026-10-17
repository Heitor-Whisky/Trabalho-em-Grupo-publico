"""Trava da formação v12 (painel v12, insumos v12, sinais de mercado) contra a formação v11.2: cada diferença com causa.

Executar da raiz, depois de `python -m marketdata formation data/audits/formacao_v12_20261017/formacao_v12.json`:
    python data/audits/formacao_v12_20261017/comparar_formacao_v12.py
Compara resultado/painel_formacao.parquet com data/audits/formacao_v11_2_20261005/resultado/painel_formacao.parquet:
- colunas novas: só as do bloco market_signals (marketdata.services.market_signals.COLUMNS);
- linhas só na v12: só das companhias novas (new_v12 do universo); nenhuma linha da v11.2 pode sumir;
- nas linhas comuns, cada célula diferente recebe uma causa:
  - painel_v12: coluna do painel contábil cujo valor na formação é o da demonstração selecionada no próprio painel (v11.2 no painel v11.2,
    v12 no painel v12), na mesma data de referência. As mudanças do painel v12 têm causa provada no release (mudancas_vs_v11_2);
  - politica_v12: identificação das políticas (versão e sha256), em todas as linhas;
  - d1: Ambev S.A. e IMC (candidatos que começam no próprio ISIN), como na trava com o painel v11.2;
  - correcao_v12: janelas com correção de retorno nova ou trocada na v12 (Eletropaulo 30/06/2018, Contax 31/12/2019 e a evidência das 10
    omissões do E03), comparando correcoes_retorno_v12 com as da v11.2;
  - demonstracao_selecionada: a data de referência da demonstração da formação mudou (Camil 28/02 → 29/02/2024 e as observações cuja
    disponibilidade mudou no painel v12), e com ela as colunas ligadas a ela;
  - outra: o resto. Tem de ser zero; o script falha se houver.
Saídas: trava_formacao_v12.json e diferencas_formacao_v12.csv (uma linha por coluna e causa, com o número de células).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.market_signals import COLUMNS as SIGNALS
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A_DIR = ROOT / "data/audits/formacao_v11_2_20261005/resultado"
B_DIR = O / "resultado"
PANEL_A = ROOT / "data/exports/v11_2_20261005/painel_fundamentos.parquet"
PANEL_B = ROOT / "data/exports/v12_20261017/painel_fundamentos.parquet"
CORR_A = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
CORR_B = O / "correcoes_retorno_v12.parquet"
UNIVERSE = ROOT / "data/research/round17/universo_v12.parquet"
KEY = ["company_id", "formation_date"]
POLICY = {"comparability_policy_version", "comparability_policy_sha256", "scope_policy_version", "scope_policy_sha256"}
D1 = {"BR_CVM_023264", "BR_CVM_023574"}


def main():
    a, b = pl.read_parquet(A_DIR / "painel_formacao.parquet"), pl.read_parquet(B_DIR / "painel_formacao.parquet")
    extra = [c for c in b.columns if c not in a.columns]
    if sorted(extra) != sorted(SIGNALS) or [c for c in a.columns if c not in b.columns]:
        raise SystemExit(f"colunas diferentes das esperadas: novas {extra}")
    new_ids = set(pl.read_parquet(UNIVERSE).filter(pl.col("new_v12"))["company_id"].to_list())
    only_b, only_a = b.join(a, on=KEY, how="anti"), a.join(b, on=KEY, how="anti")
    if only_a.height or only_b.filter(~pl.col("company_id").is_in(sorted(new_ids))).height:
        raise SystemExit("linha da v11.2 sumiu ou linha nova de companhia antiga")
    panel_a, panel_b = pl.read_parquet(PANEL_A), pl.read_parquet(PANEL_B)
    panel_cols = set(panel_a.columns) & set(panel_b.columns) - {"company_id", "reference_date"}
    corr_a = pl.read_parquet(CORR_A).select(KEY + ["correction_type", "return", "evidence"])
    corr_b = pl.read_parquet(CORR_B).select(KEY + ["correction_type", "return", "evidence"])
    changed_corr = corr_b.join(corr_a, on=KEY, how="full", suffix="_a", coalesce=True).filter(
        ~pl.col("correction_type").eq_missing(pl.col("correction_type_a")) | ~pl.col("return").eq_missing(pl.col("return_a"))
        | ~pl.col("evidence").eq_missing(pl.col("evidence_a"))).select(KEY)
    j = a.join(b, on=KEY, suffix="__b")
    ref_changed = j.filter(~pl.col("reference_date").eq_missing(pl.col("reference_date__b"))).select(KEY)
    rows = []
    for c in a.columns:
        if c in KEY:
            continue
        d = j.filter(~pl.col(c).eq_missing(pl.col(c + "__b"))).select(list(dict.fromkeys(KEY + ["reference_date", "reference_date__b", c, c + "__b"])))
        if not d.height:
            continue
        if c in POLICY:
            rows.append({"coluna": c, "causa": "politica_v12", "celulas": d.height})
            continue
        d = d.with_columns(pl.lit(None, pl.String).alias("causa"))
        if c in panel_cols and c != "reference_date":
            # the formation value is the panel value of the selected statement, on each side
            pa = panel_a.select("company_id", pl.col("reference_date").cast(pl.String), pl.col(c).alias("_pa"))
            pb = panel_b.select("company_id", pl.col("reference_date").cast(pl.String), pl.col(c).alias("_pb"))
            d = (d.with_columns(pl.col("reference_date").cast(pl.String), pl.col("reference_date__b").cast(pl.String))
                 .join(pa, on=["company_id", "reference_date"], how="left")
                 .join(pb, left_on=["company_id", "reference_date__b"], right_on=["company_id", "reference_date"], how="left"))
            same = pl.col(c).eq_missing(pl.col("_pa")) & pl.col(c + "__b").eq_missing(pl.col("_pb"))
            d = d.with_columns(pl.when(pl.col("causa").is_null() & same).then(pl.lit("painel_v12")).otherwise(pl.col("causa")).alias("causa")).drop("_pa", "_pb")
        d = d.join(changed_corr.with_columns(pl.lit(True).alias("_corr")), on=KEY, how="left").with_columns(
            pl.when(pl.col("causa").is_null() & pl.col("_corr").fill_null(False)).then(pl.lit("correcao_v12")).otherwise(pl.col("causa")).alias("causa")).drop("_corr")
        d = d.join(ref_changed.with_columns(pl.lit(True).alias("_ref")), on=KEY, how="left").with_columns(
            pl.when(pl.col("causa").is_null() & pl.col("_ref").fill_null(False)).then(pl.lit("demonstracao_selecionada")).otherwise(pl.col("causa")).alias("causa")).drop("_ref")
        d = d.with_columns(pl.when(pl.col("causa").is_null() & pl.col("company_id").is_in(sorted(D1))).then(pl.lit("d1")).otherwise(pl.col("causa")).alias("causa"))
        d = d.with_columns(pl.col("causa").fill_null("outra"))
        for cause, n in d.group_by("causa").len().iter_rows():
            rows.append({"coluna": c, "causa": cause, "celulas": n})
        if d.filter(pl.col("causa") == "outra").height:
            print(c, d.filter(pl.col("causa") == "outra").select(KEY + [c, c + "__b"]).head(5))
    table = pl.DataFrame(rows, schema={"coluna": pl.String, "causa": pl.String, "celulas": pl.Int64}).sort("causa", "coluna")
    table.write_csv(O / "diferencas_formacao_v12.csv")
    by = dict(table.group_by("causa").agg(pl.col("celulas").sum()).sort("causa").iter_rows())
    out = {"linhas_v11_2": a.height, "linhas_v12": b.height, "linhas_novas": only_b.height, "companhias_novas_com_linhas": only_b["company_id"].n_unique(),
           "colunas_novas": extra, "celulas_por_causa": by, "colunas_com_outra": table.filter(pl.col("causa") == "outra")["coluna"].to_list(),
           "janelas_com_correcao_nova_ou_trocada": changed_corr.height,
           "retorno_observado": {"v11_2": int((a["return_status_3m"] == "observed").sum()), "v12": int((b["return_status_3m"] == "observed").sum())},
           "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A_DIR / "painel_formacao.parquet", B_DIR / "painel_formacao.parquet",
                                                                               PANEL_A, PANEL_B, CORR_A, CORR_B]},
           "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_formacao_v12.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if by.get("outra"):
        raise SystemExit("diferença sem causa na formação")


if __name__ == "__main__":
    main()
