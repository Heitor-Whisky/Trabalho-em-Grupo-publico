"""Resultados da v15.3 contra os da v15.2 e os t com agrupamento por data e duplo (v15.3).

Executar da raiz, depois da estimação v15.3: python data/audits/didatico_v15_3_20261027/comparar_resultados_v15_3_v15_2.py
1. Reprodução: a v15.3 só muda o valor de mercado (ln_me, bm) de 8 linhas fora do conjunto mercado e, pelos limites por data, o
   bm_winsor das datas com linha da formação alterada. Por isso, com as mesmas chaves nas duas versões:
   - os conjuntos básico e ampliado (e o par básico × ampliado na mesma amostra) devem ser idênticos, salvo na amostra
     sem_capitalizacao_corrigida, que perde as 8 linhas;
   - o número de observações (n) deve ser o mesmo em todas as especificações, salvo nessa amostra;
   - o conjunto mercado pode mudar (bm_winsor, e bm_com_pl_negativo, que winsoriza o B/M dentro da estimação); a maior diferença absoluta
     de coeficiente e de t é registrada por amostra e variante.
2. Agrupamento (v15.3): em cada coeficiente do MQO com efeito de data e dos efeitos fixos de companhia e data, o t agrupado por companhia
   (o de antes), por data e por companhia e data (Cameron, Gelbach e Miller). Registra quantos coeficientes são significativos a 5% em cada
   um, os que deixam de ser com o agrupamento duplo e a tabela das especificações principais (amostras completa e desde 2012, retorno,
   winsorização 1/99, variante base).
3. Fora da amostra (v15.3): o resumo da comparação da v15.2 (quantis do R² fora da amostra, positivos, maior valor e especificações principais).
Saída: comparacao_resultados_v15_3_v15_2.json e t_agrupamentos_principais_v15_3.csv nesta pasta. Falha se uma especificação que deveria
ser idêntica diferir, se o n mudar fora da amostra sem_capitalizacao_corrigida ou se as chaves mudarem.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EST = {"v15_2": ROOT / "data/audits/estimacao_v15_2_20261026", "v15_3": ROOT / "data/audits/estimacao_v15_3_20261027"}
IN = ["modelo", "variavel", "amostra", "winsorizacao", "variante", "dependente", "conjunto"]
OUT = ["modelo", "amostra", "winsorizacao", "variante", "dependente", "conjunto", "minimo_treino"]
SAME = ["amostra", "dependente", "par", "minimo_treino", "aplicacao_minimo", "modelo"]
MARKED = "sem_capitalizacao_corrigida"
TOL, Z = 1e-9, 1.959963984540054
PANEL = ["mqo_efeito_data", "efeitos_fixos_companhia_data"]


def read(version, sub, file):
    return pl.read_csv(EST[version] / f"{version}{sub}" / file, infer_schema_length=0)


def compare(file, key, values, sub, must_match):
    """Specs common to both versions: max abs difference of each value, overall and where they must match (``must_match``)."""
    a, b = read("v15_2", sub, file), read("v15_3", sub, file)
    values = [v for v in values if v in a.columns]
    a, b = (x.with_columns([pl.col(v).cast(pl.Float64, strict=False) for v in values]) for x in (a, b))
    j = a.join(b, on=key, suffix="__b", how="inner")
    gap = lambda f, v: float(f.select((pl.col(v) - pl.col(v + "__b")).abs().max()).item() or 0.0)
    fixed, free = j.filter(must_match), j.filter(~must_match)
    n_fixed = j.filter(pl.col("amostra") != MARKED) if "n" in values else None
    out = {"comuns": j.height, "so_na_v15_2": a.join(b, on=key, how="anti").height, "so_na_v15_3": b.join(a, on=key, how="anti").height,
           "devem_ser_identicas": fixed.height, "maior_diferenca_nas_identicas": {v: gap(fixed, v) for v in values},
           "podem_mudar": free.height, "maior_diferenca_nas_que_podem_mudar": {v: gap(free, v) for v in values},
           "n_diferente_fora_de_" + MARKED: n_fixed.filter((pl.col("n") - pl.col("n__b")).abs() > 0).height if n_fixed is not None else None}
    if "conjunto" in key:
        out["por_amostra_e_variante_no_mercado"] = [
            {"amostra": r["amostra"], "variante": r["variante"], "especificacoes": r["especificacoes"],
             "maior_diferenca_coef": round(r["coef"], 6), "maior_diferenca_t": round(r["t"], 4)}
            for r in free.filter(pl.col("conjunto") == "mercado").group_by("amostra", "variante").agg(
                pl.len().alias("especificacoes"), *[(pl.col(v) - pl.col(v + "__b")).abs().max().alias(v) for v in ("coef", "t") if v in values])
            .filter(pl.col("t") > 0).sort("t", descending=True).iter_rows(named=True)] if "t" in values else None
    out["ok"] = (not out["so_na_v15_2"] and not out["so_na_v15_3"] and all(d <= TOL for d in out["maior_diferenca_nas_identicas"].values())
                 and not out["n_diferente_fora_de_" + MARKED])
    return out


def out_of_sample():
    """Distribution of the out-of-sample R² of v15.3 (the summary of comparar_resultados_v15_2_v15_1.py, on the v15.3 grid)."""
    o = read("v15_3", "", "fora_da_amostra.csv").with_columns([pl.col(c).cast(pl.Float64) for c in ("r2_fora", "eqm", "eqm_media", "acerto_sinal", "n")])
    q = {f"p{int(p * 100)}": round(float(o["r2_fora"].quantile(p)), 5) for p in (0.05, 0.25, 0.5, 0.75, 0.95)}
    best = o.sort("r2_fora", descending=True).row(0, named=True)
    main = o.filter(pl.col("amostra").is_in(["completa", "desde_2012"]) & (pl.col("dependente") == "retorno")
                    & (pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base"))
    return {"especificacoes": o.height, "r2_positivos": o.filter(pl.col("r2_fora") > 0).height,
            "fracao_positivos": round(o.filter(pl.col("r2_fora") > 0).height / o.height, 4), "quantis_r2": q,
            "r2_maximo": round(best["r2_fora"], 5), "melhor": {k: best[k] for k in OUT},
            "acerto_de_sinal_mediano": round(float(o["acerto_sinal"].median()), 4),
            "principais": [{**{k: r[k] for k in ("amostra", "modelo", "conjunto", "minimo_treino")}, "r2_fora": round(r["r2_fora"], 5),
                            "acerto_sinal": round(r["acerto_sinal"], 4), "n": int(r["n"])}
                           for r in main.sort("amostra", "conjunto", "modelo", "minimo_treino").iter_rows(named=True)]}


def clustering():
    d = read("v15_3", "", "dentro_da_amostra.csv").filter(pl.col("modelo").is_in(PANEL)).with_columns(
        *[pl.col(c).cast(pl.Float64) for c in ("coef", "t", "t_data", "t_duplo", "p", "p_duplo")],
        (pl.col("ep_duplo_ajustado").str.to_lowercase() == "true").alias("ajustado"))
    sig = lambda c: pl.col(c).abs() >= Z
    summary = {"coeficientes": d.height, "significativos_5pc": {"companhia": d.filter(sig("t")).height, "data": d.filter(sig("t_data")).height,
                                                                "companhia_e_data": d.filter(sig("t_duplo")).height},
               "deixam_de_ser_com_o_duplo": d.filter(sig("t") & ~sig("t_duplo")).height,
               "passam_a_ser_com_o_duplo": d.filter(~sig("t") & sig("t_duplo")).height,
               "variancia_dupla_nao_positiva": d.filter(pl.col("ajustado")).height,
               "razao_mediana_t_duplo_sobre_t": round(float((d["t_duplo"] / d["t"]).abs().median()), 4)}
    main = d.filter(pl.col("amostra").is_in(["completa", "desde_2012"]) & (pl.col("dependente") == "retorno") & (pl.col("winsorizacao") == "1_99")
                    & (pl.col("variante") == "base"))
    table = (main.select("amostra", "conjunto", "modelo", "variavel", "coef", "t", "t_data", "t_duplo", "ajustado")
             .with_columns((sig("t") & ~sig("t_duplo")).alias("perde_5pc_com_duplo"), (~sig("t") & sig("t_duplo")).alias("ganha_5pc_com_duplo"))
             .sort("amostra", "conjunto", "modelo", "variavel"))
    summary["principais"] = {"coeficientes": table.height, "significativos_companhia": table.filter(sig("t")).height,
                             "significativos_duplo": table.filter(sig("t_duplo")).height,
                             "perdem_5pc_com_duplo": [f"{r['amostra']}|{r['conjunto']}|{r['modelo']}|{r['variavel']}"
                                                      for r in table.filter(pl.col("perde_5pc_com_duplo")).iter_rows(named=True)]}
    return summary, table


def main():
    keep = (pl.col("conjunto") != "mercado") & (pl.col("amostra") != MARKED)
    res = {"dentro_da_amostra": compare("dentro_da_amostra.csv", IN, ["coef", "ep", "t", "p", "n", "r2"], "", keep),
           "fora_da_amostra": compare("fora_da_amostra.csv", OUT, ["r2_fora", "eqm", "eqm_media", "eam", "acerto_sinal", "n"], "", keep),
           "mesma_amostra": compare("comparacao_mesma_amostra.csv", SAME, ["r2_fora_menor", "r2_fora_maior", "eqm_menor", "eqm_maior", "n"],
                                    "_mesma_amostra", (pl.col("par") == "basico_x_ampliado") & (pl.col("amostra") != MARKED))}
    res["agrupamento_v15_3"], table = clustering()
    res["resumo_fora_da_amostra_v15_3"] = out_of_sample()
    res["reproduz_a_v15_2_onde_deve"] = all(res[k]["ok"] for k in ("dentro_da_amostra", "fora_da_amostra", "mesma_amostra"))
    table.write_csv(O / "t_agrupamentos_principais_v15_3.csv")
    (O / "comparacao_resultados_v15_3_v15_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "resumo_fora_da_amostra_v15_3"}, ensure_ascii=False, default=str))
    if not res["reproduz_a_v15_2_onde_deve"]:
        raise SystemExit("especificação que deveria ser idêntica à da v15.2 diferente, ou n alterado (comparacao_resultados_v15_3_v15_2.json)")


if __name__ == "__main__":
    main()
