"""Comparação dos resultados da v15.1 com os da v15 (resposta à auditoria independente: impacto nas observações e nos resultados).

Executar da raiz, depois da cadeia da base v15.1: python data/audits/didatico_v15_1_20261026/comparar_resultados_v15_1_v15.py
Lê as duas bases didáticas, os limites de winsorização e as estimações (dentro e fora da amostra) e escreve nesta pasta:
- comparacao_resultados_v15_1_v15.json: linhas e companhias por conjunto, limites de winsorização alterados, coeficientes da
  especificação principal (MQO com efeito de data, Fama-MacBeth e efeitos fixos; amostra completa, winsorização 1/99, variante base),
  trocas de sinal e de significância a 5% em todas as especificações e o R² fora da amostra (máximo e quantas positivas);
- comparacao_coeficientes_v15_1_v15.csv: todas as especificações, lado a lado;
- comparacao_limites_winsorizacao_v15_1_v15.csv: os limites por variável e data que mudaram.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = {"v15": ROOT / "data/exports/mestrado_didatico_v15_20261025", "v15_1": ROOT / "data/exports/mestrado_didatico_v15_1_20261026"}
EST = {"v15": ROOT / "data/audits/estimacao_v15_20261025/v15", "v15_1": ROOT / "data/audits/estimacao_v15_1_20261026/v15_1"}
SPEC = ["modelo", "variavel", "amostra", "winsorizacao", "variante", "dependente", "conjunto"]
OOS = ["modelo", "amostra", "winsorizacao", "variante", "dependente", "conjunto", "minimo_treino"]
SETS = ["complete_basico", "complete_ampliado", "complete_mercado"]


def rows():
    out = {}
    for v, p in BASE.items():
        b = pl.read_parquet(p / "base_principal.parquet")
        out[v] = {"linhas": b.height, "companhias": b["company_id"].n_unique(),
                  **{s: int(b[s].sum()) for s in SETS if s in b.columns}}
    return out


def winsor_limits():
    """Limits by variable and date: those whose lower or upper limit moved, and those where only the cross-section changed (n)."""
    a, b = (pl.read_parquet(BASE[v] / "limites_winsorizacao.parquet") for v in ("v15", "v15_1"))
    key = ["variable", "signal_date", "scope", "population"]
    j = a.join(b, on=key, how="full", suffix="__v15_1", coalesce=True)
    moved = lambda c: (((pl.col(c) - pl.col(c + "__v15_1")).abs() > 1e-12 * (1 + pl.col(c).abs())).fill_null(True)
                       & ~(pl.col(c).is_null() & pl.col(c + "__v15_1").is_null()))
    j = j.with_columns((moved("lower") | moved("upper")).alias("limite_mudou"), moved("n").alias("n_mudou"))
    d = j.filter(pl.col("limite_mudou") | pl.col("n_mudou"))
    d.write_csv(O / "comparacao_limites_winsorizacao_v15_1_v15.csv")
    lim = d.filter(pl.col("limite_mudou"))
    return {"chaves": key, "limites": a.height, "com_limite_alterado": lim.height,
            "so_com_n_alterado": d.filter(~pl.col("limite_mudou")).height,
            "datas_com_limite_alterado": lim["signal_date"].n_unique(),
            "por_variavel": dict(sorted(lim.group_by("variable").len().iter_rows()))}


def coefficients():
    a, b = (pl.read_csv(EST[v] / "dentro_da_amostra.csv", infer_schema_length=0) for v in ("v15", "v15_1"))
    num = ["coef", "ep", "t", "p", "n", "companhias"]
    a, b = (x.with_columns([pl.col(c).cast(pl.Float64) for c in num]) for x in (a, b))
    j = a.select(SPEC + num).join(b.select(SPEC + num), on=SPEC, how="full", suffix="_v15_1", coalesce=True)
    j = j.rename({c: c + "_v15" for c in num})
    j = j.with_columns((pl.col("t_v15_1") - pl.col("t_v15")).alias("dif_t"),
                       (pl.col("coef_v15_1") - pl.col("coef_v15")).alias("dif_coef"))
    j.sort(SPEC).write_csv(O / "comparacao_coeficientes_v15_1_v15.csv")
    both = j.filter(pl.col("coef_v15").is_not_null() & pl.col("coef_v15_1").is_not_null())
    sign = both.filter(pl.col("coef_v15").sign() != pl.col("coef_v15_1").sign())
    sig = both.filter((pl.col("p_v15") < 0.05) != (pl.col("p_v15_1") < 0.05))
    main = both.filter((pl.col("amostra") == "completa") & (pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base")
                       & (pl.col("dependente") == "retorno"))
    show = ["modelo", "conjunto", "variavel", "coef_v15", "coef_v15_1", "t_v15", "t_v15_1", "n_v15", "n_v15_1"]
    rnd = lambda df: [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in df.select(show).sort("modelo", "conjunto", "variavel").iter_rows(named=True)]
    return {"especificacoes": both.height, "so_numa_versao": j.height - both.height,
            "maior_dif_t_absoluta": round(float(both["dif_t"].abs().max()), 4),
            "troca_de_sinal": sign.height, "troca_de_sinal_significativas": sign.filter((pl.col("p_v15") < 0.05) | (pl.col("p_v15_1") < 0.05)).height,
            "troca_de_significancia_5pct": sig.height,
            "troca_de_significancia_por_variavel": dict(sorted(sig.group_by("variavel").len().iter_rows())),
            "troca_de_significancia_detalhe": rnd(sig.with_columns(pl.col("modelo") + " | " + pl.col("amostra") + " | " + pl.col("winsorizacao")
                                                                   + " | " + pl.col("variante") + " | " + pl.col("dependente"))),
            "principal_retorno": rnd(main)}


def out_of_sample():
    r = {}
    for v in ("v15", "v15_1"):
        o = pl.read_csv(EST[v] / "fora_da_amostra.csv", infer_schema_length=0).with_columns(pl.col("r2_fora").cast(pl.Float64))
        best = o.sort("r2_fora", descending=True).row(0, named=True)
        r[v] = {"especificacoes": o.height, "r2_positivo": o.filter(pl.col("r2_fora") > 0).height, "r2_maximo": round(best["r2_fora"], 5),
                "melhor": {k: best[k] for k in OOS}}
    return r


def main():
    res = {"linhas": rows(), "limites_winsorizacao": winsor_limits(), "dentro_da_amostra": coefficients(), "fora_da_amostra": out_of_sample()}
    (O / "comparacao_resultados_v15_1_v15.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    d = res["dentro_da_amostra"]
    print(json.dumps({"linhas": res["linhas"], "limites_alterados": res["limites_winsorizacao"]["com_limite_alterado"],
                      "troca_de_sinal": d["troca_de_sinal"], "troca_de_significancia": d["troca_de_significancia_5pct"],
                      "maior_dif_t": d["maior_dif_t_absoluta"], "fora_da_amostra": res["fora_da_amostra"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
