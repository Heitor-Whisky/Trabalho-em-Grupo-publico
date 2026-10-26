"""Período principal desde 2012 e companhias com poucas observações finais (v15.2, resposta à auditoria da v15.1). Não exclui nada.

Executar da raiz, depois da estimação v15.2: python data/audits/didatico_v15_2_20261026/periodo_e_cobertura_v15_2.py
1. Período: a base completa (desde 30/06/2011) contra o recorte contínuo desde 31/03/2012 (amostra desde_2012, sem as 6 linhas de 2011):
   linhas, companhias e datas por conjunto; estatística t das especificações principais nos três modelos; em toda a grade, trocas de
   sinal e de significância a 5% e a maior diferença de t; R² fora da amostra nas mesmas especificações. O Fama-MacBeth já não usa as
   datas de 2011 (menos observações que o mínimo do corte transversal), e o teste fora da amostra começa em 2020. A winsorização é por
   data: com 4, 2 e 1 linhas elegíveis nas datas de 2011, os percentis 1 e 99 são o mínimo e o máximo e nada é cortado; o menor corte
   transversal desde 2012 é registrado, com as linhas de 2011 fora do intervalo de 1% a 99% da base inteira.
2. Poucas observações finais: cada companhia com menos de 20 linhas na base, com três medidas diferentes, nenhuma usada para excluir:
   - listagem no período: formações do calendário dentro da ocorrência listada do papel (occurrence_start a occurrence_end, dentro de
     30/06/2011 a 30/06/2026);
   - histórico disponível antes da previsão: prior_eligible_formations na primeira linha;
   - observações finais (company_rows_main) e as causas de exclusão das formações em que a companhia estava listada e não entrou.
   Classe: listagem_curta_no_periodo (menos de 8 formações listadas) ou listada_com_exclusoes (8 ou mais formações listadas; a causa
   dominante das exclusões vem de estado_empresa_data).
3. Convenção das revisões: a mesma comparação de coeficientes entre a amostra completa e sem_revisao_conhecida_nao_usada (sem as 347
   linhas que usam um trimestre de versão já revisada antes da formação), para medir o peso da escolha sem trocar valores.
Saídas nesta pasta: revisoes_efeito_v15_2.json, periodo_desde_2012_v15_2.json, periodo_desde_2012_coeficientes_v15_2.csv, companhias_poucas_observacoes_v15_2.csv e
companhias_poucas_observacoes_v15_2.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.sources.cvm.version_selection import formation_calendar

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v15_2_20261026"
EST = ROOT / "data/audits/estimacao_v15_2_20261026/v15_2"
SETS = {"basico": "complete_basico", "ampliado": "complete_ampliado", "mercado": "complete_mercado"}
GRID = ["modelo", "variavel", "winsorizacao", "variante", "dependente", "conjunto"]
CAUSES = {"liquidity_below_threshold": "liquidez abaixo do limiar", "demonstracao_defasada": "demonstração defasada (mais de 200 dias)",
          "sem_demonstracao": "sem demonstração no período", "no_listed_candidate": "sem papel listado",
          "liquidity_history_incomplete": "histórico de liquidez incompleto", "missing_or_invalid_feature": "regressora ausente ou inválida"}


def period():
    b = pl.read_parquet(BASE / "base_principal.parquet")
    rows = {}
    for name, col in SETS.items():
        s = b.filter(pl.col(col))
        t = s.filter(~pl.col("formacao_2011"))
        rows[name] = {"completa": {"linhas": s.height, "companhias": s["company_id"].n_unique(), "datas": s["formation_date"].n_unique()},
                      "desde_2012": {"linhas": t.height, "companhias": t["company_id"].n_unique(), "datas": t["formation_date"].n_unique()},
                      "companhias_so_em_2011": sorted(set(s["company_id"]) - set(t["company_id"]))}
    d = pl.read_csv(EST / "dentro_da_amostra.csv", infer_schema_length=0).with_columns([pl.col(c).cast(pl.Float64) for c in ("coef", "t", "p", "n")])
    a = d.filter(pl.col("amostra") == "completa").select(GRID + ["coef", "t", "p", "n"])
    z = d.filter(pl.col("amostra") == "desde_2012").select(GRID + ["coef", "t", "p", "n"])
    j = a.join(z, on=GRID, suffix="_desde_2012").with_columns((pl.col("t_desde_2012") - pl.col("t")).alias("dif_t"))
    j.sort(GRID).write_csv(O / "periodo_desde_2012_coeficientes_v15_2.csv")
    main = j.filter((pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base") & (pl.col("dependente") == "retorno"))
    sig = j.filter((pl.col("p") < 0.05) != (pl.col("p_desde_2012") < 0.05))
    o = pl.read_csv(EST / "fora_da_amostra.csv", infer_schema_length=0).with_columns(pl.col("r2_fora").cast(pl.Float64))
    okey = ["modelo", "winsorizacao", "variante", "dependente", "conjunto", "minimo_treino"]
    both = o.filter(pl.col("amostra") == "completa").join(o.filter(pl.col("amostra") == "desde_2012").select(okey + ["r2_fora"]), on=okey, suffix="_desde_2012")
    oos = {"especificacoes_nas_duas": both.height,
           "completa": {"r2_maximo": round(float(both["r2_fora"].max()), 5), "r2_positivos": both.filter(pl.col("r2_fora") > 0).height,
                        "r2_mediano": round(float(both["r2_fora"].median()), 5)},
           "desde_2012": {"r2_maximo": round(float(both["r2_fora_desde_2012"].max()), 5), "r2_positivos": both.filter(pl.col("r2_fora_desde_2012") > 0).height,
                          "r2_mediano": round(float(both["r2_fora_desde_2012"].median()), 5)},
           "maior_dif_r2_absoluta": round(float((both["r2_fora_desde_2012"] - both["r2_fora"]).abs().max()), 5)}
    lim = pl.read_parquet(BASE / "limites_winsorizacao.parquet").filter(pl.col("population") == "formation_eligible")
    n_by_date = lim.group_by("signal_date").agg(pl.col("n").max()).sort("signal_date")
    full = {v: (b[v].quantile(0.01), b[v].quantile(0.99)) for v in ("roa_pct_winsor", "equity_assets_pct_winsor")}
    extreme = b.filter(pl.col("formacao_2011")).select("company_id", "name", pl.col("formation_date").cast(pl.String).str.slice(0, 10), *full)
    extreme = extreme.filter(pl.any_horizontal([(pl.col(v) < lo) | (pl.col(v) > hi) for v, (lo, hi) in full.items()]))
    winsor = {"linhas_elegiveis_por_data_2011": dict(n_by_date.filter(pl.col("signal_date") < "2012-01-01").iter_rows()),
              "menor_corte_desde_2012": int(n_by_date.filter(pl.col("signal_date") >= "2012-01-01")["n"].min()),
              "percentis_1_99_da_base_inteira": {v: [round(lo, 3), round(hi, 3)] for v, (lo, hi) in full.items()},
              "linhas_2011_fora_desse_intervalo": [{k: (round(x, 3) if isinstance(x, float) else x) for k, x in r.items()} for r in extreme.iter_rows(named=True)]}
    return {"conjuntos": rows,
            "especificacoes_comparadas": j.height,
            "maior_dif_t_absoluta": round(float(j["dif_t"].abs().max()), 4),
            "troca_de_sinal": j.filter(pl.col("coef").sign() != pl.col("coef_desde_2012").sign()).height,
            "troca_de_sinal_significativas": j.filter((pl.col("coef").sign() != pl.col("coef_desde_2012").sign())
                                                       & ((pl.col("p") < 0.05) | (pl.col("p_desde_2012") < 0.05))).height,
            "troca_de_significancia_5pct": sig.height,
            "troca_de_significancia": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
                                       for r in sig.select(GRID + ["t", "t_desde_2012"]).sort(GRID).iter_rows(named=True)],
            "principal_retorno_1_99": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
                                       for r in main.select("modelo", "conjunto", "variavel", "t", "t_desde_2012", "n", "n_desde_2012").sort("modelo", "conjunto", "variavel").iter_rows(named=True)],
            "fora_da_amostra": oos, "winsorizacao_por_data": winsor}


def sample_effect(sample):
    d = pl.read_csv(EST / "dentro_da_amostra.csv", infer_schema_length=0).with_columns([pl.col(c).cast(pl.Float64) for c in ("coef", "t", "p", "n")])
    a = d.filter(pl.col("amostra") == "completa").select(GRID + ["coef", "t", "p", "n"])
    z = d.filter(pl.col("amostra") == sample).select(GRID + ["coef", "t", "p", "n"])
    j = a.join(z, on=GRID, suffix="_amostra").with_columns((pl.col("t_amostra") - pl.col("t")).alias("dif_t"))
    sig = j.filter((pl.col("p") < 0.05) != (pl.col("p_amostra") < 0.05))
    main = j.filter((pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base") & (pl.col("dependente") == "retorno"))
    r4 = lambda df, cols: [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in df.select(cols).sort(cols[:3]).iter_rows(named=True)]
    return {"amostra": sample, "especificacoes_comparadas": j.height, "maior_dif_t_absoluta": round(float(j["dif_t"].abs().max()), 4),
            "troca_de_sinal_significativas": j.filter((pl.col("coef").sign() != pl.col("coef_amostra").sign())
                                                      & ((pl.col("p") < 0.05) | (pl.col("p_amostra") < 0.05))).height,
            "troca_de_significancia_5pct": sig.height, "troca_de_significancia": r4(sig, GRID + ["t", "t_amostra"]),
            "principal_retorno_1_99": r4(main, ["modelo", "conjunto", "variavel", "t", "t_amostra", "n", "n_amostra"])}


def few_observations():
    b = pl.read_parquet(BASE / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    cal = formation_calendar("2011-06-30", "2026-06-30")
    per = (b.sort("formation_date").group_by("company_id", maintain_order=True)
           .agg(pl.col("name").first(), pl.len().alias("observacoes_finais"), pl.col("formation_date").min().alias("primeira_formacao"),
                pl.col("formation_date").max().alias("ultima_formacao"),
                pl.col("occurrence_start").cast(pl.String).str.slice(0, 10).min().alias("listagem_inicio"),
                pl.col("occurrence_end").cast(pl.String).str.slice(0, 10).max().alias("listagem_fim"),
                pl.col("occurrence_end").is_null().any().alias("ainda_listada"),
                pl.col("prior_eligible_formations").first().alias("historico_na_primeira_linha"),
                (pl.col("prior_eligible_formations") < 4).sum().alias("linhas_com_menos_de_4_formacoes_anteriores")))
    per = per.with_columns(pl.struct("listagem_inicio", "listagem_fim", "ainda_listada").map_elements(
        lambda r: sum(1 for d in cal if (r["listagem_inicio"] or "0000") <= d and (r["ainda_listada"] or d <= (r["listagem_fim"] or "9999"))),
        return_dtype=pl.Int64).alias("formacoes_listadas_no_periodo"))
    s = pl.read_parquet(BASE / "estado_empresa_data.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    s = s.join(per.select("company_id", "listagem_inicio", "listagem_fim", "ainda_listada"), on="company_id", how="inner")
    listed = s.filter((pl.col("formation_date") >= pl.col("listagem_inicio")) & (pl.col("ainda_listada") | (pl.col("formation_date") <= pl.col("listagem_fim")))
                      & (pl.col("primary_exclusion") != "included"))
    causes = (listed.group_by("company_id", "primary_exclusion").len().sort("len", descending=True)
              .group_by("company_id", maintain_order=True)
              .agg(pl.col("len").sum().alias("formacoes_listadas_excluidas"), pl.col("primary_exclusion").first().alias("causa_dominante"),
                   pl.concat_str(pl.col("primary_exclusion"), pl.lit(":"), pl.col("len").cast(pl.String)).str.join("; ").alias("causas")))
    few = (per.filter(pl.col("observacoes_finais") < 20).join(causes, on="company_id", how="left")
           .with_columns(pl.col("formacoes_listadas_excluidas").fill_null(0),
                         pl.when(pl.col("formacoes_listadas_no_periodo") < 8).then(pl.lit("listagem_curta_no_periodo"))
                         .otherwise(pl.lit("listada_com_exclusoes")).alias("classe"),
                         pl.when(pl.col("observacoes_finais") < 8).then(pl.lit("menos_de_8")).otherwise(pl.lit("8_a_19")).alias("faixa"))
           .sort("observacoes_finais", "company_id"))
    few.write_csv(O / "companhias_poucas_observacoes_v15_2.csv")
    res = {"companhias_com_menos_de_20": few.height, "linhas": int(few["observacoes_finais"].sum())}
    for band in ("menos_de_8", "8_a_19"):
        f = few.filter(pl.col("faixa") == band)
        res[band] = {"companhias": f.height, "linhas": int(f["observacoes_finais"].sum()),
                     "por_classe": dict(sorted(f["classe"].value_counts().iter_rows())),
                     "causa_dominante_das_listadas_com_exclusoes": dict(sorted(
                         f.filter(pl.col("classe") == "listada_com_exclusoes")["causa_dominante"].fill_null("nenhuma").value_counts().iter_rows()))}
    res["rotulos_das_causas"] = CAUSES
    (O / "companhias_poucas_observacoes_v15_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    return res


def main():
    res = {"periodo": period()}
    (O / "periodo_desde_2012_v15_2.json").write_text(json.dumps(res["periodo"], ensure_ascii=False, indent=1), encoding="utf8")
    res["poucas_observacoes"] = few_observations()
    rev = sample_effect("sem_revisao_conhecida_nao_usada")
    (O / "revisoes_efeito_v15_2.json").write_text(json.dumps(rev, ensure_ascii=False, indent=1), encoding="utf8")
    res["revisoes"] = {k: rev[k] for k in ("especificacoes_comparadas", "maior_dif_t_absoluta", "troca_de_sinal_significativas", "troca_de_significancia_5pct")}
    p = res["periodo"]
    print(json.dumps({"conjuntos": p["conjuntos"], "maior_dif_t": p["maior_dif_t_absoluta"], "troca_de_sinal_significativas": p["troca_de_sinal_significativas"],
                      "troca_de_significancia": p["troca_de_significancia_5pct"], "fora_da_amostra": p["fora_da_amostra"],
                      "poucas_observacoes": res["poucas_observacoes"], "revisoes": res["revisoes"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
