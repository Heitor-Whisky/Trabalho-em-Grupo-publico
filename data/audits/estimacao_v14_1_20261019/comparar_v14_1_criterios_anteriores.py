"""Comparação da base principal v14.1 com a entrega do cenário conjunto (critérios anteriores) e com a v14.

Executar da raiz, depois das duas estimações (estimar_v14_1.py): python data/audits/estimacao_v14_1_20261019/comparar_v14_1_criterios_anteriores.py
1. Conferência das chaves: a entrega do cenário conjunto tem as mesmas chaves que a auditoria independente exportou
   (data/audits/auditoria_independente_v14_20261019/chaves_cenario_criterios_anteriores.csv: 9.399 linhas, 320 companhias); as diferenças
   só podem ser da v14.1 (Sinqia) e são listadas;
2. Estatísticas t e coeficientes, grade principal (amostra completa, winsorização 1%/99%, variante base), para retorno, excesso ao
   Ibovespa, CAPM e FF3: principal v14.1, cenário conjunto (com os próprios limites de winsorização) e v14;
3. Fora da amostra: R² por modelo nas duas entregas.
Saídas: comparacao_criterios_anteriores.csv, comparacao_fora_da_amostra.csv e resumo_comparacao.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
MAIN = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/base_principal.parquet"
JOINT = ROOT / "data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019/base_principal.parquet"
AUDIT = ROOT / "data/audits/auditoria_independente_v14_20261019/chaves_cenario_criterios_anteriores.csv"
RUNS = {"v14_1": O / "v14_1", "criterios_anteriores": O / "criterios_anteriores", "v14": ROOT / "data/audits/estimacao_v14_20261019/v14"}
KEY = ["company_id", "formation_date"]


def grid(path, name):
    t = pl.read_csv(path / "dentro_da_amostra.csv", infer_schema_length=10000)
    t = t.filter((pl.col("amostra") == "completa") & (pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base") & (pl.col("variavel") != "const"))
    return t.select("dependente", "conjunto", "modelo", "variavel", pl.col("coef").alias(f"coef_{name}"), pl.col("t").alias(f"t_{name}"),
                    pl.col("n").alias(f"n_{name}"))


def main():
    joint = pl.read_parquet(JOINT, columns=KEY + ["complete_ampliado", "complete_mercado"]).with_columns(pl.col("formation_date").cast(pl.Date).cast(pl.String))
    main_b = pl.read_parquet(MAIN, columns=KEY).with_columns(pl.col("formation_date").cast(pl.Date).cast(pl.String))
    audit = pl.read_csv(AUDIT, separator=";", infer_schema_length=0).select(KEY).with_columns(pl.col("formation_date").str.slice(0, 10))
    only_joint, only_audit = joint.join(audit, on=KEY, how="anti"), audit.join(joint, on=KEY, how="anti")
    t = grid(RUNS["v14_1"], "v14_1").join(grid(RUNS["criterios_anteriores"], "criterios_anteriores"), on=["dependente", "conjunto", "modelo", "variavel"], how="left")
    t = t.join(grid(RUNS["v14"], "v14"), on=["dependente", "conjunto", "modelo", "variavel"], how="left").sort("dependente", "conjunto", "modelo", "variavel")
    t.write_csv(O / "comparacao_criterios_anteriores.csv")
    oos = []
    for name in ("v14_1", "criterios_anteriores"):
        o = pl.read_csv(RUNS[name] / "fora_da_amostra.csv", infer_schema_length=10000).filter(
            (pl.col("amostra") == "completa") & (pl.col("winsorizacao") == "1_99") & (pl.col("variante") == "base"))
        oos.append(o.select("dependente", "conjunto", "modelo", "minimo_treino", pl.col("r2_fora").alias(f"r2_{name}"), pl.col("n").alias(f"n_{name}")))
    oo = oos[0].join(oos[1], on=["dependente", "conjunto", "modelo", "minimo_treino"], how="full", coalesce=True).sort("dependente", "conjunto", "modelo", "minimo_treino")
    oo.write_csv(O / "comparacao_fora_da_amostra.csv")
    ret = t.filter(pl.col("dependente") == "retorno")
    sign_flip = ret.filter((pl.col("t_v14_1").abs() >= 1.96) | (pl.col("t_criterios_anteriores").abs() >= 1.96)).filter(
        (pl.col("coef_v14_1") * pl.col("coef_criterios_anteriores")) < 0)
    summary = {
        "chaves": {"criterios_anteriores": joint.height, "companhias": joint["company_id"].n_unique(), "auditoria": audit.height,
                   "so_na_entrega": only_joint.to_dicts(), "so_na_auditoria": only_audit.to_dicts(),
                   "contidas_na_principal": joint.join(main_b, on=KEY, how="semi").height,
                   "ampliado": int(joint["complete_ampliado"].sum()), "mercado": int(joint["complete_mercado"].sum())},
        "retorno_t_significativo_em_alguma": ret.filter((pl.col("t_v14_1").abs() >= 1.96) | (pl.col("t_criterios_anteriores").abs() >= 1.96)).select(
            "conjunto", "modelo", "variavel", "t_v14_1", "t_criterios_anteriores", "t_v14").to_dicts(),
        "sinais_opostos_entre_principal_e_conjunto_com_t_significativo": sign_flip.select("conjunto", "modelo", "variavel").to_dicts(),
        "fora_da_amostra": {name: {"max": oo[f"r2_{name}"].max(), "min": oo[f"r2_{name}"].min(), "positivos": int((oo[f"r2_{name}"] > 0).sum()),
                                   "especificacoes": int(oo[f"r2_{name}"].is_not_null().sum())} for name in ("v14_1", "criterios_anteriores")},
    }
    (O / "resumo_comparacao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "retorno_t_significativo_em_alguma"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
