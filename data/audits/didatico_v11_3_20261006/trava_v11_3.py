"""Trava da base v11.3 contra a base v11.2: a única mudança permitida é a retirada da janela da Smiles S.A. de 30/06/2017.

Executar da raiz: python data/audits/didatico_v11_3_20261006/trava_v11_3.py
Compara data/exports/mestrado_didatico_v11_3_20261006/base_principal.parquet com data/exports/mestrado_didatico_v11_2_20261005 por
(company_id, formation_date). Regras (mais estritas que as da v11.2):
- sai exatamente uma linha, BR_CVM_023140 em 2017-06-30, com motivo fora_do_periodo_confiavel_da_companhia na v11.3; nenhuma entra;
- nas linhas comuns, as colunas não winsorizadas ficam idênticas, exceto as contagens por companhia da Smiles (n_firm*, company_rows*)
  da Smiles (n_firm*, company_rows*);
- as colunas winsorizadas só podem mudar nas datas em que a regra de identidade tirou uma linha da Smiles da população da winsorização
  (formation_eligible): os limites 1/99 e 2,5/97,5 são por data. São 30/06/2017 e 30/09/2017; a de 30/09/2017 não tinha retorno
  (último pregão do SMLE3 em 20/10/2017) e por isso não estava na principal;
- as colunas são as mesmas.
Saídas: trava_v11_3.json e trava_v11_3_linhas.csv na pasta da base v11.3.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
A = ROOT / "data/exports/mestrado_didatico_v11_2_20261005"
B = ROOT / "data/exports/mestrado_didatico_v11_3_20261006"
SMILES = "BR_CVM_023140"
REMOVED = (SMILES, date(2017, 6, 30))
KEY = ["company_id", "formation_date"]
PER_COMPANY = ("n_firm", "company_rows")


def day(frame):
    return frame.with_columns(pl.col("formation_date").cast(pl.Date))


def main():
    a, b = day(pl.read_parquet(A / "base_principal.parquet")), day(pl.read_parquet(B / "base_principal.parquet"))
    sb = day(pl.read_parquet(B / "estado_empresa_data.parquet"))
    added = b.join(a.select(KEY), on=KEY, how="anti").select(KEY)
    removed = a.join(b.select(KEY), on=KEY, how="anti").select(KEY).join(sb.select(KEY + ["primary_exclusion"]), on=KEY, how="left")
    a_state = day(pl.read_parquet(A / "estado_empresa_data.parquet"))
    left = (a_state.filter((pl.col("company_id") == SMILES) & pl.col("formation_eligible")).select(KEY)
            .join(sb.filter((pl.col("company_id") == SMILES) & pl.col("primary_exclusion").eq("fora_do_periodo_confiavel_da_companhia")).select(KEY), on=KEY))
    population_dates = sorted(left["formation_date"].to_list())
    removed_ok = (removed.height == 1 and (removed["company_id"][0], removed["formation_date"][0]) == REMOVED
                  and removed["primary_exclusion"][0] == "fora_do_periodo_confiavel_da_companhia")
    common = a.join(b, on=KEY, how="inner", suffix="__v11_3")
    changed, unexplained = {}, {}
    for c in a.columns:
        if c in KEY or c + "__v11_3" not in common.columns or a.schema[c].is_nested():
            continue
        diff = common.filter(pl.col(c).ne_missing(pl.col(c + "__v11_3")))
        if not diff.height:
            continue
        if "winsor" in c:
            ok = diff["formation_date"].is_in(population_dates)
        elif c.startswith(PER_COMPANY):
            ok = diff["company_id"] == SMILES
        else:
            ok = pl.Series([False] * diff.height)
        changed[c] = dict(linhas=diff.height, explicadas=int(ok.sum()), companhias=diff["company_id"].n_unique(),
                          datas=sorted({str(x) for x in diff["formation_date"].to_list()})[:5])
        if int(ok.sum()) < diff.height:
            unexplained[c] = changed[c]
    summary = {"v11_2": {"linhas": a.height, "companhias": a["company_id"].n_unique(), "comum": int(a["complete_ampliado"].sum())},
               "v11_3": {"linhas": b.height, "companhias": b["company_id"].n_unique(), "comum": int(b["complete_ampliado"].sum()),
                         "companhias_comum": b.filter(pl.col("complete_ampliado"))["company_id"].n_unique(),
                         "smiles": b.filter(pl.col("company_id") == SMILES).height},
               "entram": added.height, "saem": removed.with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
               "retirada_conforme": removed_ok, "datas_da_populacao_alteradas": [str(x) for x in population_dates], "linhas_comuns": common.height,
               "colunas_novas": sorted(set(b.columns) - set(a.columns)), "colunas_retiradas": sorted(set(a.columns) - set(b.columns)),
               "colunas_alteradas": changed, "colunas_com_linhas_sem_causa": unexplained}
    removed.with_columns(pl.lit("sai_na_v11_3").alias("lado"), pl.lit("identidade_do_emissor_company_periods").alias("causa")).write_csv(B / "trava_v11_3_linhas.csv")
    (B / "trava_v11_3.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str)[:5000])
    if added.height or not removed_ok or unexplained or summary["colunas_novas"] or summary["colunas_retiradas"]:
        raise SystemExit("trava v11.3: diferença sem causa")


if __name__ == "__main__":
    main()
