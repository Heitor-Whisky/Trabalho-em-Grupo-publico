"""Resultados da v15.5 contra os da v15.3, o agrupamento com valores-p pela t de Student e o resumo fora da amostra.

Executar da raiz, depois da estimação v15.5: python data/audits/didatico_v15_5_20261028/comparar_resultados_v15_5_v15_3.py
1. Reprodução. A v15.5 muda o beta de 28 linhas de 2 companhias (e, por ele, os retornos ajustados por CAPM e FF3) e tira 6 linhas de
   crescimento irregular do ampliado e do mercado; as variantes de limiar passam a ter também a escala do valor de mercado da v15.3.
   Nenhuma amostra da grade depende dos conjuntos. Por isso, com as mesmas chaves nas duas versões, o conjunto básico deve ser idêntico
   ao da v15.3 (coeficiente, erro-padrão, t, n) com o retorno bruto e o excesso sobre o Ibovespa, em todas as amostras e variantes salvo
   mesmas_linhas_mercado (que usa as linhas do mercado); o ampliado e o mercado podem mudar e a maior diferença é registrada. O mesmo
   fora da amostra. Na comparação nas mesmas linhas, tudo pode mudar (os pares usam o ampliado ou o mercado).
2. Mudança nos resultados: maior diferença de t (por companhia e duplo), coeficientes que cruzam 5% e significativos que trocam de sinal,
   por conjunto, contra a v15.3.
3. Agrupamento (v15.3 e v15.5): significativos a 5% com o t por companhia, por data e duplo, pela normal e pela t de Student (G − 1); a
   tabela das especificações principais, com a amostra desde_2012 (principal desde a v15.5) e a completa (comparação).
4. Fora da amostra: quantis do R², positivos, maior valor e as especificações principais.
Saídas: comparacao_resultados_v15_5_v15_3.json e t_agrupamentos_principais_v15_5.csv nesta pasta. Falha se o básico (onde deve) diferir da
v15.3 ou se as chaves mudarem.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EST = {"v15_3": ROOT / "data/audits/estimacao_v15_3_20261027", "v15_5": ROOT / "data/audits/estimacao_v15_5_20261028"}
IN = ["modelo", "variavel", "amostra", "winsorizacao", "variante", "dependente", "conjunto"]
OUT = ["modelo", "amostra", "winsorizacao", "variante", "dependente", "conjunto", "minimo_treino"]
SAME = ["amostra", "dependente", "par", "minimo_treino", "aplicacao_minimo", "modelo"]
TOL, Z = 1e-9, 1.959963984540054
PANEL = ["mqo_efeito_data", "efeitos_fixos_companhia_data"]
MAIN = (pl.col("dependente") == "retorno") & (pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base")
MUST_MATCH = ((pl.col("conjunto") == "basico") & pl.col("dependente").is_in(["retorno", "excesso_ibov"])
              & (pl.col("variante") != "mesmas_linhas_mercado"))


def read(version, sub, file):
    return pl.read_csv(EST[version] / f"{version}{sub}" / file, infer_schema_length=0)


def compare(file, key, values, sub, must_match):
    a, b = read("v15_3", sub, file), read("v15_5", sub, file)
    values = [v for v in values if v in a.columns]
    a, b = (x.with_columns([pl.col(v).cast(pl.Float64, strict=False) for v in values]) for x in (a, b))
    j = a.join(b, on=key, suffix="__b", how="inner")
    gap = lambda f, v: float(f.select((pl.col(v) - pl.col(v + "__b")).abs().max()).item() or 0.0) if f.height else 0.0
    fixed, free = j.filter(must_match), j.filter(~must_match)
    out = {"comuns": j.height, "so_na_v15_3": a.join(b, on=key, how="anti").height, "so_na_v15_5": b.join(a, on=key, how="anti").height,
           "devem_ser_identicas": fixed.height, "maior_diferenca_nas_identicas": {v: gap(fixed, v) for v in values},
           "podem_mudar": free.height, "maior_diferenca_nas_que_podem_mudar": {v: gap(free, v) for v in values}}
    if "conjunto" in key:
        out["por_conjunto"] = {c: {v: gap(free.filter(pl.col("conjunto") == c), v) for v in values} for c in ("basico", "ampliado", "mercado")}
    out["ok"] = not out["so_na_v15_3"] and not out["so_na_v15_5"] and all(d <= TOL for d in out["maior_diferenca_nas_identicas"].values())
    return out


def changes():
    """Crossings of 5% and sign flips of significant coefficients, v15.3 -> v15.5, under the company t and the two-way t."""
    a, b = read("v15_3", "", "dentro_da_amostra.csv"), read("v15_5", "", "dentro_da_amostra.csv")
    cols = ["coef", "t", "t_duplo"]
    a, b = (x.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in cols]) for x in (a, b))
    j = a.join(b, on=IN, suffix="__b")
    out = {}
    for t in ("t", "t_duplo"):
        k = j.filter(pl.col(t).is_not_null() & pl.col(t + "__b").is_not_null())
        sig, sig_b = pl.col(t).abs() >= Z, pl.col(t + "__b").abs() >= Z
        cross = k.filter(sig != sig_b)
        out[t] = {"especificacoes": k.height, "maior_mudanca": round(float(k.select((pl.col(t) - pl.col(t + "__b")).abs().max()).item()), 4),
                  "cruzam_5pc": cross.height, "trocam_sinal_significativo": k.filter(sig & sig_b & (pl.col("coef") * pl.col("coef__b") < 0)).height,
                  "cruzamentos": [f"{r['amostra']}|{r['variante']}|{r['winsorizacao']}|{r['dependente']}|{r['conjunto']}|{r['modelo']}|{r['variavel']}: "
                                  f"{r[t]:.3f} -> {r[t + '__b']:.3f}" for r in cross.head(20).iter_rows(named=True)]}
    return out


def clustering(version):
    d = read(version, "", "dentro_da_amostra.csv").filter(pl.col("modelo").is_in(PANEL))
    num = [c for c in ("coef", "t", "t_data", "t_duplo", "p", "p_data", "p_duplo", "p_t", "p_data_t", "p_duplo_t", "r2", "r2_incremental") if c in d.columns]
    d = d.with_columns(*[pl.col(c).cast(pl.Float64) for c in num])
    sig = lambda c: pl.col(c).abs() >= Z
    s = {"coeficientes": d.height, "significativos_5pc": {"companhia": d.filter(sig("t")).height, "data": d.filter(sig("t_data")).height,
                                                          "companhia_e_data": d.filter(sig("t_duplo")).height},
         "deixam_de_ser_com_o_duplo": d.filter(sig("t") & ~sig("t_duplo")).height,
         "razao_mediana_t_duplo_sobre_t": round(float((d["t_duplo"] / d["t"]).abs().median()), 4)}
    if "p_duplo_t" in d.columns:
        s["significativos_5pc_student"] = {"companhia": d.filter(pl.col("p_t") < 0.05).height, "data": d.filter(pl.col("p_data_t") < 0.05).height,
                                           "companhia_e_data": d.filter(pl.col("p_duplo_t") < 0.05).height}
        s["duplo_significativo_pela_normal_e_nao_pela_t"] = d.filter((pl.col("p_duplo") < 0.05) & (pl.col("p_duplo_t") >= 0.05)).height
    return s, d


def out_of_sample(version):
    o = read(version, "", "fora_da_amostra.csv").with_columns([pl.col(c).cast(pl.Float64) for c in ("r2_fora", "acerto_sinal", "n")])
    q = {f"p{int(p * 100)}": round(float(o["r2_fora"].quantile(p)), 5) for p in (0.05, 0.25, 0.5, 0.75, 0.95)}
    best = o.sort("r2_fora", descending=True).row(0, named=True)
    main = o.filter(pl.col("amostra").is_in(["desde_2012", "completa"]) & MAIN)
    return {"especificacoes": o.height, "r2_positivos": o.filter(pl.col("r2_fora") > 0).height, "quantis_r2": q, "r2_maximo": round(best["r2_fora"], 5),
            "melhor": {k: best[k] for k in OUT}, "acerto_de_sinal_mediano": round(float(o["acerto_sinal"].median()), 4),
            "principais": [{**{k: r[k] for k in ("amostra", "modelo", "conjunto", "minimo_treino")}, "r2_fora": round(r["r2_fora"], 5),
                            "acerto_sinal": round(r["acerto_sinal"], 4), "n": int(r["n"])}
                           for r in main.sort("amostra", "conjunto", "modelo", "minimo_treino").iter_rows(named=True)]}


def main():
    res = {"dentro_da_amostra": compare("dentro_da_amostra.csv", IN, ["coef", "ep", "t", "t_duplo", "n"], "", MUST_MATCH),
           "fora_da_amostra": compare("fora_da_amostra.csv", OUT, ["r2_fora", "eqm", "eqm_media", "acerto_sinal", "n"], "", MUST_MATCH),
           "mesma_amostra": compare("comparacao_mesma_amostra.csv", SAME, ["r2_fora_menor", "r2_fora_maior", "n"], "_mesma_amostra", pl.lit(False))}
    res["mudancas_contra_a_v15_3"] = changes()
    res["agrupamento_v15_3"], _ = clustering("v15_3")
    res["agrupamento_v15_5"], d = clustering("v15_5")
    table = (d.filter(pl.col("amostra").is_in(["desde_2012", "completa"]) & MAIN)
             .select(["amostra", "conjunto", "modelo", "variavel", "coef", "t", "t_data", "t_duplo", "p_duplo", "p_duplo_t", "n", "r2", "r2_incremental"])
             .with_columns((pl.col("t").abs() >= Z).alias("sig_5pc_companhia"), (pl.col("p_duplo_t") < 0.05).alias("sig_5pc_duplo_student"))
             .with_columns((pl.col("sig_5pc_companhia") & ~pl.col("sig_5pc_duplo_student")).alias("perde_5pc_com_duplo"),
                           (~pl.col("sig_5pc_companhia") & pl.col("sig_5pc_duplo_student")).alias("ganha_5pc_com_duplo"))
             .sort("amostra", "conjunto", "modelo", "variavel", descending=[True, False, False, False]))
    for amostra in ("desde_2012", "completa"):
        t = table.filter(pl.col("amostra") == amostra)
        res["agrupamento_v15_5"].setdefault("principais_por_amostra", {})[amostra] = {
            "coeficientes": t.height, "significativos_companhia": t.filter(pl.col("sig_5pc_companhia")).height,
            "significativos_duplo": t.filter(pl.col("sig_5pc_duplo_student")).height,
            "perdem_5pc_com_duplo": [f"{r['conjunto']}|{r['modelo']}|{r['variavel']}" for r in t.filter(pl.col("perde_5pc_com_duplo")).iter_rows(named=True)]}
    res["agrupamento_v15_5"]["principais"] = res["agrupamento_v15_5"]["principais_por_amostra"]["desde_2012"]
    table.write_csv(O / "t_agrupamentos_principais_v15_5.csv")
    res["resumo_fora_da_amostra_v15_5"] = out_of_sample("v15_5")
    res["resumo_fora_da_amostra_v15_3"] = {k: v for k, v in out_of_sample("v15_3").items() if k != "principais"}
    res["reproduz_a_v15_3_onde_deve"] = all(res[k]["ok"] for k in ("dentro_da_amostra", "fora_da_amostra"))
    (O / "comparacao_resultados_v15_5_v15_3.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("resumo_fora")}, ensure_ascii=False, default=str)[:4000])
    if not res["reproduz_a_v15_3_onde_deve"]:
        raise SystemExit("especificação do básico diferente da v15.3 onde deveria ser idêntica (comparacao_resultados_v15_5_v15_3.json)")


if __name__ == "__main__":
    main()
