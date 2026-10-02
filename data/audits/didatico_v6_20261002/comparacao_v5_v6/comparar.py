"""Comparação das bases didáticas v5 (papel por volume, liquidez da COTAHIST) e v6 (ON > PN > Unit, liquidez do Yahoo).

Executar da raiz: python data/audits/didatico_v6_20261002/comparacao_v5_v6/comparar.py
Gera resumo.csv, por_ano.csv, companhias.csv, classes.csv, mudanca_papel.csv, on_vs_pn.csv, perdas.csv,
sobrevivencia_yahoo.csv e resumo.json nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V5 = ROOT / "data/exports/mestrado_didatico_v5_datas_comuns_20261002"
V6 = ROOT / "data/exports/mestrado_didatico_v6_classe_on_20261002"
F6 = ROOT / "data/audits/formacao_v6_20261002/resultado"
KEY = ["company_id", "formation_date"]


def main():
    a = pl.read_parquet(V5 / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.Date))
    b = pl.read_parquet(V6 / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.Date))
    resumo = pl.DataFrame([{"base": n, "observacoes": x.height, "companhias": x["company_id"].n_unique(), "datas": x["formation_date"].n_unique(),
                            "amostra_comum": int(x["complete_ampliado"].sum()), "construcao": int((x["split"] == "construction").sum()),
                            "teste": int((x["split"] == "test").sum())} for n, x in [("v5", a), ("v6", b)]])
    resumo.write_csv(O / "resumo.csv")
    por_ano = (a.group_by(pl.col("formation_date").dt.year().alias("ano")).agg(pl.len().alias("obs_v5"), pl.col("company_id").n_unique().alias("emp_v5"))
               .join(b.group_by(pl.col("formation_date").dt.year().alias("ano")).agg(pl.len().alias("obs_v6"), pl.col("company_id").n_unique().alias("emp_v6")), on="ano", how="full", coalesce=True)
               .sort("ano"))
    por_ano.write_csv(O / "por_ano.csv")
    v5_obs = set(pl.read_csv(ROOT / "data/research/precos_yahoo_20261002/fontes.csv").filter(pl.col("status") == "observed")["provider_symbol"].to_list())
    ca, cb = set(a["company_id"]), set(b["company_id"])
    gained = (b.filter(pl.col("company_id").is_in(sorted(cb - ca))).group_by("company_id", "name")
              .agg(pl.len().alias("obs_v6"), pl.col("ticker").mode().first().alias("ticker_v6"), pl.col("share_class").mode().first().alias("classe_v6"),
                   pl.col("predecessor_ticker").drop_nulls().first().alias("predecessor"), pl.col("provider_symbol").mode().first().alias("simbolo")))
    gained = gained.with_columns(pl.when(pl.col("predecessor").is_not_null()).then(pl.lit("linhagem_renomeada"))
                                 .when(~pl.col("simbolo").is_in(sorted(v5_obs))).then(pl.lit("ticker_novo_coletado"))
                                 .otherwise(pl.lit("liquidez_medida_na_formacao")).alias("atribuicao"), pl.lit("ganha").alias("situacao"))
    f6 = pl.read_parquet(F6 / "painel_formacao.parquet")
    lost_ids = sorted(ca - cb)
    lost_reason = (f6.filter(pl.col("company_id").is_in(lost_ids)).group_by("company_id").agg(pl.col("selection_reason").mode().first().alias("motivo_v6"),
                   pl.col("candidate_ticker").drop_nulls().mode().first().alias("candidato_v6")))
    lost = (a.filter(pl.col("company_id").is_in(lost_ids)).group_by("company_id", "name").agg(pl.len().alias("obs_v5"), pl.col("ticker").mode().first().alias("ticker_v5"))
            .join(lost_reason, on="company_id", how="left").with_columns(pl.lit("perdida").alias("situacao")))
    pl.concat([gained, lost], how="diagonal_relaxed").sort("situacao", "company_id").write_csv(O / "companhias.csv")
    classes = b.group_by("share_class").agg(pl.len().alias("obs"), pl.col("company_id").n_unique().alias("companhias")).with_columns(
        (pl.col("obs") / b.height).round(4).alias("fracao")).sort("obs", descending=True)
    classes.write_csv(O / "classes.csv")
    both = a.select(KEY + [pl.col("provider_symbol").alias("simbolo_v5"), pl.col("return_raw").alias("ret_v5"), pl.col("entry_date").alias("entrada_v5"),
                           pl.col("exit_date").alias("saida_v5")]).join(
        b.select(KEY + [pl.col("provider_symbol").alias("simbolo_v6"), pl.col("share_class").alias("classe_v6"), pl.col("return_raw").alias("ret_v6"),
                        pl.col("entry_date").alias("entrada_v6"), pl.col("exit_date").alias("saida_v6")]), on=KEY, how="inner")
    changed = both.filter(pl.col("simbolo_v5") != pl.col("simbolo_v6")).with_columns((pl.col("ret_v6") - pl.col("ret_v5")).alias("dif_retorno"))
    changed.write_csv(O / "mudanca_papel.csv")
    same = both.filter((pl.col("simbolo_v5") == pl.col("simbolo_v6")) & (pl.col("entrada_v5") == pl.col("entrada_v6")) & (pl.col("saida_v5") == pl.col("saida_v6")))
    ratio = b.filter(pl.col("best_other_class_volume_ratio").is_not_null())
    on_pn = pl.DataFrame([{"linhas_com_outra_classe_elegivel": ratio.height,
                           "razao_mediana": ratio["best_other_class_volume_ratio"].median(), "razao_p90": ratio["best_other_class_volume_ratio"].quantile(0.9),
                           "linhas_outra_classe_5x_mais_negociada": int((ratio["best_other_class_volume_ratio"] > 5).sum()),
                           "companhias_outra_classe_5x": ratio.filter(pl.col("best_other_class_volume_ratio") > 5)["company_id"].n_unique()}])
    on_pn.write_csv(O / "on_vs_pn.csv")
    la = pl.read_csv(V5 / "filtros_perdas.csv").select("step", pl.col("removed").alias("removidas_v5"))
    lb = pl.read_csv(V6 / "filtros_perdas.csv").select("step", pl.col("removed").alias("removidas_v6"), pl.col("remaining").alias("restantes_v6"))
    la.join(lb, on="step", how="full", coalesce=True, maintain_order="right").write_csv(O / "perdas.csv")
    surv = f6.group_by("formation_date").agg(pl.len().alias("companhias"), (pl.col("candidate_count") > 0).sum().alias("com_papel_listado"),
                                            (pl.col("selection_reason") != "no_yahoo_series").and_(pl.col("candidate_count") > 0).sum().alias("com_serie_yahoo"),
                                            (pl.col("selection_status") == "selected").sum().alias("selecionadas")).sort("formation_date")
    surv.write_csv(O / "sobrevivencia_yahoo.csv")
    summary = {"resumo": resumo.to_dicts(), "companhias_ganhas": len(cb - ca), "companhias_perdidas": len(ca - cb),
               "ganhas_por_atribuicao": gained.group_by("atribuicao").len().to_dicts(),
               "perdidas_por_motivo": lost.group_by("motivo_v6").len().to_dicts(),
               "linhas_em_ambas": both.height, "linhas_com_papel_trocado": changed.height,
               "papel_trocado_por_classe_v6": changed.group_by("classe_v6").len().to_dicts(),
               "dif_retorno_papel_trocado_mediana_abs": float(changed["dif_retorno"].abs().median()) if changed.height else None,
               "mesmo_papel_e_datas": same.height, "mesmo_papel_e_datas_dif_max": float((same["ret_v6"] - same["ret_v5"]).abs().max()) if same.height else None,
               "classes_v6": classes.to_dicts(), "on_vs_pn": on_pn.to_dicts()[0],
               "inside_removidas_v6": int(lb.filter(pl.col("step") == "invalid_prices_or_dates")["removidas_v6"].sum())}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
