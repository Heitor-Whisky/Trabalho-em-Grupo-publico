"""Resultados da v15.2 contra os da v15.1 e o resumo do desempenho fora da amostra (v15.2).

Executar da raiz, depois da estimação v15.2: python data/audits/didatico_v15_2_20261026/comparar_resultados_v15_2_v15_1.py
1. Reprodução: as especificações comuns às duas versões (dentro e fora da amostra e na mesma amostra) devem ser iguais, porque a base
   v15.2 tem as mesmas linhas e valores; a maior diferença absoluta de coeficiente, t e R² é registrada. As especificações novas são as
   das amostras desde_2012 e sem_revisao_conhecida_nao_usada.
2. Fora da amostra (v15.2): distribuição do R² fora da amostra (quantis, positivos, maior valor e a especificação que o alcança) e as
   especificações principais (amostra completa e desde 2012, retorno de 3 meses, winsorização 1/99, variante base). O R² fora da amostra
   compara o erro quadrático do modelo com o da média histórica: perto de zero, o modelo não prevê melhor que a média.
Saída: comparacao_resultados_v15_2_v15_1.json nesta pasta. Falha se uma especificação comum diferir.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EST = {"v15_1": ROOT / "data/audits/estimacao_v15_1_20261026", "v15_2": ROOT / "data/audits/estimacao_v15_2_20261026"}
IN = ["modelo", "variavel", "amostra", "winsorizacao", "variante", "dependente", "conjunto"]
OUT = ["modelo", "amostra", "winsorizacao", "variante", "dependente", "conjunto", "minimo_treino"]
NEW_SAMPLES = {"desde_2012", "sem_revisao_conhecida_nao_usada"}
TOL = 1e-9


def same(file, key, values, sub):
    a = pl.read_csv(EST["v15_1"] / f"v15_1{sub}" / file, infer_schema_length=0)
    b = pl.read_csv(EST["v15_2"] / f"v15_2{sub}" / file, infer_schema_length=0)
    key = [k for k in key if k in a.columns]
    values = [v for v in values if v in a.columns]
    a, b = (x.with_columns([pl.col(v).cast(pl.Float64, strict=False) for v in values]) for x in (a, b))
    j = a.join(b, on=key, suffix="__b", how="inner")
    diff = {v: float(j.select((pl.col(v) - pl.col(v + "__b")).abs().max()).item() or 0.0) for v in values}
    only_a = a.join(b, on=key, how="anti").height
    only_b = b.join(a, on=key, how="anti")
    new_ok = "amostra" not in only_b.columns or set(only_b["amostra"].unique().to_list()) <= NEW_SAMPLES
    return {"comuns": j.height, "so_na_v15_1": only_a, "so_na_v15_2": only_b.height, "maior_diferenca": diff,
            "ok": only_a == 0 and new_ok and all(d <= TOL for d in diff.values())}


def out_of_sample():
    o = pl.read_csv(EST["v15_2"] / "v15_2/fora_da_amostra.csv", infer_schema_length=0).with_columns(
        [pl.col(c).cast(pl.Float64) for c in ("r2_fora", "eqm", "eqm_media", "acerto_sinal", "n")])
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


def main():
    res = {"dentro_da_amostra": same("dentro_da_amostra.csv", IN, ["coef", "ep", "t", "p", "n", "r2"], ""),
           "fora_da_amostra": same("fora_da_amostra.csv", OUT, ["r2_fora", "eqm", "eqm_media", "eam", "acerto_sinal", "n"], ""),
           "mesma_amostra": same("comparacao_mesma_amostra.csv", ["amostra", "dependente", "par", "minimo_treino", "aplicacao_minimo", "modelo", "conjunto"],
                                 ["r2_fora_menor", "r2_fora_maior", "eqm_menor", "eqm_maior", "n"], "_mesma_amostra"),
           "resumo_fora_da_amostra_v15_2": out_of_sample()}
    res["reproduz_a_v15_1"] = all(res[k]["ok"] for k in ("dentro_da_amostra", "fora_da_amostra", "mesma_amostra"))
    (O / "comparacao_resultados_v15_2_v15_1.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "resumo_fora_da_amostra_v15_2"}, ensure_ascii=False, default=str))
    if not res["reproduz_a_v15_1"]:
        raise SystemExit("especificação comum diferente da v15.1 (comparacao_resultados_v15_2_v15_1.json)")


if __name__ == "__main__":
    main()
