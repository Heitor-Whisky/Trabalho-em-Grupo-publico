"""Revisões contábeis já conhecidas na formação e não usadas (marca revisao_conhecida_nao_usada) na base v16: o passo 1 da v15.2
(data/audits/didatico_v15_2_20261026/revisoes_conhecidas_v15_2.py, per_row) sobre a formação v16, os metadados de linhagem v16 e o
inventário v16. O passo 2 da v15.2 (os 226 pares da auditoria da v15.1) é a resposta àquela auditoria e não é refeito.
Executar da raiz, depois de preparar_metadados_v16.py: python data/audits/didatico_v16_20261028/revisoes_conhecidas_v16.py
Trava: contra as linhas marcadas da v15.2, as diferenças só podem estar em companhias com mudança documentada no release-panel v16 ou na
Rumo Logística. Saídas: revisoes_conhecidas_por_linha_v16.csv e revisoes_conhecidas_v16.json nesta pasta.
"""
import json

import polars as pl

from _v16 import DOCUMENTS, FORMATION, LINEAGE, O, RELEASE, ROOT, RUMO, load

R = load("data/audits/didatico_v15_2_20261026/revisoes_conhecidas_v15_2.py")
R.LINEAGE, R.DOCUMENTS, R.FORMATION = LINEAGE, DOCUMENTS, FORMATION
PREVIOUS = ROOT / "data/audits/didatico_v15_2_20261026/revisoes_conhecidas_por_linha_v15_2.csv"
FK = R.FK


def main():
    f, hits = R.per_row()
    hits.sort(FK + ["variable", "documento_usado"]).write_csv(O / "revisoes_conhecidas_por_linha_v16.csv")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"]) | {RUMO}
    old = pl.read_csv(PREVIOUS, infer_schema_length=0).select(FK).unique()
    new = hits.select(FK).unique()
    moved = pl.concat([old.join(new, on=FK, how="anti").with_columns(pl.lit("saiu").alias("sentido")),
                       new.join(old, on=FK, how="anti").with_columns(pl.lit("entrou").alias("sentido"))])
    unexplained = moved.filter(~pl.col("company_id").is_in(sorted(allowed)))
    res = {"linhas_da_formacao": f.height, "linhas_marcadas_v15_2": old.height, "linhas_marcadas_v16": new.height,
           "mudancas": dict(sorted(moved["sentido"].value_counts().iter_rows())) if moved.height else {},
           "companhias_com_mudanca": sorted(moved["company_id"].unique().to_list()), "sem_causa": unexplained.rows()}
    (O / "revisoes_conhecidas_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))
    if unexplained.height:
        raise SystemExit("linha marcada que muda fora das companhias com mudança documentada")


if __name__ == "__main__":
    main()
